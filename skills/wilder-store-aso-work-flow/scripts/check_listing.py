"""Read-only Google Play Fastlane listing checks. No credentials required."""
import argparse
import json
import re
import sys
from pathlib import Path

FIELDS = {
    "title": ("title", 30),
    "short_description": ("shortDescription", 80),
    "full_description": ("fullDescription", 4000),
}


def snapshot(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{path}: expected nonempty array")
    result = {}
    for row in rows:
        key = row.get("language") if isinstance(row, dict) else None
        if not isinstance(key, str) or not key.strip() or key in result:
            raise ValueError(f"{path}: invalid or duplicate language {key!r}")
        result[key] = row
    return result


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key: {key!r}")
        result[key] = value
    return result


def valid_range(pair):
    return (isinstance(pair, list) and len(pair) == 2 and
            all(type(n) is int for n in pair) and 0 <= pair[0] <= pair[1])


def load_rules(path, dirs, live):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    if not isinstance(data, dict) or not data:
        raise ValueError("expected nonempty rules by locale")
    for locale, fields in data.items():
        if locale not in dirs or not isinstance(fields, dict) or not fields:
            raise ValueError(f"{locale}: missing listing or invalid locale rules")
        for field, rule in fields.items():
            label = f"{locale}/{field}"
            allowed = {"require", "exclude", "counts", "length"}
            if field == "title":
                allowed.add("freeze")
            if (field not in (*FIELDS, "lead") or not isinstance(rule, dict)
                    or not rule or rule.keys() - allowed):
                raise ValueError(f"{label}: unknown field or invalid rules")
            if "freeze" in rule:
                original = live.get(locale, {}).get("title")
                if rule["freeze"] is not True or not isinstance(original, str) or not original.strip():
                    raise ValueError(f"{label}: freeze requires true and a baseline title")
            for key in ("require", "exclude"):
                if key in rule:
                    words = rule[key]
                    if not isinstance(words, list) or not words or not all(
                            isinstance(w, str) and w.strip() for w in words):
                        raise ValueError(f"{label}: {key} needs a list of terms")
            counts = rule.get("counts", {})
            if not isinstance(counts, dict) or ("counts" in rule and not counts) or any(
                    not w.strip() or not valid_range(pair) for w, pair in counts.items()):
                raise ValueError(f"{label}: counts needs terms mapped to [min,max]")
            if "length" in rule and not valid_range(rule["length"]):
                raise ValueError(f"{label}: length needs [min,max]")
    return data


def term_count(value, word, *, strict_edges=False):
    # Protect Latin acronyms without treating adjacent CJK text as part of them.
    pattern = re.escape(word.casefold())
    if strict_edges or re.match("[a-z0-9]", word.casefold()):
        pattern = r"(?<![a-z0-9])" + pattern
    if strict_edges or re.search("[a-z0-9]$", word.casefold()):
        pattern += r"(?![a-z0-9])"
    return len(re.findall(pattern, value.casefold()))


def check_field(field, value, rule, errors):
    counts = {term: term_count(value, term) for term in
              [*rule.get("require", []), *rule.get("exclude", []), *rule.get("counts", {})]}
    for key in ("require", "exclude"):
        for term in rule.get(key, []):
            if (counts[term] > 0) != (key == "require"):
                errors.append(f"{field}: {key} {term!r}, found {counts[term]}")
    for term, (low, high) in rule.get("counts", {}).items():
        if not low <= counts[term] <= high:
            errors.append(f"{field}: {term!r} {counts[term]} outside {low}..{high}")
    if "length" in rule:
        low, high = rule["length"]
        if not low <= len(value) <= high:
            errors.append(f"{field}: length {len(value)} outside {low}..{high}")
    return {"chars": len(value), "counts": counts}


def inspect(folder, expected, args, rules, baseline):
    checks = {}
    errors, sizes = [], {}
    for field, (api, limit) in FIELDS.items():
        try:
            raw = (folder / (field + ".txt")).read_bytes().decode("utf-8")
        except (OSError, UnicodeError) as exc:
            errors.append(str(exc))
            continue
        if expected is not None and expected.get(api) != raw:
            errors.append(f"{field}: candidate mismatch")
        value = raw.strip()
        units = len(value.encode("utf-16-le")) // 2
        sizes[field] = {"chars": len(value), "utf16": units, "limit": limit}
        if not value or units > limit:
            errors.append(f"{field}: empty or over limit")
        if args.exact and (raw != value or len(value) != limit):
            errors.append(f"{field}: not exact or outer whitespace")
        if re.search(r"[\u200b\ufeff\u2060\x00]", value):
            errors.append(f"{field}: invisible character, review")
        if field != "full_description" and re.search(r"[\r\n]", value):
            errors.append(f"{field}: multiline")
        if field in rules:
            checks[field] = check_field(field, value, rules[field], errors)
            if rules[field].get("freeze") and raw != baseline["title"]:
                errors.append("title: differs from frozen baseline")
        if field == "title":
            for word in args.require_title:
                if not term_count(value, word, strict_edges=True):
                    errors.append(f"title: missing {word!r}")
        for token in args.exclude:
            if token.casefold() in value.casefold():
                errors.append(f"{field}: excluded {token!r}")
        if field == "full_description":
            paragraphs = re.split(r"\n\s*\n", value)
            blocks = [p.strip().casefold() for p in paragraphs]
            if "lead" in rules:
                checks["lead"] = check_field("lead", paragraphs[0], rules["lead"], errors)
            if len(set(blocks)) != len(blocks):
                errors.append(f"{field}: repeated paragraph")
    result = {"sizes": sizes, "errors": errors}
    if rules:
        result["checks"] = checks
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata-dir", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, help="Live snapshot for locale coverage")
    parser.add_argument("--candidate", type=Path, help="Expected JSON array for raw text comparison")
    parser.add_argument("--exact", action="store_true", help="Require all limits filled without padding")
    parser.add_argument("--require-title", action="append", default=[], metavar="TERM",
                        help="Required title term, ignoring case, bounded by non-ASCII-alphanumerics or edges. Repeatable")
    parser.add_argument("--exclude", action="append", default=[], help="Case-insensitive literal substring")
    parser.add_argument("--rules", type=Path, help="Optional per-locale field checks (see workflow-spec.md)")
    args = parser.parse_args()
    try:
        live = snapshot(args.baseline) if args.baseline else {}
        draft = snapshot(args.candidate) if args.candidate else {}
        dirs = {p.name: p for p in args.metadata_dir.iterdir()
                if p.is_dir() and any((p / (f + ".txt")).exists() for f in FIELDS)}
        if not dirs:
            raise ValueError("no listing files")
        errors = []
        for source, rows in (("baseline", live), ("candidate", draft)):
            if rows and rows.keys() != dirs.keys():
                errors.append({"source": source, "missing_on_disk": sorted(rows.keys() - dirs.keys()),
                               "extra_on_disk": sorted(dirs.keys() - rows.keys())})
        rules = load_rules(args.rules, dirs, live) if args.rules else {}
        results = {k: inspect(dirs[k], draft.get(k), args, rules.get(k, {}), live.get(k))
                   for k in sorted(dirs)}
        ok = not errors and not any(row["errors"] for row in results.values())
        print(json.dumps({"ok": ok, "coverage_errors": errors, "locales": results}, ensure_ascii=False))
        return 0 if ok else 1
    except (ValueError, OSError) as exc:
        print(json.dumps({"ok": False, "input_error": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())

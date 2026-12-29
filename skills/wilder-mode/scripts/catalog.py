#!/usr/bin/env python3
"""Tree-aware client-ai skill router, platform gate, and canonical-path resolver."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MODE = Path(__file__).resolve().parents[1]
SKILLS_ROOT = MODE.parent
ROUTING_PATH = MODE / "routing.json"
INDEX_PATH = MODE / "skills-index.json"
ZH_SUMMARIES_PATH = MODE / "skill-summaries-zh.json"
TELEMETRY_PATH = Path(
    os.environ.get("CLIENT_AI_STATE_DIR", str(Path.home() / ".local/state/client-ai"))
) / "telemetry" / "events.jsonl"
OWNER_PREFIX = "wilder-"


def load_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def classify_skill(skill_name: str, routing: dict[str, Any]) -> tuple[str | None, list[str], list[str]]:
    """Return (domain_path, requires_platform, explicit_tokens) for a skill name."""
    for domain_name, subtrees in (routing.get("domains") or {}).items():
        for sub_name, cfg in subtrees.items():
            explicit = cfg.get("skills") or []
            patterns = cfg.get("patterns") or []
            if skill_name in explicit or any(fnmatch.fnmatch(skill_name, p) for p in patterns):
                return (
                    f"{domain_name}/{sub_name}",
                    list(cfg.get("requires_platform") or []),
                    list(cfg.get("explicit_tokens") or []),
                )
    return None, [], []


def detect_cwd_platforms(cwd: Path) -> set[str]:
    """3 non-recursive stat checks to infer active repo platform(s)."""
    detected: set[str] = set()
    if (cwd / "pubspec.yaml").exists():
        detected.add("flutter")
    if any((cwd / p).exists() for p in ("build.gradle", "build.gradle.kts", "android/build.gradle", "android/build.gradle.kts")):
        detected.add("android")
    if (cwd / "Podfile").exists() or (cwd / "ios/Runner.xcodeproj").exists() or any(cwd.glob("*.xcodeproj")):
        detected.add("ios")
    return detected


def expand_terms(keywords: list[str], routing: dict[str, Any]) -> tuple[set[str], set[str]]:
    raw_terms: set[str] = set()
    expanded: set[str] = set()
    synonyms = routing.get("synonyms") or {}
    for kw in keywords:
        term = kw.casefold().lstrip("$/").strip()
        if not term:
            continue
        raw_terms.add(term)
        expanded.add(term)
        if not term.isascii():
            for tok in re.findall(r"[a-z][a-z0-9_-]+", term):
                raw_terms.add(tok)
                expanded.add(tok)
        for syn_key, syn_vals in synonyms.items():
            sk = syn_key.casefold()
            if sk == term or (not sk.isascii() and sk in term):
                expanded.update(v.casefold() for v in syn_vals)
    return raw_terms, expanded


def allowed_skills_for_role(role: str, routing: dict[str, Any], index: list[dict[str, Any]]) -> set[str]:
    cfg = (routing.get("agents") or {}).get(role)
    if not cfg:
        return set()
    allowed = set(cfg.get("include_skills") or [])
    inc_subs = set(cfg.get("include_subtrees") or [])
    for entry in index:
        if entry.get("domain") in inc_subs:
            allowed.add(entry["name"])
    for cond in cfg.get("conditional_platform_domains") or []:
        allowed.update(cond.get("skills") or [])
    allowed.difference_update(cfg.get("exclude_skills") or [])
    return allowed


def _log_telemetry(event: str, payload: dict[str, Any]) -> None:
    if os.environ.get("CLIENT_AI_TELEMETRY", "1") == "0":
        return
    try:
        TELEMETRY_PATH.parent.mkdir(parents=True, exist_ok=True)
        home_str = str(Path.home())
        safe = json.dumps(
            {"ts": datetime.now(timezone.utc).isoformat(), "event": event, **payload},
            ensure_ascii=False,
        )
        safe = safe.replace(home_str, "~")
        with TELEMETRY_PATH.open("a", encoding="utf-8") as fh:
            fh.write(safe + "\n")
    except OSError:
        pass


def _infer_subtree_boosts(terms: set[str], routing: dict[str, Any]) -> dict[str, int]:
    boosts: dict[str, int] = {}
    for dname, subs in (routing.get("domains") or {}).items():
        for sname, cfg in subs.items():
            kws = [k.casefold() for k in (cfg.get("keywords") or [])]
            hits = sum(1 for t in terms if any(t == k or (len(t) >= 3 and t in k) or (len(k) >= 3 and k in t) for k in kws))
            if hits:
                boosts[f"{dname}/{sname}"] = min(hits * 2, 4)
    return boosts


def score_entry(entry: dict[str, Any], raw_terms: set[str], terms: set[str], boosts: dict[str, int], active_platforms: set[str]) -> int:
    name = entry["name"].casefold()
    words = re.split(r"[-_]", name)
    desc = (entry.get("description") or "").casefold()
    zh = (entry.get("summary_zh") or "").casefold()
    tags = [t.casefold() for t in (entry.get("tags") or [])]
    total = 0
    for term in terms:
        if term == name:
            total += 30
        elif term in words or ("-" in term and term in name):
            total += 6
        elif term in tags:
            total += 5
        elif not term.isascii() and zh and term in zh:
            total += 5 if term in raw_terms else 3
        elif term.isascii() and len(term) <= 3:
            if re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", desc):
                total += 2
        elif term in desc:
            total += 2
    if total == 0:
        return 0
    total += boosts.get(entry.get("domain") or "", 0)
    if name.startswith(OWNER_PREFIX):
        total += 3
    if active_platforms:
        if name.startswith("ios-") and "ios" not in active_platforms:
            total -= 8
        elif name.startswith("android-") and "android" not in active_platforms:
            total -= 8
    return total


def apply_conflicts(ranked: list[tuple[int, dict[str, Any]]], terms: set[str], routing: dict[str, Any]) -> tuple[list[tuple[int, dict[str, Any]]], list[str]]:
    suppressed: set[str] = set()
    preferred: set[str] = set()
    notes: list[str] = []
    present = {e["name"] for _, e in ranked[:12]}
    for conf in routing.get("conflicts") or []:
        c_skills = set(conf.get("skills") or [])
        if len(present & c_skills) < 2 and not conf.get("rules"):
            continue
        matched_rule = None
        for rule in conf.get("rules") or []:
            triggers = {w.casefold() for w in (rule.get("when_any") or [])}
            if triggers & terms:
                matched_rule = rule
                break
        if matched_rule:
            pref = matched_rule.get("prefer")
            if pref:
                preferred.add(pref)
            suppressed.update(matched_rule.get("suppress") or [])
            if conf.get("note"):
                notes.append(conf["note"])
        elif conf.get("prefer") and len(present & c_skills) >= 2:
            preferred.add(conf["prefer"])
            if conf.get("note"):
                notes.append(conf["note"])

    out: list[tuple[int, dict[str, Any]]] = []
    for sc, entry in ranked:
        nm = entry["name"]
        if nm in suppressed and nm not in terms:
            continue
        out.append((sc + (8 if nm in preferred else 0), entry))
    out.sort(key=lambda item: (-item[0], item[1]["name"]))
    return out, list(dict.fromkeys(notes))


def run_strict_check(routing: dict[str, Any]) -> int:
    direct = sorted(p.name for p in SKILLS_ROOT.iterdir() if p.is_dir() and (p / "SKILL.md").is_file())
    direct_set = set(direct)
    seen: dict[str, list[str]] = {}
    for sk in direct:
        dom, _, _ = classify_skill(sk, routing)
        if dom:
            seen.setdefault(dom, []).append(sk)
    counts: dict[str, int] = {}
    missing = []
    for sk in direct:
        hits = [
            f"{d}/{s}"
            for d, subs in (routing.get("domains") or {}).items()
            for s, cfg in subs.items()
            if sk in (cfg.get("skills") or []) or any(fnmatch.fnmatch(sk, p) for p in (cfg.get("patterns") or []))
        ]
        counts[sk] = len(hits)
        if len(hits) == 0:
            missing.append(sk)
    dupes = {sk: c for sk, c in counts.items() if c > 1}
    valid_subtrees = {
        f"{d}/{s}"
        for d, subs in (routing.get("domains") or {}).items()
        for s in subs.keys()
    }
    broken_lifecycle = []
    for st in routing.get("lifecycle_stages") or []:
        sid = st.get("id") or st.get("stage")
        for sk in (st.get("owners") or []) + (st.get("companions") or []):
            if sk not in direct_set:
                broken_lifecycle.append(f"{sid}:{sk}")
        for sub in st.get("subtrees") or []:
            if sub not in valid_subtrees:
                broken_lifecycle.append(f"{sid}:subtree:{sub}")
    print(
        json.dumps(
            {"total": len(direct), "missing": missing, "duplicates": dupes, "broken_lifecycle": broken_lifecycle},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if not missing and not dupes and not broken_lifecycle else 1


def search_skills(
    raw_keywords: list[str],
    *,
    domain: str = "",
    platform: str = "",
    role: str = "",
    include_explicit: bool = False,
    limit: int = 8,
    cwd: Path | None = None,
) -> dict[str, Any]:
    routing = load_json(ROUTING_PATH, {}) or {}
    index = load_json(INDEX_PATH, []) or []
    zh_summaries = load_json(ZH_SUMMARIES_PATH, {}) or {}
    raw_terms, terms = expand_terms(raw_keywords, routing)

    if platform:
        active_platforms = {p.strip().casefold() for p in platform.split(",") if p.strip()}
    else:
        active_platforms = detect_cwd_platforms(cwd or Path.cwd())

    role_allow = allowed_skills_for_role(role, routing, index) if role else None
    boosts = _infer_subtree_boosts(terms, routing)

    candidates: list[tuple[int, dict[str, Any]]] = []
    for entry in index:
        name = entry["name"]
        if name == "wilder-mode":
            continue
        dom, req_plat, _ = classify_skill(name, routing)
        entry_domain = entry.get("domain") or dom or ""
        if domain and not entry_domain.startswith(domain):
            continue
        effective_req = entry.get("requires_platform") or req_plat
        if effective_req and not (set(effective_req) & active_platforms):
            continue
        if role_allow is not None and name not in role_allow:
            continue
        skill_md = SKILLS_ROOT / entry["path"]
        if not skill_md.is_file():
            continue
        enriched = {**entry, "domain": entry_domain, "summary_zh": zh_summaries.get(name, "")}
        sc = score_entry(enriched, raw_terms, terms, boosts, active_platforms)
        if sc > 0:
            candidates.append((sc, enriched))

    candidates.sort(key=lambda item: (-item[0], item[1]["name"]))
    candidates, notes = apply_conflicts(candidates, terms, routing)
    results = []
    for sc, e in candidates[:limit]:
        skill_dir = (SKILLS_ROOT / e["path"]).parent
        row = {
            "name": e["name"],
            "score": sc,
            "domain": e.get("domain") or "",
            "path": str(SKILLS_ROOT / e["path"]),
            "description": e.get("description", ""),
            "explicit_only": bool(e.get("explicit_only")),
        }
        if (skill_dir / "scripts").is_dir():
            row["scripts_dir"] = str(skill_dir / "scripts")
        results.append(row)

    event = "route_query" if results else "route_zero_hit"
    _log_telemetry(event, {"query": raw_keywords[:8], "domain": domain, "platforms": sorted(active_platforms), "hits": [r["name"] for r in results[:5]]})
    return {"platforms": sorted(active_platforms), "notes": notes, "results": results}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("terms", nargs="*", help="Short keywords or exact skill names")
    ap.add_argument("--list", action="store_true", help="List every indexed name")
    ap.add_argument("--domains", action="store_true", help="List logical domains and counts")
    ap.add_argument("--stage", default="", help="Show App lifecycle stage (1-6 or stage id, or 'all')")
    ap.add_argument("--path", default="", help="Print canonical absolute path for a skill")
    ap.add_argument("--strict-check", action="store_true", help="Verify full taxonomy coverage")
    ap.add_argument("--domain", default="", help="Restrict to domain or domain/subtree")
    ap.add_argument("--platform", default="", help="Explicit platform(s), comma-separated")
    ap.add_argument("--role", default="", help="Restrict to agent role allowlist")
    ap.add_argument("--include-explicit", action="store_true", help="Include explicit-only skills")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    ap.add_argument("--limit", type=int, default=8)
    args = ap.parse_args(argv)

    routing = load_json(ROUTING_PATH, {}) or {}
    if args.strict_check:
        return run_strict_check(routing)
    index = load_json(INDEX_PATH, None)
    if index is None:
        ap.error(f"Missing {INDEX_PATH}. Refresh with link-client-skills --skills wilder-mode")

    if args.list:
        for e in index:
            print(e["name"])
        return 0
    if args.domains:
        for d, subs in (routing.get("domains") or {}).items():
            print(f"{d}: " + ", ".join(subs.keys()))
        return 0
    if args.stage:
        stages = routing.get("lifecycle_stages") or []
        q = args.stage.strip().casefold()
        matched = stages if q == "all" else [s for s in stages if str(s.get("stage")) == q or str(s.get("id", "")).casefold() == q]
        if not matched:
            print(f"error: unknown stage '{args.stage}'", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(matched, ensure_ascii=False, indent=2))
            return 0
        for s in matched:
            print(f"Stage {s['stage']} [{s['id']}] {s['title_zh']}")
            print("  L1 owners    : " + ", ".join(s.get("owners") or []))
            print("  L2 companions: " + ", ".join(s.get("companions") or []))
            if s.get("subtrees"):
                print("  subtrees     : " + ", ".join(s["subtrees"]))
        return 0
    if args.path:
        hit = next((e for e in index if e["name"] == args.path), None)
        if not hit:
            print(f"error: unknown skill '{args.path}'", file=sys.stderr)
            return 1
        print(SKILLS_ROOT / hit["path"])
        return 0
    if not args.terms or args.limit < 1:
        ap.error("Specify search terms and a positive limit, or --list / --domains / --path / --strict-check")

    res = search_skills(
        args.terms,
        domain=args.domain,
        platform=args.platform,
        role=args.role,
        include_explicit=args.include_explicit,
        limit=args.limit,
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    for note in res["notes"]:
        print(f"[disambiguate] {note}")
    for r in res["results"]:
        flag = " [explicit only]" if r["explicit_only"] else ""
        print(f"{r['name']}{flag} ({r['domain']})  {r['path']}")
        if r.get("scripts_dir"):
            print(f"  scripts: {r['scripts_dir']}")
        print(f"  {r['description']}")
    if not res["results"]:
        print("No matching skills. Try another term or --list.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

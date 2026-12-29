"""List local ASO targets without connecting to stores or printing credentials."""

import argparse
import json
from pathlib import Path


CONFIGS = ("docs/aso/store-analytics.json", ".store-analytics.json")


def context_path(root, target, multiple):
    names = ("app-marketing-context.md", "product-marketing.md", "product-marketing-context.md")
    if multiple and target and Path(target).name == target and target != "..":
        for parent in (".agents/brands", "brands"):
            for name in names:
                path = root / parent / target / name
                if path.is_file():
                    return str(path.relative_to(root))
    for name in names:
        direct = root / name
        if direct.is_file():
            return str(direct.relative_to(root))
        for parent in (".agents", ".claude"):
            path = root / parent / name
            if path.is_file():
                return str(path.relative_to(root))
    return None


def inventory(root):
    result = {"root": str(root)}
    if not root.is_dir():
        return {**result, "error": "project directory missing"}
    config = next((root / name for name in CONFIGS if (root / name).is_file()), None)
    if not config:
        return {**result, "context": context_path(root, "", False), "error": "no analytics config"}
    result["config"] = str(config.relative_to(root))
    try:
        data = json.loads(config.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {**result, "error": "unreadable analytics config"}
    if not isinstance(data, dict):
        return {**result, "error": "expected a JSON object"}
    targets = data.get("targets") or {"default": data.get("app_id")}
    if not isinstance(targets, dict):
        return {**result, "error": "invalid targets"}
    result["targets"] = []
    for target, app_id in targets.items():
        configured = isinstance(app_id, str) and app_id.strip() not in ("", "com.example.app")
        result["targets"].append({
            "target": target,
            "app_id": app_id if configured else None,
            "context": context_path(root, target, len(targets) > 1),
        })
    result["has_ga4_stream_in_config"] = bool(data.get("ga4_stream_id"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("projects", nargs="*", type=Path, help="App project roots")
    parser.add_argument("--parent", type=Path, help="Find configured direct children only")
    args = parser.parse_args()
    roots = [path.expanduser().resolve() for path in args.projects]
    if args.parent:
        parent = args.parent.expanduser().resolve()
        if not parent.is_dir():
            parser.error(f"missing parent directory: {parent}")
        roots.extend(path.resolve() for path in sorted(parent.iterdir())
                     if any((path / name).is_file() for name in CONFIGS))
    elif not roots:
        roots.append(Path.cwd())
    print(json.dumps([inventory(root) for root in dict.fromkeys(roots)], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

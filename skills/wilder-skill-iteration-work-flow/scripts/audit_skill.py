#!/usr/bin/env python3
"""
Zero-dependency auditor for `wilder-skill-iteration-work-flow`.
1. Resolves target skill symlinks to the real source-of-truth directory.
2. Checks SKILL.md YAML frontmatter, script syntax (.py / .sh), and file line-count bloat (< 500 lines).
3. Scans target skill files against active project identifiers to prevent single-project hardcoding leaks.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

MAX_SCRIPT_LINES = 500
TEXT_EXTS = {".md", ".py", ".sh", ".yaml", ".yml", ".json", ".toml", ".js", ".ts"}


def resolve_skill_dir(skill_arg: str, project_root: Path) -> tuple[Path, Path]:
    cand_direct = Path(skill_arg).expanduser()
    if cand_direct.exists() and (cand_direct / "SKILL.md").is_file():
        return cand_direct, cand_direct.resolve()

    name = skill_arg.strip().lstrip("/$")
    home = Path.home()
    this_skills_root = Path(__file__).resolve().parents[2]
    search_paths = [
        project_root / ".agent/skills" / name,
        project_root / ".agents/skills" / name,
        project_root / ".claude/skills" / name,
        project_root / ".codex/skills" / name,
        this_skills_root / name,
        home / ".agents/skills" / name,
        home / ".claude/skills" / name,
        home / ".codex/skills" / name,
        home / ".gemini/config/skills" / name,
    ]
    for p in search_paths:
        if p.exists() and (p / "SKILL.md").is_file():
            return p, p.resolve()
    raise FileNotFoundError(f"Could not locate skill '{skill_arg}' across project, client-ai, or global skill directories.")


DUMMY_PATTERNS = ("com.example", "123456", "000000", "999999")


def _is_dummy(token: str) -> bool:
    return any(p in token for p in DUMMY_PATTERNS)


def collect_project_identifiers(project_root: Path, skill_real_dir: Path) -> dict[str, str]:
    tokens: dict[str, str] = {}
    for gradle_rel in ("app/build.gradle.kts", "app/build.gradle", "android/app/build.gradle.kts", "android/app/build.gradle", "android/config.gradle"):
        gp = project_root / gradle_rel
        if gp.is_file():
            for pkg in re.findall(r'applicationId\s*[:= ]+\s*["\']([a-zA-Z0-9_.]+)["\']', gp.read_text(encoding="utf-8", errors="ignore")):
                if "." in pkg and not _is_dummy(pkg):
                    tokens[pkg] = f"Android applicationId ({gradle_rel})"
    pbx = project_root / "ios/Runner.xcodeproj/project.pbxproj"
    if pbx.is_file():
        for bid in re.findall(r'PRODUCT_BUNDLE_IDENTIFIER\s*=\s*([a-zA-Z0-9_.-]+);', pbx.read_text(encoding="utf-8", errors="ignore")):
            if "." in bid and not _is_dummy(bid):
                tokens[bid] = "iOS bundleId"
    aso_cfg = project_root / "docs/aso/store-analytics.json"
    if aso_cfg.is_file():
        try:
            raw_cfg = json.loads(aso_cfg.read_text(encoding="utf-8"))
            for pkg in (raw_cfg.get("targets") or {}).values():
                if isinstance(pkg, str) and "." in pkg and not _is_dummy(pkg):
                    tokens[pkg] = "store-analytics.json target"
            for key in ("ga4_property_id", "gcs_bucket"):
                val = str(raw_cfg.get(key) or "")
                if val and not _is_dummy(val):
                    tokens[val] = f"store-analytics.json {key}"
        except Exception:
            pass
    tools_dir = project_root / "tools"
    if tools_dir.is_dir():
        for py_f in tools_dir.rglob("*.py"):
            if ".venv" in py_f.parts:
                continue
            txt = py_f.read_text(encoding="utf-8", errors="ignore")
            for prop in re.findall(r'(properties/\d{6,})', txt):
                if not _is_dummy(prop):
                    tokens[prop] = f"GA4 property ({py_f.relative_to(project_root)})"
            for bkt in re.findall(r'(pubsite_prod_\d{6,})', txt):
                if not _is_dummy(bkt):
                    tokens[bkt] = f"GCS bucket ({py_f.relative_to(project_root)})"
    return tokens


def audit_skill(skill_dir: Path, project_tokens: dict[str, str]) -> tuple[list[str], list[str], dict[str, int]]:
    errors: list[str] = []
    warnings: list[str] = []
    line_stats: dict[str, int] = {}

    skill_md = skill_dir / "SKILL.md"
    content = skill_md.read_text(encoding="utf-8")
    fm_match = re.match(r"^---\n(.*?)\n---\n", content, flags=re.DOTALL)
    if not fm_match:
        errors.append("SKILL.md missing valid opening/closing YAML frontmatter (`---`).")
    else:
        fm = fm_match.group(1)
        m_name = re.search(r"^name:\s*(.+)$", fm, flags=re.MULTILINE)
        m_desc = re.search(r"^description:\s*(.+)$", fm, flags=re.MULTILINE)
        if not m_name:
            errors.append("SKILL.md frontmatter missing `name`.")
        elif m_name.group(1).strip().strip("\"'") != skill_dir.name:
            errors.append(f"SKILL.md `name` ({m_name.group(1).strip()}) != directory name ({skill_dir.name}).")
        if not m_desc:
            errors.append("SKILL.md frontmatter missing `description`.")
        elif len(m_desc.group(1).strip()) > 1024:
            errors.append(f"SKILL.md `description` exceeds 1024 chars ({len(m_desc.group(1).strip())}).")

    for path in sorted(skill_dir.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or path.name.startswith("."):
            continue
        rel = str(path.relative_to(skill_dir))
        if path.suffix in TEXT_EXTS or path.parent.name == "scripts":
            txt = path.read_text(encoding="utf-8", errors="ignore")
            n_lines = len(txt.splitlines())
            line_stats[rel] = n_lines
            if path.suffix in {".py", ".sh"} and n_lines >= MAX_SCRIPT_LINES:
                warnings.append(f"{rel} has {n_lines} lines (target < {MAX_SCRIPT_LINES} lines to avoid bloat).")
            for tok, src in project_tokens.items():
                if re.search(rf"(?<![A-Za-z0-9_.]){re.escape(tok)}(?![A-Za-z0-9_.])", txt):
                    errors.append(f"Project-specific leak `{tok}` ({src}) found in `{rel}`.")

        if path.suffix == ".py":
            try:
                compile(path.read_bytes(), str(path), "exec", dont_inherit=True)
            except (SyntaxError, ValueError) as exc:
                errors.append(f"Python syntax error in {rel}: {exc}")
        elif path.suffix == ".sh":
            proc = subprocess.run(["bash", "-n", str(path)], capture_output=True, text=True)
            if proc.returncode != 0:
                errors.append(f"Bash syntax error in {rel}: {proc.stderr.strip()}")

    return errors, warnings, line_stats


def main() -> None:
    ap = argparse.ArgumentParser(description="Audit target Skill structure, bloat, syntax, and zero-project-leak invariants.")
    ap.add_argument("--skill", required=True, help="Target skill name or path (e.g. wilder-store-aso-work-flow)")
    ap.add_argument("--project-root", default=".", help="Current project workspace root for leak detection")
    args = ap.parse_args()

    proj_root = Path(args.project_root).expanduser().resolve()
    if not proj_root.is_dir():
        ap.error(f"Project root is not a directory: {proj_root}")
    entry_path, real_dir = resolve_skill_dir(args.skill, proj_root)
    proj_tokens = collect_project_identifiers(proj_root, real_dir)
    errors, warnings, line_stats = audit_skill(real_dir, proj_tokens)

    report = {
        "status": "PASS" if not errors else "FAIL",
        "matched_entry": str(entry_path),
        "canonical_source_dir": str(real_dir),
        "checked_project_tokens": list(proj_tokens.keys()),
        "line_counts": line_stats,
        "warnings": warnings,
        "errors": errors,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if not errors else 1)


if __name__ == "__main__":
    main()

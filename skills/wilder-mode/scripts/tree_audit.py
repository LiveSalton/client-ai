#!/usr/bin/env python3
"""Read-only skill usage audit & visual tree report for client-ai.

Scans Antigravity transcripts, Codex sessions, and wilder-mode telemetry without
counting system-prompt skill catalogs or copying conversation text into outputs.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import lru_eval  # noqa: E402

MODE = Path(__file__).resolve().parents[1]
REPO_ROOT = MODE.parents[1]
ROUTING_PATH = MODE / "routing.json"
INDEX_PATH = MODE / "skills-index.json"
ZH_SUMMARIES_PATH = MODE / "skill-summaries-zh.json"
DELETED_LOG_PATH = REPO_ROOT / "evolution" / "deleted-skills-log.json"
TEMPLATE_PATH = MODE / "assets" / "tree-dashboard.html"
STATE_DIR = Path(os.environ.get("CLIENT_AI_STATE_DIR", str(Path.home() / ".local/state/client-ai")))
DEFAULT_HTML = STATE_DIR / "reports" / "skill-tree-dashboard.html"
DEFAULT_AG_DIR = Path.home() / ".gemini/antigravity/brain"
DEFAULT_CODEX_DIR = Path.home() / ".codex/sessions"
DEFAULT_TELEMETRY = STATE_DIR / "telemetry/events.jsonl"

_SKILL_PATH_RE = re.compile(r"skills/([a-zA-Z0-9_-]+)/(?:SKILL\.md|scripts/)")
_USER_INVOCATION_RE = re.compile(r"(?<![a-zA-Z0-9_./:-])[\$/]([a-zA-Z][a-zA-Z0-9_-]{1,80})(?![a-zA-Z0-9_-])")
_CODEX_INJECTED_SKILL_NAME_RE = re.compile(r"<skill>\s*<name>([a-zA-Z0-9_-]+)</name>")
_CODEX_INJECTED_SKILL_BLOCK_RE = re.compile(r"<skill>.*?</skill>", re.DOTALL)
_PROJECT_SCOPED_PREFIXES = ("funup-",)
PROTECTED_SKILLS = {"wilder-mode", "ponytail"}
_LOW_RELEVANCE_SKILLS = {
    "persian-number-utility": "0 次使用 · 波斯语/伊朗证件特定地区工具，无关",
    "make-bot-ui": "0 次使用 · Grok Bot Webhook 定制页，与当前主业无关",
    "migrate-to-shoehorn": "0 次使用 · TS 特定测试库迁移工具，无关",
    "scaffold-exercises": "0 次使用 · 练习题脚手架工具，与研发主业无关",
    "pstack-tdd": "0 次使用 · 与通用 tdd 重复且仅显式触发",
    "pstack-teach": "0 次使用 · 与通用 teach 重复且仅显式触发",
}
_CORE_FLUTTER_SKILLS = {
    "flutter-mobile-development", "flutter-production-engineering",
    "flutter-performance-jank-optimization", "flutter-ui-performance-engineering",
    "flutter-memory-leak-engineering", "flutter-concurrency-memory-performance",
    "flutter-production-build-release", "flutter-reducing-app-size",
    "senior-flutter-architecture", "flutter-animations", "flutter-go-router-engineering",
}


def _git_head_short() -> str:
    try:
        out = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def classify_recommendation(entry: dict[str, Any]) -> tuple[str, str, str]:
    name = entry["name"]
    if name in PROTECTED_SKILLS or name.startswith("wilder-"):
        return "protected", "受保护", "核心基础设施 / Wilder 自研工作流，禁止删除"
    if entry["agent_roles"]:
        return "keep", "建议保留", f"已被角色引用（{', '.join(entry['agent_roles'])}），不可直接删"
    if entry["pinned"]:
        return "keep", "建议保留", "已加入桌面常驻 / 快捷名单"
    if entry["sessions"] > 0 and entry["status"] in ("active", "recent"):
        return "keep", "建议保留", f"近期活跃（{entry['sessions']} 会话，最近 {entry['last_used']}）"
    if entry["sessions"] == 0:
        if name in _LOW_RELEVANCE_SKILLS:
            return "recommended_remove", "建议清除", _LOW_RELEVANCE_SKILLS[name]
        if entry["project_scoped"]:
            return "recommended_remove", "建议清除", "0 次使用 · 旧单项目专属技能，建议迁移或清除"
        if entry["domain"] == "growth/acquisition-seo-content":
            return "recommended_remove", "建议清除", "0 次使用 · 偏 Web/B2B 营销长尾，与客户端主业关联弱"
        if entry["domain"] == "engineering/flutter-dart" and name not in _CORE_FLUTTER_SKILLS:
            return "recommended_remove", "建议清除", "0 次使用 · 细分 Flutter 第三方包封装，未命中过"
        return "review", "按需审阅", "0 次使用 · 通用/特定场景技能，可按需决定去留"
    return "review", "按需审阅", f"沉睡超 90 天（{entry['sessions']} 会话，最近 {entry['last_used']}）"


def _load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _parse_ts(raw: str | None, fallback_mtime: float) -> datetime:
    if raw:
        try:
            dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return datetime.fromtimestamp(fallback_mtime, tz=timezone.utc)


def _build_agent_role_map(routing: dict[str, Any], index: list[dict[str, Any]]) -> dict[str, list[str]]:
    role_map: dict[str, list[str]] = {}
    for role, cfg in (routing.get("agents") or {}).items():
        allowed = set(cfg.get("include_skills") or [])
        inc_subs = set(cfg.get("include_subtrees") or [])
        for e in index:
            if e.get("domain") in inc_subs:
                allowed.add(e["name"])
        for cond in cfg.get("conditional_platform_domains") or []:
            allowed.update(cond.get("skills") or [])
        allowed.difference_update(cfg.get("exclude_skills") or [])
        for sk in allowed:
            role_map.setdefault(sk, []).append(role)
    return {k: sorted(set(v)) for k, v in role_map.items()}


def _classify_domain(name: str, routing: dict[str, Any]) -> tuple[str, list[str]]:
    for dname, subs in (routing.get("domains") or {}).items():
        for sname, cfg in subs.items():
            if name in (cfg.get("skills") or []) or any(fnmatch.fnmatch(name, p) for p in (cfg.get("patterns") or [])):
                return f"{dname}/{sname}", list(cfg.get("requires_platform") or [])
    return "unclassified/other", []


def _record_hit(stats: dict[str, dict[str, Any]], skill: str, ts: datetime, bucket: str, seen: set[str]) -> None:
    if skill in seen or skill not in stats:
        return
    seen.add(skill)
    rec = stats[skill]
    rec[bucket] += 1
    prev = rec["last_used_dt"]
    if prev is None or ts > prev:
        rec["last_used_dt"] = ts


def _scan_antigravity(ag_dir: Path, known: set[str], stats: dict[str, dict[str, Any]]) -> int:
    if not ag_dir.is_dir():
        return 0
    files = list(ag_dir.glob("**/.system_generated/logs/transcript.jsonl"))
    for fp in files:
        seen: set[str] = set()
        mtime = fp.stat().st_mtime
        try:
            with fp.open("r", encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    if "SKILL.md" not in line and "/scripts/" not in line and "<SKILL>" not in line:
                        continue
                    try:
                        obj = json.loads(line)
                    except ValueError:
                        continue
                    typ = obj.get("type")
                    ts = _parse_ts(obj.get("created_at"), mtime)
                    if typ == "USER_INPUT":
                        content = str(obj.get("content") or "")
                        if "<SKILL>" in content or "SKILL.md" in content:
                            for sk in _SKILL_PATH_RE.findall(content):
                                if sk in known:
                                    _record_hit(stats, sk, ts, "antigravity_sessions", seen)
                    elif typ == "PLANNER_RESPONSE":
                        tc = obj.get("tool_calls")
                        if not tc:
                            continue
                        blob = json.dumps(tc, ensure_ascii=False)
                        for sk in _SKILL_PATH_RE.findall(blob):
                            if sk in known:
                                _record_hit(stats, sk, ts, "antigravity_sessions", seen)
        except OSError:
            continue
    return len(files)


def _scan_codex(codex_dir: Path, known: set[str], stats: dict[str, dict[str, Any]]) -> int:
    if not codex_dir.is_dir():
        return 0
    files = list(codex_dir.glob("**/*.jsonl"))
    for fp in files:
        seen: set[str] = set()
        mtime = fp.stat().st_mtime
        try:
            with fp.open("r", encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    if '"response_item"' not in line:
                        continue
                    if "SKILL.md" not in line and "/scripts/" not in line and "$" not in line and "/" not in line:
                        continue
                    try:
                        obj = json.loads(line)
                    except ValueError:
                        continue
                    if obj.get("type") != "response_item":
                        continue
                    payload = obj.get("payload")
                    if not isinstance(payload, dict):
                        continue
                    pt = payload.get("type")
                    role = payload.get("role")
                    ts = _parse_ts(obj.get("timestamp"), mtime)
                    if pt in ("function_call", "custom_tool_call"):
                        blob = json.dumps(payload.get("arguments") or payload.get("input") or "", ensure_ascii=False)
                        for sk in _SKILL_PATH_RE.findall(blob):
                            if sk in known:
                                _record_hit(stats, sk, ts, "codex_sessions", seen)
                    elif pt == "message" and role == "user":
                        content = payload.get("content")
                        text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
                        for sk in _CODEX_INJECTED_SKILL_NAME_RE.findall(text):
                            if sk in known:
                                _record_hit(stats, sk, ts, "codex_sessions", seen)
                        cleaned_text = _CODEX_INJECTED_SKILL_BLOCK_RE.sub(" ", text)
                        for sk in _USER_INVOCATION_RE.findall(cleaned_text):
                            if sk in known:
                                _record_hit(stats, sk, ts, "codex_sessions", seen)
        except OSError:
            continue
    return len(files)


def _scan_telemetry(path: Path, known: set[str], stats: dict[str, dict[str, Any]]) -> int:
    if not path.is_file():
        return 0
    count = 0
    try:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line.strip():
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            count += 1
            if ev.get("event") == "route_query":
                ev_dt = _parse_ts(ev.get("ts"), path.stat().st_mtime) if ev.get("ts") else None
                for sk in ev.get("hits") or []:
                    if sk in known:
                        stats[sk]["telemetry_hits"] += 1
                        prev_tel = stats[sk].get("last_telemetry_dt")
                        if ev_dt is not None and (prev_tel is None or ev_dt > prev_tel):
                            stats[sk]["last_telemetry_dt"] = ev_dt
    except OSError:
        return count
    return count


def build_report(
    *,
    active_days: int = 30,
    dormant_days: int = 90,
    lru_capacity: int = lru_eval.DEFAULT_LRU_CAPACITY,
    ag_dir: Path | None = DEFAULT_AG_DIR,
    codex_dir: Path | None = DEFAULT_CODEX_DIR,
    telemetry_file: Path | None = DEFAULT_TELEMETRY,
    now: datetime | None = None,
) -> dict[str, Any]:
    current = now or datetime.now(timezone.utc)
    routing = _load_json(ROUTING_PATH, {}) or {}
    index = _load_json(INDEX_PATH, []) or []
    zh_summaries = _load_json(ZH_SUMMARIES_PATH, {}) or {}
    pinned_set = set(routing.get("pinned_global") or [])
    role_map = _build_agent_role_map(routing, index)
    known = {e["name"] for e in index}

    raw_stats: dict[str, dict[str, Any]] = {
        name: {"antigravity_sessions": 0, "codex_sessions": 0, "telemetry_hits": 0, "last_used_dt": None, "last_telemetry_dt": None}
        for name in known
    }
    ag_files = _scan_antigravity(ag_dir, known, raw_stats) if ag_dir else 0
    cx_files = _scan_codex(codex_dir, known, raw_stats) if codex_dir else 0
    tel_events = _scan_telemetry(telemetry_file, known, raw_stats) if telemetry_file else 0

    skills: list[dict[str, Any]] = []
    for e in index:
        name = e["name"]
        dom, req_plat = _classify_domain(name, routing)
        st = raw_stats[name]
        sessions = st["antigravity_sessions"] + st["codex_sessions"]
        last_dt = st["last_used_dt"]
        age_days = (current - last_dt).days if last_dt else None

        if sessions == 0:
            status = "never"
        elif age_days is not None and age_days <= active_days:
            status = "active"
        elif age_days is not None and age_days <= dormant_days:
            status = "recent"
        else:
            status = "dormant"

        pinned = name in pinned_set
        roles = role_map.get(name, [])
        project_scoped = name.startswith(_PROJECT_SCOPED_PREFIXES)
        reasons: list[str] = []
        if status in ("never", "dormant") and not pinned and not name.startswith("wilder-") and not roles:
            reasons.append("never_used" if status == "never" else f"dormant_>{dormant_days}d")
            if e.get("explicit_only"):
                reasons.append("explicit_only")
            if project_scoped:
                reasons.append("project_scoped")

        row = {
            "name": name,
            "domain": e.get("domain") or dom,
            "summary_zh": zh_summaries.get(name, ""),
            "description": e.get("description") or "",
            "pinned": pinned,
            "explicit_only": bool(e.get("explicit_only")),
            "requires_platform": req_plat,
            "project_scoped": project_scoped,
            "agent_roles": roles,
            "antigravity_sessions": st["antigravity_sessions"],
            "codex_sessions": st["codex_sessions"],
            "telemetry_hits": st["telemetry_hits"],
            "sessions": sessions,
            "last_used": last_dt.strftime("%Y-%m-%d") if last_dt else None,
            "last_access_ts": max((d for d in (last_dt, st.get("last_telemetry_dt")) if d is not None), default=None).strftime("%Y-%m-%d %H:%M") if (last_dt or st.get("last_telemetry_dt")) else None,
            "_last_access_epoch": max((d.timestamp() for d in (last_dt, st.get("last_telemetry_dt")) if d is not None), default=None),
            "days_since_used": age_days,
            "status": status,
            "prune_candidate": bool(reasons),
            "prune_reasons": reasons,
        }
        lvl, lbl, rsn = classify_recommendation(row)
        row.update({"recommendation": lvl, "recommendation_label": lbl, "recommendation_reason": rsn})
        skills.append(row)

    lru_meta = lru_eval.evaluate_lru(skills, now=current, capacity=lru_capacity, protected_names=PROTECTED_SKILLS)
    skills.sort(key=lambda r: (r["domain"], -r["sessions"], r["name"]))
    summary = {
        "total": len(skills),
        "used": sum(1 for s in skills if s["sessions"] > 0),
        "active": sum(1 for s in skills if s["status"] == "active"),
        "recent": sum(1 for s in skills if s["status"] == "recent"),
        "dormant": sum(1 for s in skills if s["status"] == "dormant"),
        "never": sum(1 for s in skills if s["status"] == "never"),
        "pinned": sum(1 for s in skills if s["pinned"]),
        "prune_candidates": sum(1 for s in skills if s["prune_candidate"]),
        "recommended_remove": sum(1 for s in skills if s["recommendation"] == "recommended_remove"),
        "review": sum(1 for s in skills if s["recommendation"] == "review"),
        "keep": sum(1 for s in skills if s["recommendation"] == "keep"),
        "protected": sum(1 for s in skills if s["recommendation"] == "protected"),
        "lru_capacity": lru_meta["capacity"],
        "lru_evict": lru_meta["evict_count"],
    }
    deleted_doc = _load_json(DELETED_LOG_PATH, {"records": []}) or {"records": []}
    return {
        "generated_at": current.strftime("%Y-%m-%d %H:%M UTC"),
        "repo_root": str(REPO_ROOT),
        "git_backup_commit": _git_head_short(),
        "active_days": active_days,
        "dormant_days": dormant_days,
        "lru": lru_meta,
        "sources": {"antigravity_files": ag_files, "codex_files": cx_files, "telemetry_events": tel_events},
        "summary": summary,
        "skills": skills,
        "deleted_history": list(reversed(deleted_doc.get("records") or [])),
    }


def render_html(report: dict[str, Any], out_path: Path) -> Path:
    tpl = TEMPLATE_PATH.read_text(encoding="utf-8")
    payload = json.dumps(report, ensure_ascii=False).replace("</", "<\\/")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(tpl.replace("__AUDIT_DATA_JSON__", payload), encoding="utf-8")
    return out_path


def print_terminal(report: dict[str, Any], args: argparse.Namespace) -> None:
    s = report["summary"]
    src = report["sources"]
    print(
        f"client-ai 技能树使用统计（{report['generated_at']}）\n"
        f"数据源: Antigravity {src['antigravity_files']} 会话 | Codex {src['codex_files']} 会话 | 遥测 {src['telemetry_events']} 条\n"
        f"总计 {s['total']} | 曾使用 {s['used']} | 🔥活跃(≤{report['active_days']}d) {s['active']} | "
        f"🟢近期 {s['recent']} | 🟡沉睡(>{report['dormant_days']}d) {s['dormant']} | ⚪从未用过 {s['never']} | "
        f"📌常驻 {s['pinned']} | 🧹建议审阅清理 {s['prune_candidates']}\n"
    )
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for sk in report["skills"]:
        if args.domain and not sk["domain"].startswith(args.domain):
            continue
        if args.only_used and sk["sessions"] == 0:
            continue
        if args.only_unused and sk["sessions"] > 0:
            continue
        if args.prune_candidates and not sk["prune_candidate"]:
            continue
        d, sub = sk["domain"].split("/", 1)
        grouped.setdefault(d, {}).setdefault(sub, []).append(sk)

    icons = {"active": "🔥", "recent": "🟢", "dormant": "🟡", "never": "⚪"}
    for d, subs in grouped.items():
        d_items = [x for arr in subs.values() for x in arr]
        d_used = sum(1 for x in d_items if x["sessions"] > 0)
        d_prune = sum(1 for x in d_items if x["prune_candidate"])
        print(f"🌳 {d}  ({d_used}/{len(d_items)} 已用, {d_prune} 待审)")
        for sub, items in subs.items():
            s_used = sum(1 for x in items if x["sessions"] > 0)
            s_prune = sum(1 for x in items if x["prune_candidate"])
            print(f"  ├── {sub}  ({s_used}/{len(items)} 已用, {s_prune} 待审)")
            if args.tree:
                for sk in sorted(items, key=lambda r: (-r["sessions"], r["name"])):
                    pin = " 📌" if sk["pinned"] else ""
                    prn = " 🧹" if sk["prune_candidate"] else ""
                    dt = sk["last_used"] or "—"
                    print(f"  │     {icons[sk['status']]} {sk['name']:<46} {sk['sessions']:>3}会话  {dt}{pin}{prn}")
    if args.summary and not args.tree:
        top = sorted([x for x in report["skills"] if x["sessions"] > 0], key=lambda r: (-r["sessions"], r["name"]))[:15]
        print("\nTop 15 高频使用技能:")
        for sk in top:
            print(f"  {icons[sk['status']]} {sk['name']:<42} {sk['sessions']:>3}会话 (AG:{sk['antigravity_sessions']} CX:{sk['codex_sessions']})  最近 {sk['last_used']}")
    if getattr(args, "lru", False):
        print("\n" + lru_eval.format_lru_terminal(report))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--summary", action="store_true", help="Print domain/subtree rollups and top used skills")
    ap.add_argument("--tree", action="store_true", help="Print indented skill tree")
    ap.add_argument("--lru", action="store_true", help="Print LRU (Least Recently Used) capacity evaluation and eviction tail")
    ap.add_argument("--lru-capacity", type=int, default=lru_eval.DEFAULT_LRU_CAPACITY, help="Target LRU skill cache capacity (default: 100)")
    ap.add_argument("--domain", default="", help="Filter to domain or domain/subtree prefix")
    ap.add_argument("--only-used", action="store_true")
    ap.add_argument("--only-unused", action="store_true")
    ap.add_argument("--prune-candidates", action="store_true")
    ap.add_argument("--active-days", type=int, default=30)
    ap.add_argument("--dormant-days", type=int, default=90)
    ap.add_argument("--antigravity-dir", default=str(DEFAULT_AG_DIR))
    ap.add_argument("--codex-dir", default=str(DEFAULT_CODEX_DIR))
    ap.add_argument("--telemetry-file", default=str(DEFAULT_TELEMETRY))
    ap.add_argument("--no-history", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--html", nargs="?", const=str(DEFAULT_HTML), default="")
    ap.add_argument("--open", action="store_true", help="Open generated HTML in browser")
    args = ap.parse_args(argv)

    report = build_report(
        active_days=args.active_days,
        dormant_days=args.dormant_days,
        lru_capacity=args.lru_capacity,
        ag_dir=None if args.no_history else Path(args.antigravity_dir),
        codex_dir=None if args.no_history else Path(args.codex_dir),
        telemetry_file=None if args.no_history else Path(args.telemetry_file),
    )
    if args.html:
        out = render_html(report, Path(args.html).expanduser())
        print(f"[html] {out}", file=sys.stderr if args.json else sys.stdout)
        if args.open and sys.platform == "darwin":
            subprocess.run(["open", str(out)], check=False)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_terminal(report, args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

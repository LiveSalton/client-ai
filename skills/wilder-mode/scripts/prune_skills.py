#!/usr/bin/env python3
"""Safe skill pruning CLI & local 127.0.0.1 interactive confirmation server."""

from __future__ import annotations

import argparse
import json
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import tree_audit  # noqa: E402

REPO_ROOT = tree_audit.REPO_ROOT
PROTECTED = set(tree_audit.PROTECTED_SKILLS)


def _git_head_short(repo_root: Path) -> str:
    try:
        out = subprocess.run(["git", "-C", str(repo_root), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else "HEAD"
    except (OSError, subprocess.SubprocessError):
        return "HEAD"


def _agent_bound_skills(routing: dict[str, Any]) -> dict[str, list[str]]:
    bound: dict[str, list[str]] = {}
    for role, cfg in (routing.get("agents") or {}).items():
        names = set(cfg.get("include_skills") or [])
        for cond in cfg.get("conditional_platform_domains") or []:
            names.update(cond.get("skills") or [])
        names.difference_update(cfg.get("exclude_skills") or [])
        for nm in names:
            bound.setdefault(nm, []).append(role)
    return bound


def _clean_routing(routing: dict[str, Any], remove_set: set[str]) -> None:
    for key in ("pinned_global", "compat_extra", "read_only_upstream"):
        if isinstance(routing.get(key), list):
            routing[key] = [x for x in routing[key] if x not in remove_set]
    for subs in (routing.get("domains") or {}).values():
        for cfg in subs.values():
            if isinstance(cfg.get("skills"), list):
                cfg["skills"] = [x for x in cfg["skills"] if x not in remove_set]
    for st in routing.get("lifecycle_stages") or []:
        for field in ("owners", "companions"):
            if isinstance(st.get(field), list):
                st[field] = [x for x in st[field] if x not in remove_set]
    for conf in routing.get("conflicts") or []:
        if isinstance(conf.get("skills"), list):
            conf["skills"] = [x for x in conf["skills"] if x not in remove_set]
        if conf.get("prefer") in remove_set:
            conf.pop("prefer", None)
        for rule in conf.get("rules") or []:
            if rule.get("prefer") in remove_set:
                rule.pop("prefer", None)
            if isinstance(rule.get("suppress"), list):
                rule["suppress"] = [x for x in rule["suppress"] if x not in remove_set]


def delete_skills(
    names: list[str],
    *,
    repo_root: Path = REPO_ROOT,
    dry_run: bool = False,
    skip_relink: bool = False,
    meta_by_name: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    clean_names = list(dict.fromkeys(n.strip() for n in names if n and n.strip()))
    if not clean_names:
        raise ValueError("未指定任何要清除的技能")

    skills_dir = (repo_root / "skills").resolve()
    mode_dir = skills_dir / "wilder-mode"
    routing_path = mode_dir / "routing.json"
    zh_path = mode_dir / "skill-summaries-zh.json"
    log_path = repo_root / "evolution" / "deleted-skills-log.json"

    routing = json.loads(routing_path.read_text(encoding="utf-8")) if routing_path.is_file() else {}
    bound = _agent_bound_skills(routing)

    for nm in clean_names:
        if "/" in nm or "\\" in nm or ".." in nm:
            raise ValueError(f"非法技能名称: {nm}")
        if nm in PROTECTED or nm.startswith("wilder-"):
            raise ValueError(f"受保护的核心技能禁止删除: {nm}")
        if nm in bound:
            raise ValueError(f"技能 '{nm}' 已被角色绑定 ({', '.join(sorted(bound[nm]))})，请先解绑")
        target = (skills_dir / nm).resolve()
        if not target.is_relative_to(skills_dir) or not target.is_dir():
            raise ValueError(f"技能目录不存在: {nm}")

    backup_sha = _git_head_short(repo_root)
    ts = datetime.now(timezone.utc)
    restore_paths = " ".join(f"skills/{nm}" for nm in clean_names)
    restore_cmd = f'git -C "{repo_root}" checkout {backup_sha} -- {restore_paths}'

    records_detail = []
    for nm in clean_names:
        m = (meta_by_name or {}).get(nm, {})
        records_detail.append({
            "name": nm,
            "domain": m.get("domain", ""),
            "summary_zh": m.get("summary_zh", ""),
            "recommendation": m.get("recommendation", ""),
            "reason": m.get("recommendation_reason", ""),
            "sessions": m.get("sessions", 0),
            "last_used": m.get("last_used"),
        })

    log_entry = {
        "id": f"del-{ts.strftime('%Y%m%d-%H%M%S')}",
        "deleted_at": ts.strftime("%Y-%m-%d %H:%M UTC"),
        "git_backup_commit": backup_sha,
        "count": len(clean_names),
        "skills": records_detail,
        "restore_cmd": restore_cmd,
    }
    if dry_run:
        return {"dry_run": True, "deleted": clean_names, "git_backup_commit": backup_sha, "log_entry": log_entry}

    for nm in clean_names:
        shutil.rmtree(skills_dir / nm)

    remove_set = set(clean_names)
    if routing_path.is_file():
        _clean_routing(routing, remove_set)
        routing_path.write_text(json.dumps(routing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if zh_path.is_file():
        zh_doc = json.loads(zh_path.read_text(encoding="utf-8"))
        for nm in clean_names:
            zh_doc.pop(nm, None)
        zh_path.write_text(json.dumps(zh_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    log_doc = json.loads(log_path.read_text(encoding="utf-8")) if log_path.is_file() else {"schema_version": 1, "records": []}
    log_doc.setdefault("records", []).append(log_entry)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(log_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if not skip_relink and (skills_dir / "link-client-skills").is_file():
        subprocess.run(
            [sys.executable, str(skills_dir / "link-client-skills"), "--scope", "global", "--profile", "all", "--prune"],
            capture_output=True,
            text=True,
            check=False,
        )
        _sync_secondary_global_dirs(skills_dir)

    return {"dry_run": False, "deleted": clean_names, "git_backup_commit": backup_sha, "log_entry": log_entry}


def _sync_secondary_global_dirs(skills_dir: Path) -> None:
    live = sorted(p for p in skills_dir.iterdir() if p.is_dir() and (p / "SKILL.md").is_file())
    for extra in (Path.home() / ".claude/skills", Path.home() / ".codex/skills"):
        if not extra.is_dir():
            continue
        for item in list(extra.iterdir()):
            if item.is_symlink():
                try:
                    raw_tgt = str(item.readlink())
                except OSError:
                    continue
                if raw_tgt.startswith(str(skills_dir)) and not item.exists():
                    item.unlink(missing_ok=True)
        for sk in live:
            dest = extra / sk.name
            if not dest.exists() and not dest.is_symlink():
                try:
                    dest.symlink_to(sk)
                except OSError:
                    pass


def _make_handler(csrf_token: str, repo_root: Path):
    class PruneHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:  # quiet stdout
            return

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path in ("/", "/index.html"):
                report = tree_audit.build_report()
                report["server_mode"] = True
                report["csrf_token"] = csrf_token
                tpl = tree_audit.TEMPLATE_PATH.read_text(encoding="utf-8")
                payload = json.dumps(report, ensure_ascii=False).replace("</", "<\\/")
                body = tpl.replace("__AUDIT_DATA_JSON__", payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/api/report":
                report = tree_audit.build_report()
                report["server_mode"] = True
                report["csrf_token"] = csrf_token
                self._send_json(200, report)
                return
            self._send_json(404, {"ok": False, "error": "not found"})

        def do_POST(self) -> None:
            if self.path != "/api/delete":
                self._send_json(404, {"ok": False, "error": "not found"})
                return
            if self.headers.get("X-Prune-Token", "") != csrf_token:
                self._send_json(403, {"ok": False, "error": "CSRF token invalid"})
                return
            length = int(self.headers.get("Content-Length") or "0")
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                names = body.get("skills") or []
                if not isinstance(names, list):
                    raise ValueError("skills must be a list")
                prev_report = tree_audit.build_report()
                meta_map = {s["name"]: s for s in prev_report["skills"]}
                res = delete_skills(names, repo_root=repo_root, meta_by_name=meta_map)
                fresh = tree_audit.build_report()
                fresh["server_mode"] = True
                fresh["csrf_token"] = csrf_token
                self._send_json(200, {"ok": True, "result": res, "report": fresh})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})

    return PruneHandler


def serve(port: int, open_browser: bool, repo_root: Path = REPO_ROOT) -> int:
    token = secrets.token_hex(16)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), _make_handler(token, repo_root))
    url = f"http://127.0.0.1:{port}/"
    print(f"[prune-server] listening on {url} (Ctrl+C to stop)", flush=True)
    if open_browser and sys.platform == "darwin":
        subprocess.run(["open", url], check=False)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[prune-server] stopped")
    finally:
        httpd.server_close()
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--serve", action="store_true", help="Start local 127.0.0.1 confirmation dashboard server")
    ap.add_argument("--port", type=int, default=18765)
    ap.add_argument("--open", action="store_true", help="Open server URL in default browser")
    ap.add_argument("--skills", default="", help="Comma-separated skill names to delete")
    ap.add_argument("--confirm", action="store_true", help="Required flag to actually delete skills in CLI mode")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    if args.serve:
        return serve(args.port, args.open)

    names = [s.strip() for s in args.skills.split(",") if s.strip()]
    if not names:
        ap.error("Provide --serve OR --skills <a,b> [--dry-run | --confirm]")
    if not args.dry_run and not args.confirm:
        ap.error("Refusing to delete without --confirm (or pass --dry-run to preview)")
    try:
        rep = tree_audit.build_report()
        res = delete_skills(names, dry_run=args.dry_run, meta_by_name={s["name"]: s for s in rep["skills"]})
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

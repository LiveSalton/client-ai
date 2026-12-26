#!/usr/bin/env python3
"""Phase-boundary self-evolution queue, sanitizer, deduper & habit ledger."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

MODE = Path(__file__).resolve().parents[1]
REPO_ROOT = MODE.parents[1]
ROUTING_PATH = MODE / "routing.json"
EVOLUTION_DIR = REPO_ROOT / "evolution"
QUEUE_PATH = EVOLUTION_DIR / "queue.jsonl"
LEDGER_PATH = EVOLUTION_DIR / "ledger.json"
HABITS_PATH = EVOLUTION_DIR / "operator-habits.json"
TELEMETRY_PATH = Path(
    os.environ.get("CLIENT_AI_STATE_DIR", str(Path.home() / ".local/state/client-ai"))
) / "telemetry" / "events.jsonl"
AUDIT_SCRIPT = REPO_ROOT / "skills/wilder-skill-iteration-work-flow/scripts/audit_skill.py"
MAX_PENDING = 30
MAX_HABITS = 25
DECAY_DAYS = 60
ALLOWED_KINDS = ("routing_miss", "user_correction", "habit", "skill_gap", "bloat_prune", "agent_drift", "script_failure")
MUTATION_KINDS = {"routing_miss", "skill_gap", "bloat_prune", "agent_drift", "script_failure", "user_correction"}

_SECRET_PATTERNS = (
    re.compile(r"/Users/[^/\s\"']+"),
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]+"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{12,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"),
)


def _load_audit_identifiers(project_root: Path | None) -> dict[str, str]:
    if not project_root or not project_root.is_dir() or not AUDIT_SCRIPT.is_file():
        return {}
    try:
        spec = importlib.util.spec_from_file_location("_audit_skill", str(AUDIT_SCRIPT))
        if not spec or not spec.loader:
            return {}
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return dict(mod.collect_project_identifiers(project_root, MODE))
    except Exception:
        return {}


def sanitize_text(text: str, project_root: Path | None = None) -> str:
    cleaned = text.strip()
    for pat in _SECRET_PATTERNS:
        cleaned = pat.sub("[REDACTED]", cleaned)
    for tok in _load_audit_identifiers(project_root):
        if tok:
            cleaned = cleaned.replace(tok, "[REDACTED_ID]")
    return cleaned[:400]


def make_fingerprint(kind: str, target: str, evidence: str) -> str:
    norm = re.sub(r"\s+", " ", evidence.casefold()).strip()
    raw = f"{kind}|{target.casefold().strip()}|{norm}"
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    path.write_text(text, encoding="utf-8")


def _read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _is_upstream_protected(target: str, routing: dict[str, Any]) -> bool:
    low = target.casefold()
    if low.startswith("plugins/") or "/plugins/" in low:
        return True
    for name in routing.get("read_only_upstream") or []:
        if re.search(rf"(?<![a-z0-9_-]){re.escape(name.casefold())}(?![a-z0-9_-])", low):
            if "routing.json" not in low:
                return True
    return False


def add_item(
    *,
    kind: str,
    target: str,
    evidence: str,
    diff: str = "",
    project_root: Path | None = None,
    queue_path: Path = QUEUE_PATH,
    ledger_path: Path = LEDGER_PATH,
    routing_path: Path = ROUTING_PATH,
    now: datetime | None = None,
) -> dict[str, Any]:
    if kind not in ALLOWED_KINDS:
        raise ValueError(f"invalid kind '{kind}' (allowed: {', '.join(ALLOWED_KINDS)})")
    if not evidence.strip():
        raise ValueError("G1 violation: evidence cannot be empty")
    routing = _read_json(routing_path, {})
    ts = (now or datetime.now(timezone.utc)).isoformat()
    safe_evidence = sanitize_text(evidence, project_root)
    safe_diff = sanitize_text(diff, project_root)
    effective_target = target.strip()
    note = ""
    if _is_upstream_protected(effective_target, routing):
        note = f"read_only_upstream: rerouted from {effective_target} to routing.json guardrail"
        effective_target = "skills/wilder-mode/routing.json#conflicts"

    fp = make_fingerprint(kind, effective_target, safe_evidence)
    ledger = _read_json(ledger_path, {"schema_version": 1, "entries": []})
    if any(e.get("fingerprint") == fp and e.get("status") == "rejected" for e in ledger.get("entries", [])):
        return {"status": "suppressed_rejected", "fingerprint": fp}

    rows = _read_jsonl(queue_path)
    for row in rows:
        if row.get("fingerprint") == fp and row.get("status") == "pending":
            row["seen_count"] = int(row.get("seen_count", 1)) + 1
            row["last_seen"] = ts
            _write_jsonl(queue_path, rows)
            return {"status": "deduped", "item": row}

    pending_count = sum(1 for r in rows if r.get("status") == "pending")
    if pending_count >= MAX_PENDING:
        raise ValueError(f"G3 cap reached: {MAX_PENDING} pending items; run sweep/decide first")

    item = {
        "id": f"ev-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{len(rows) + 1:03d}",
        "fingerprint": fp,
        "ts": ts,
        "last_seen": ts,
        "kind": kind,
        "target": effective_target,
        "evidence": safe_evidence,
        "proposed_diff": safe_diff,
        "note": note,
        "seen_count": 1,
        "status": "pending",
    }
    rows.append(item)
    _write_jsonl(queue_path, rows)
    return {"status": "added", "item": item}


def decide_item(
    item_id: str,
    decision: str,
    *,
    g5_passed: bool = False,
    queue_path: Path = QUEUE_PATH,
    ledger_path: Path = LEDGER_PATH,
) -> dict[str, Any]:
    rows = _read_jsonl(queue_path)
    item = next((r for r in rows if r.get("id") == item_id), None)
    if not item:
        raise ValueError(f"unknown item id: {item_id}")
    if decision == "accepted":
        if not str(item.get("evidence", "")).strip():
            raise ValueError("G1 violation: cannot accept item without evidence")
        if item.get("kind") in MUTATION_KINDS and not g5_passed:
            raise ValueError("G5 violation: pass --g5-passed after independent verification before accepting")
    item["status"] = decision
    item["decided_at"] = datetime.now(timezone.utc).isoformat()
    _write_jsonl(queue_path, rows)
    ledger = _read_json(ledger_path, {"schema_version": 1, "entries": []})
    ledger.setdefault("entries", []).append(
        {"id": item["id"], "fingerprint": item["fingerprint"], "kind": item["kind"], "target": item["target"], "status": decision, "ts": item["decided_at"]}
    )
    _write_json(ledger_path, ledger)
    return item


def add_habit(
    *,
    habit_id: str,
    scope: str,
    rule: str,
    source: str,
    habits_path: Path = HABITS_PATH,
) -> dict[str, Any]:
    data = _read_json(habits_path, {"schema_version": 1, "max_entries": MAX_HABITS, "habits": []})
    habits = data.setdefault("habits", [])
    cap = int(data.get("max_entries", MAX_HABITS))
    existing = next((h for h in habits if h.get("id") == habit_id), None)
    if existing:
        existing.update({"scope": scope, "rule": rule, "source": source, "last_verified": datetime.now(timezone.utc).strftime("%Y-%m-%d")})
    else:
        if len(habits) >= cap:
            raise ValueError(f"G3 cap reached: operator-habits.json max_entries={cap}; merge or retire an entry first")
        habits.append({"id": habit_id, "scope": scope, "rule": rule, "source": source, "last_verified": datetime.now(timezone.utc).strftime("%Y-%m-%d")})
    _write_json(habits_path, data)
    return data


def sweep(
    *,
    queue_path: Path = QUEUE_PATH,
    ledger_path: Path = LEDGER_PATH,
    habits_path: Path = HABITS_PATH,
    telemetry_path: Path = TELEMETRY_PATH,
    now: datetime | None = None,
) -> dict[str, Any]:
    current = now or datetime.now(timezone.utc)
    cutoff = current - timedelta(days=DECAY_DAYS)
    rows = _read_jsonl(queue_path)
    ledger = _read_json(ledger_path, {"schema_version": 1, "entries": []})
    stale_ids: list[str] = []
    for row in rows:
        if row.get("status") != "pending" or int(row.get("seen_count", 1)) > 1:
            continue
        last_seen = datetime.fromisoformat(row.get("last_seen") or row["ts"])
        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)
        if last_seen < cutoff:
            row["status"] = "stale"
            stale_ids.append(row["id"])
            ledger.setdefault("entries", []).append(
                {"id": row["id"], "fingerprint": row["fingerprint"], "kind": row["kind"], "target": row["target"], "status": "stale", "ts": current.isoformat()}
            )
    if stale_ids:
        _write_jsonl(queue_path, rows)
        _write_json(ledger_path, ledger)

    zero_hits: Counter[str] = Counter()
    for ev in _read_jsonl(telemetry_path):
        if ev.get("event") == "route_zero_hit":
            q = " ".join(ev.get("query") or []).strip().casefold()
            if q:
                zero_hits[q] += 1
    repeated_zero = {q: c for q, c in zero_hits.items() if c >= 2}
    habits = _read_json(habits_path, {"habits": []}).get("habits", [])
    pending = sum(1 for r in rows if r.get("status") == "pending")
    return {"stale_archived": stale_ids, "repeated_zero_hits": repeated_zero, "pending_count": pending, "habit_count": len(habits), "habit_cap": MAX_HABITS}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_add = sub.add_parser("add")
    p_add.add_argument("--kind", required=True, choices=ALLOWED_KINDS)
    p_add.add_argument("--target", required=True)
    p_add.add_argument("--evidence", required=True)
    p_add.add_argument("--diff", default="")
    p_add.add_argument("--project-root", default="")
    p_list = sub.add_parser("list")
    p_list.add_argument("--status", default="pending")
    p_dec = sub.add_parser("decide")
    p_dec.add_argument("item_id")
    grp = p_dec.add_mutually_exclusive_group(required=True)
    grp.add_argument("--accept", action="store_true")
    grp.add_argument("--reject", action="store_true")
    grp.add_argument("--defer", action="store_true")
    p_dec.add_argument("--g5-passed", action="store_true")
    p_hab = sub.add_parser("add-habit")
    p_hab.add_argument("--id", required=True)
    p_hab.add_argument("--scope", required=True)
    p_hab.add_argument("--rule", required=True)
    p_hab.add_argument("--source", required=True)
    sub.add_parser("sweep")
    args = ap.parse_args(argv)

    try:
        if args.cmd == "add":
            proj = Path(args.project_root).resolve() if args.project_root else None
            out = add_item(kind=args.kind, target=args.target, evidence=args.evidence, diff=args.diff, project_root=proj)
        elif args.cmd == "list":
            rows = _read_jsonl(QUEUE_PATH)
            out = [r for r in rows if args.status == "all" or r.get("status") == args.status]
        elif args.cmd == "decide":
            dec = "accepted" if args.accept else ("rejected" if args.reject else "deferred")
            out = decide_item(args.item_id, dec, g5_passed=args.g5_passed)
        elif args.cmd == "add-habit":
            out = add_habit(habit_id=args.id, scope=args.scope, rule=args.rule, source=args.source)
        else:
            out = sweep()
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

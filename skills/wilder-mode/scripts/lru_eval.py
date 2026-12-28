#!/usr/bin/env python3
"""LRU (Least Recently Used) capacity evaluation for client-ai skills.

Models the skill catalog as a bounded cache of capacity C (default 100):
- Rank 1 = MRU (Most Recently Used); Rank N = LRU tail (coldest / never used).
- Fuses Antigravity, Codex, and wilder-mode telemetry timestamps for last access.
- Protects core `wilder-*` / `ponytail` and agent-bound skills from auto-eviction
  while still reporting their honest LRU rank, and walks from Rank N upward to
  mark `max(0, N - C)` evictable tail skills as `lru_evict = True`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

DEFAULT_LRU_CAPACITY = 100

ZONE_LABELS = {
    "hot": "MRU 热区",
    "warm": "温热区",
    "cold": "LRU 冷却",
    "evict": "LRU 超容淘汰",
}


def evaluate_lru(
    skills: list[dict[str, Any]],
    *,
    now: datetime,
    capacity: int = DEFAULT_LRU_CAPACITY,
    protected_names: set[str] | None = None,
) -> dict[str, Any]:
    cap = max(1, int(capacity))
    prot = protected_names or set()

    def _is_exempt(row: dict[str, Any]) -> tuple[bool, str]:
        nm = row["name"]
        if nm in prot or nm.startswith("wilder-"):
            return True, "受保护核心技能"
        if row.get("agent_roles"):
            return True, f"角色绑定 ({','.join(row['agent_roles'])})"
        return False, ""

    def _mru_sort_key(row: dict[str, Any]) -> tuple[int, float, int, int, int, str]:
        epoch = row.get("_last_access_epoch")
        has_access = 1 if (epoch is not None or row.get("sessions", 0) > 0) else 0
        ts_val = float(epoch) if epoch is not None else -1.0
        exempt_flag = 1 if _is_exempt(row)[0] else 0
        # Higher has_access, newer ts_val, more sessions/telemetry, exempt before unexempt ties -> closer to MRU Rank 1
        return (
            -has_access,
            -ts_val,
            -int(row.get("sessions", 0)),
            -int(row.get("telemetry_hits", 0)),
            -exempt_flag,
            row["name"],
        )

    ordered = sorted(skills, key=_mru_sort_key)
    total = len(ordered)

    for idx, row in enumerate(ordered, start=1):
        exempt, exempt_reason = _is_exempt(row)
        epoch = row.get("_last_access_epoch")
        if epoch is not None:
            idle_days: int | None = max(0, int((now.timestamp() - float(epoch)) // 86400))
        else:
            idle_days = None
        row["lru_rank"] = idx
        row["lru_idle_days"] = idle_days
        row["lru_exempt"] = exempt
        row["lru_exempt_reason"] = exempt_reason
        row["lru_evict"] = False
        row["lru_eviction_order"] = None

    overflow = max(0, total - cap)
    evict_names: list[str] = []
    if overflow > 0:
        for row in reversed(ordered):
            if len(evict_names) >= overflow:
                break
            if row["lru_exempt"]:
                continue
            row["lru_evict"] = True
            evict_names.append(row["name"])
            row["lru_eviction_order"] = len(evict_names)

    for row in ordered:
        idle = row["lru_idle_days"]
        if row["lru_evict"]:
            zone = "evict"
        elif idle is None or idle > 30:
            zone = "cold"
        elif idle > 7:
            zone = "warm"
        else:
            zone = "hot"
        row["lru_zone"] = zone
        row["lru_zone_label"] = ZONE_LABELS[zone]
        row.pop("_last_access_epoch", None)

    evictable_pool = sum(1 for r in ordered if not r["lru_exempt"])
    return {
        "capacity": cap,
        "total": total,
        "overflow": overflow,
        "evictable_pool": evictable_pool,
        "exempt_count": total - evictable_pool,
        "evict_count": len(evict_names),
        "evict_skills": evict_names,
        "mru_head": ordered[0]["name"] if ordered else None,
        "lru_tail": ordered[-1]["name"] if ordered else None,
    }


def format_lru_terminal(report: dict[str, Any], tail_limit: int = 25) -> str:
    lru = report.get("lru") or {}
    lines = [
        f"=== LRU 容量评估（当前 {lru.get('total', 0)} / 目标容量 {lru.get('capacity', DEFAULT_LRU_CAPACITY)} · 超容待淘汰 {lru.get('evict_count', 0)} 个）===",
        f"MRU 队首(最近刚用): {lru.get('mru_head') or '—'} | LRU 队尾(最久未用): {lru.get('lru_tail') or '—'} | 免自动淘汰(核心/角色绑定): {lru.get('exempt_count', 0)} 个",
    ]
    by_rank_desc = sorted(report.get("skills") or [], key=lambda s: -int(s.get("lru_rank") or 0))
    evicted = [s for s in by_rank_desc if s.get("lru_evict")]
    if evicted:
        lines.append("\n[LRU 超容淘汰清单（按队尾淘汰先后 #1 -> #K）]:")
        for s in sorted(evicted, key=lambda x: int(x.get("lru_eviction_order") or 0)):
            idle = "从未访问" if s.get("lru_idle_days") is None else f"闲置 {s['lru_idle_days']}d"
            lines.append(
                f"  淘汰#{s['lru_eviction_order']:<2} [Rank {s['lru_rank']:>3}/{lru['total']}] "
                f"{s['name']:<40} ({idle}, {s['sessions']}会话)  {s.get('summary_zh', '')}"
            )
    else:
        lines.append("\n[当前技能总数未超出 LRU 容量上限，无超容淘汰项]")

    lines.append(f"\n[LRU 队尾最冷 Top {min(tail_limit, len(by_rank_desc))}（含免淘汰项真实冷热位置）]:")
    for s in by_rank_desc[:tail_limit]:
        idle = "从未访问" if s.get("lru_idle_days") is None else f"闲置 {s['lru_idle_days']:>3}d"
        tag = f"淘汰#{s['lru_eviction_order']}" if s.get("lru_evict") else ("免淘汰:" + s["lru_exempt_reason"] if s.get("lru_exempt") else s.get("lru_zone_label", ""))
        lines.append(f"  Rank {s['lru_rank']:>3}/{lru['total']}  {s['name']:<40} {idle:<10} {s['sessions']:>3}会话  [{tag}]")
    return "\n".join(lines)

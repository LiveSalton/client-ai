#!/usr/bin/env python3
"""
Project-agnostic Ranking Trend Comparison, Fluctuation Attribution & Tiered ASO Optimizer
for `wilder-store-aso-work-flow` (Modules 2 & 3).
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from project_config import ProjectAnalyticsConfig


def _pct_change(prev: int, curr: int) -> str:
    if prev <= 0:
        return f"+{curr * 100:.1f}% (新突破)" if curr > 0 else "0.0%"
    diff_pct = (curr - prev) * 100.0 / prev
    sign = "+" if diff_pct >= 0 else ""
    return f"{sign}{diff_pct:.1f}%"


def analyze_us_keywords(
    cfg: ProjectAnalyticsConfig,
    asoworld_data: dict[str, Any],
    baseline_snapshot: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    raw_kw = asoworld_data.get("keywords", {}) or {}
    base_kw_map: dict[str, int | None] = {}
    if baseline_snapshot and isinstance(baseline_snapshot.get("asoworld_keywords"), dict) and baseline_snapshot["asoworld_keywords"]:
        for k, v in baseline_snapshot["asoworld_keywords"].items():
            base_kw_map[k] = v.get("rank") if isinstance(v, dict) else v
    else:
        base_kw_map = dict(cfg.keyword_rank_baseline)

    rows: list[dict[str, Any]] = []
    for word, info in raw_kw.items():
        r_raw = info.get("rank") if isinstance(info, dict) else None
        curr_rank = int(r_raw) if (isinstance(r_raw, int) and r_raw > 0) else None
        raw_hot = int(info.get("hot") or 0) if isinstance(info, dict) else 0
        hot = raw_hot if raw_hot > 0 else 0
        prev_rank = base_kw_map.get(word)

        delta: int | None = None
        if curr_rank is not None and prev_rank is not None:
            delta = prev_rank - curr_rank

        if curr_rank is not None and curr_rank <= 10:
            badge = "Top 10 🔥"
            status = f"位于 Top 10 (↑{delta})" if (delta and delta > 0) else "稳居 Top 10"
        elif curr_rank is not None and curr_rank <= 20:
            badge = "Top 20 ⚡"
            if delta and delta > 0:
                status = f"上升 {delta} 位 (逼近 Top 10)" if curr_rank <= 13 else f"上升 {delta} 位"
            elif delta and delta < 0:
                status = f"微调 ↓{abs(delta)} 位"
            else:
                status = "稳居 Top 20"
        elif curr_rank is not None:
            badge = "Top 30" if curr_rank <= 30 else "Top 50"
            status = f"↑{delta} 位" if (delta and delta > 0) else (f"保持前列竞争区 (↓{abs(delta)})" if (delta and delta < 0) else "保持前列竞争区")
        else:
            badge = "未入榜"
            status = "待突破前 50"

        rows.append(
            {
                "keyword": word,
                "hot": hot,
                "prev_rank": prev_rank,
                "curr_rank": curr_rank,
                "delta": delta,
                "badge": badge,
                "status_text": status,
            }
        )

    rows.sort(key=lambda x: (x["curr_rank"] if x["curr_rank"] is not None else 999, -x["hot"]))
    return rows


NON_LATIN_LANGS = {
    "zh", "ja", "ko", "ru", "uk", "be", "bg", "sr", "ar", "fa", "ur", "he",
    "hi", "bn", "mr", "ta", "te", "gu", "kn", "ml", "pa", "th", "el", "am", "my", "km", "lo",
}
EN_PROSE_MARKERS = {
    "the", "and", "with", "your", "from", "this", "that", "while", "when", "where",
    "which", "without", "into", "through", "between", "because", "whether", "should", "would", "could",
}


def _english_noise_ratio(locale: str, text: str, allowed_tokens: set[str]) -> float:
    if locale.startswith("en") or not text:
        return 0.0
    lang = locale.split("-")[0].split("_")[0].lower()
    ascii_words = [t.lower() for t in re.findall(r"\b[a-zA-Z]{3,}\b", text)]
    total_words = max(len(re.findall(r"\w+", text)), 1)
    if lang in NON_LATIN_LANGS:
        noise_cnt = sum(1 for t in ascii_words if t not in allowed_tokens)
        return round(noise_cnt * 100.0 / total_words, 1)
    en_markers = sum(1 for t in ascii_words if t in EN_PROSE_MARKERS)
    return round(min(en_markers * 4.0 * 100.0 / total_words, 100.0), 1)


def _extract_query_rank(q_obj: dict[str, Any], target_name: str) -> int | None:
    by_t = q_obj.get("ranks_by_target") or {}
    if target_name in by_t:
        return by_t[target_name]
    if target_name == "lite" and "lite_rank" in q_obj:
        return q_obj.get("lite_rank")
    return q_obj.get("target_rank") or q_obj.get("origin_rank")


def analyze_global_serp(
    cfg: ProjectAnalyticsConfig,
    target_name: str,
    serp_data: dict[str, Any],
    baseline_serp: dict[str, Any] | None = None,
    us_keywords: list[dict[str, Any]] | None = None,
    metadata_variants: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    prev_map = baseline_serp or {}
    meta_map = metadata_variants or {}
    loc_meta = cfg.locale_meta_map
    us_best_kw = next((k for k in (us_keywords or []) if k["curr_rank"] is not None), None)

    rows: list[dict[str, Any]] = []
    for loc, item in serp_data.items():
        l_cfg = loc_meta.get(loc, {"flag": "🌐", "country_cn": loc})
        mq = item.get("main_query", {})
        aq = item.get("alt_query", {})
        c_main = _extract_query_rank(mq, target_name)
        c_alt = _extract_query_rank(aq, target_name)
        q_main = mq.get("query", "")
        q_alt = aq.get("query", "")

        us_kw_note = ""
        candidates = [r for r in (c_main, c_alt) if isinstance(r, int) and r > 0]
        if loc == "en-US" and cfg.default_region == "US" and us_best_kw and us_best_kw["curr_rank"]:
            candidates.append(us_best_kw["curr_rank"])
            us_kw_note = f"{us_best_kw['keyword']} #{us_best_kw['curr_rank']}"

        best_rank = min(candidates) if candidates else None

        prev_item = prev_map.get(loc, {})
        p_main = _extract_query_rank(prev_item.get("main_query", {}), target_name)
        p_alt = _extract_query_rank(prev_item.get("alt_query", {}), target_name)
        prev_cands = [r for r in (p_main, p_alt) if isinstance(r, int) and r > 0]
        prev_best = min(prev_cands) if prev_cands else None

        if best_rank is not None and prev_best is not None:
            diff = prev_best - best_rank
            shift_label = f"↑{diff} (原#{prev_best})" if diff > 0 else (f"↓{abs(diff)} (原#{prev_best})" if diff < 0 else "持平")
        elif best_rank is not None and prev_best is None:
            shift_label = f"新入榜 #{best_rank}"
        elif best_rank is None and prev_best is not None:
            shift_label = f"跌出前30 (原#{prev_best})"
        else:
            shift_label = "未入前30"

        top3 = mq.get("top_3") or aq.get("top_3") or []
        top1_str = f"{top3[0]['title']} ({top3[0]['rating']}★)" if top3 else "N/A"

        variant = meta_map.get(loc, {})
        full_desc = variant.get("full_description", "")
        short_desc = variant.get("short_description", "")
        title_txt = variant.get("app_name", "")
        noise_pct = _english_noise_ratio(loc, f"{short_desc}\n{full_desc}", cfg.allowed_tech_tokens)
        tier = "top10" if (best_rank and best_rank <= 10) else ("top20" if (best_rank and best_rank <= 20) else "weak")

        rows.append(
            {
                "locale": loc,
                "flag": l_cfg.get("flag", "🌐"),
                "country_cn": l_cfg.get("country_cn", loc),
                "main_query": q_main,
                "main_rank": c_main,
                "alt_query": q_alt,
                "alt_rank": c_alt,
                "us_kw_note": us_kw_note,
                "best_rank": best_rank,
                "prev_best": prev_best,
                "shift_label": shift_label,
                "tier": tier,
                "top1_competitor": top1_str,
                "top3_competitors": top3[:3],
                "title_len": len(title_txt),
                "short_len": len(short_desc),
                "english_noise_pct": noise_pct,
                "source": item.get("_source", "live"),
            }
        )

    rows.sort(key=lambda r: (r["best_rank"] if r["best_rank"] is not None else 999, r["locale"]))
    return {
        "total_locales": len(rows),
        "top10_count": sum(1 for r in rows if r["tier"] == "top10"),
        "top11_20_count": sum(1 for r in rows if r["tier"] == "top20"),
        "weak_count": sum(1 for r in rows if r["tier"] == "weak"),
        "rows": rows,
    }


def analyze_ga4_and_funnel(
    cfg: ProjectAnalyticsConfig,
    ga4_data: dict[str, Any],
    voided_data: dict[str, Any],
) -> dict[str, Any]:
    ev_m = cfg.event_mapping
    daily_rows = ga4_data.get("daily_rows", [])
    complete_days = [d for d in daily_rows if not d.get("is_partial")]
    partial_day = next((d for d in reversed(daily_rows) if d.get("is_partial")), None)

    if len(complete_days) >= 2:
        prev_d, curr_d = complete_days[-2], complete_days[-1]
    elif len(daily_rows) >= 2:
        prev_d, curr_d = daily_rows[-2], daily_rows[-1]
    elif len(daily_rows) == 1:
        prev_d = curr_d = daily_rows[0]
    else:
        prev_d = curr_d = {"date": "N/A", "active_users": 0, "event_count": 0, "events": {}}

    def ev_stat(day_obj: dict[str, Any] | None, ev_name: str, field: str = "count") -> int:
        if not day_obj or not ev_name:
            return 0
        return int(day_obj.get("events", {}).get(ev_name, {}).get(field, 0))

    fo_ev = ev_m.get("first_open", "first_open")
    p_dau, c_dau = prev_d.get("active_users", 0), curr_d.get("active_users", 0)
    p_fo, c_fo = ev_stat(prev_d, fo_ev, "users"), ev_stat(curr_d, fo_ev, "users")
    p_open, c_open = ev_stat(prev_d, ev_m["app_open"]), ev_stat(curr_d, ev_m["app_open"])
    p_ev, c_ev = prev_d.get("event_count", 0), curr_d.get("event_count", 0)
    p_act_c, c_act_c = ev_stat(prev_d, ev_m["core_action"]), ev_stat(curr_d, ev_m["core_action"])
    p_act_u, c_act_u = ev_stat(prev_d, ev_m["core_action"], "users"), ev_stat(curr_d, ev_m["core_action"], "users")
    c_cov = round(c_act_u * 100.0 / c_dau, 1) if c_dau > 0 else 0.0

    def _trend(prev_v: int, curr_v: int, up: str, flat: str, down: str) -> str:
        return up if curr_v > prev_v else (flat if curr_v == prev_v else down)

    def _m_row(metric: str, pv: str, cv: str, p_num: int, c_num: int, part_v: str, insight: str) -> dict[str, str]:
        return {"metric": metric, "prev_val": pv, "curr_val": cv, "dod_pct": _pct_change(p_num, c_num), "partial_val": part_v, "insight": insight}

    engagement_comparison = [
        _m_row("DAU（独立活跃用户）", f"{p_dau} 人", f"{c_dau} 人", p_dau, c_dau, f"{partial_day['active_users']} 人" if partial_day else "-",
               _trend(p_dau, c_dau, "搜索排名提升带动真实独立活跃用户显著扩容", "日常活跃水位保持平稳", "受自然波动影响活跃用户小幅回落")),
        _m_row(f"新增激活用户 (`{fo_ev}`)", f"{p_fo} 人", f"{c_fo} 人", p_fo, c_fo, f"{ev_stat(partial_day, fo_ev, 'users')} 人" if partial_day else "-",
               _trend(p_fo, c_fo, "商店自然搜索带来新装增量", "新增获取保持平稳", "新装激活较前一日有所回落")),
        _m_row(f"应用启动次数 (`{ev_m['app_open']}`)", f"{p_open} 次", f"{c_open} 次", p_open, c_open, f"{ev_stat(partial_day, ev_m['app_open'])} 次" if partial_day else "-",
               _trend(p_open, c_open, "用户启动频次环比上升，高频进入工作流", "启动频次保持稳定", "启动频次随活跃基数同步回落")),
        _m_row("事件总数（Engagement）", f"{p_ev:,} 次", f"{c_ev:,} 次", p_ev, c_ev, f"{partial_day['event_count']:,} 次" if partial_day else "-",
               _trend(p_ev, c_ev, "端内整体交互深度同步跃升", "交互活跃度保持稳定", "交互事件量随活跃波动回落")),
        _m_row(cfg.core_action_label, f"{p_act_c} 次", f"{c_act_c} 次", p_act_c, c_act_c, f"{ev_stat(partial_day, ev_m['core_action'])} 次" if partial_day else "-",
               _trend(p_act_c, c_act_c, "核心功能完成频次显著爆发", "核心功能使用保持稳定", "核心功能触发频次环比回落")),
        _m_row("核心功能覆盖用户", f"{p_act_u} 人", f"{c_act_u} 人", p_act_u, c_act_u, f"{ev_stat(partial_day, ev_m['core_action'], 'users')} 人" if partial_day else "-",
               _trend(p_act_u, c_act_u, f"核心功能覆盖人数扩容（占 DAU {c_cov}%）", f"核心功能覆盖人数持平（占 DAU {c_cov}%）", f"核心功能覆盖人数回落（当前占 DAU {c_cov}%）")),
    ]

    funnel_days = daily_rows[-7:] if len(daily_rows) > 7 else daily_rows
    voided_by_date = voided_data.get("by_date") or {}
    total_purchases_window = sum(
        max(ev_stat(d, ev_m["purchase_success"], "count"), ev_stat(d, ev_m["sub_purchase_success"], "count"))
        for d in daily_rows
    )
    funnel_timeline = [
        {
            "date": d["date"], "label": f"{d['date'][5:]}（实时半天）" if d.get("is_partial") else d["date"][5:],
            "is_partial": d.get("is_partial", False), "paywall_users": ev_stat(d, ev_m["paywall_impression"], "users"),
            "paywall_count": ev_stat(d, ev_m["paywall_impression"], "count"), "purchase_start_users": ev_stat(d, ev_m["purchase_start"], "users"),
            "purchase_clicks": max(ev_stat(d, ev_m["purchase_cta"], "count"), ev_stat(d, ev_m["purchase_start"], "count")),
            "purchase_success": max(ev_stat(d, ev_m["purchase_success"], "count"), ev_stat(d, ev_m["sub_purchase_success"], "count")),
            "voided_count": int(voided_by_date.get(d["date"], 0)),
        }
        for d in funnel_days
    ]
    voided_total = int(voided_data.get("total_voided", 0))
    voided_window = int(voided_data["window_voided"]) if "window_voided" in voided_data else voided_total

    return {
        "prev_full_day": prev_d.get("date", "N/A"), "curr_full_day": curr_d.get("date", "N/A"),
        "partial_day": partial_day.get("date") if partial_day else None,
        "dau_prev": p_dau, "dau_curr": c_dau, "dau_dod_pct": _pct_change(p_dau, c_dau),
        "first_open_curr": c_fo, "core_action_prev_users": p_act_u, "core_action_curr_users": c_act_u, "core_action_coverage_pct": c_cov,
        "engagement_comparison": engagement_comparison, "funnel_timeline": funnel_timeline,
        "total_purchases_window": total_purchases_window, "paid_countries": ga4_data.get("paid_countries", []),
        "voided_window": voided_window, "voided_total": voided_total,
        "voided_status": voided_data.get("status", "unknown"),
    }


def build_optimization_recommendations(
    cfg: ProjectAnalyticsConfig,
    us_keywords: list[dict[str, Any]],
    global_serp: dict[str, Any],
    ga4_summary: dict[str, Any],
    hours_since_push: float | None,
    recent_push_file: str,
) -> dict[str, Any]:
    in_freeze = hours_since_push is not None and hours_since_push < 72.0
    rem_h = round(max(0.0, 72.0 - (hours_since_push or 0.0)), 1) if in_freeze else 0.0
    gate = {
        "in_freeze_window": in_freeze, "hours_since_push": hours_since_push,
        "freeze_remaining_hours": rem_h, "recent_record": recent_push_file,
        "status_label": (
            f"🔒 权重爬坡静默保护期（距 `{recent_push_file}` 约 {hours_since_push}h，剩余 ~{rem_h}h）"
            if in_freeze else "🟢 常规可迭代窗口（无 72h 内元数据提审锁定期）"
        ),
        "rule_summary": (
            "商店索引正处重算提权窗口，严禁修改已入榜 Top 10 语种标题与短描述；二/三梯队草案可先行准备，待满 72h 后独立提审。"
            if in_freeze else "Top 10 优势语种维持核心词根不动；可直接对 #11~#20 临界语种、未入榜市场或端内付费漏斗执行单点迭代。"
        ),
    }

    actions: list[dict[str, str]] = []
    def _add(prio: str, dim: str, ev: str, act: str) -> None:
        actions.append({"priority": prio, "dimension": dim, "evidence": ev, "action": act})

    serp_rows = global_serp.get("rows", [])
    t1_rows = [r for r in serp_rows if r.get("tier") == "top10"]
    t2_rows = [r for r in serp_rows if r.get("tier") == "top20"]
    t3_rows = [r for r in serp_rows if r.get("tier") == "weak"]
    ft = ga4_summary.get("funnel_timeline", [])
    win_pw = sum(x.get("paywall_users", 0) for x in ft)
    win_st = sum(x.get("purchase_start_users", 0) for x in ft)
    win_clicks = sum(x.get("purchase_clicks", 0) for x in ft)
    win_suc = int(ga4_summary.get("total_purchases_window", 0))
    v_win = int(ga4_summary.get("voided_window", ga4_summary.get("voided_total", 0)))

    if v_win > 0:
        _add("P0", "计费合规与退单止损", f"当期窗口检出 {v_win} 笔撤单/退款订单（voidedPurchases）",
             "立即核查引导页与升级页的价格、周期及无试用（No Trial）披露文案，消除与商店实际扣款条款的预期偏差。")
    if win_st > 0 and win_suc == 0:
        ctr = round(win_st * 100.0 / max(win_pw, 1), 1)
        suc_ev = cfg.event_mapping.get("purchase_success", "purchase_success")
        _add("P0", "变现漏斗止损（发起后无成功信号）", f"窗口内 {win_pw} 人曝光升级页、{win_st} 人发起购买（{win_clicks} 次点击，点击率 {ctr}%），但未观察到成功事件",
             f"优先排查购买闭环：① 核验 Play Billing 商品激活状态与 `{suc_ev}` 埋点回传；② 复核新兴市场 PPP 本地化定价门槛与默认选中档位。")
    if t1_rows:
        locs = ", ".join(f"{r['locale']}(#{r['best_rank']})" for r in t1_rows[:6]) + (" 等" if len(t1_rows) > 6 else "")
        _add("P0", "ASO Top 10 权重保护", f"{len(t1_rows)}/{len(serp_rows)} 个市场稳居 Top 10（{locs}）" + (f"，且距提审仅 {hours_since_push}h" if in_freeze else ""),
             "对全部 Top 10 优势语种执行标题核心词根 100% 冻结保护，严禁顺手微调高权重标题引发索引重算回撤。")

    noisy_t2 = [r for r in t2_rows if r.get("english_noise_pct", 0) >= 12.0]
    clean_t2 = [r for r in t2_rows if r.get("english_noise_pct", 0) < 12.0]
    if noisy_t2:
        ev_str = "、".join(f"{r['locale']}(#{r['best_rank']}, 杂音 {r['english_noise_pct']}%)" for r in noisy_t2)
        _add("P1", "ASO 临界冲榜（清理英文杂音）", f"#11~#20 临界市场存在高比例未翻译英文词：{ev_str}",
             "剔除长描述中生硬夹杂的英文填充词，全量替换为当地高频母语搜索词，保留必要术语并检查重复。")
    if clean_t2:
        ev_str = "、".join(f"{r['locale']}(#{r['best_rank']}, 竞品: {r['top1_competitor']})" for r in clean_t2[:4])
        _add("P1", "ASO 临界冲榜（短描述提权）", f"#11~#20 低杂音临界市场距前十仅差 1~5 位：{ev_str}",
             "保留当前已入榜标题主词根，参考当地 Top 1 竞品在短描述前 30 字符前置母语核心动作动词与副词根，拉升列表点击转化率。")
    if t3_rows:
        ev_str = "、".join(f"{r['locale']}(Top1: {r['top1_competitor']})" for r in t3_rows[:4])
        _add("P1", "ASO 未入榜市场本土重构", f"{len(t3_rows)} 个高潜语种未入前 30：{ev_str}",
             "对标当地 Top 1 标杆竞品重构纯母语“主词根 + 高频副词根”标题，清理跨语种杂音并在首屏 167 字符直击核心痛点。")
    if win_pw >= 15 and win_st == 0 and win_suc == 0:
        _add("P1", "付费墙首屏吸引力优化", f"窗口内 {win_pw} 人曝光升级页但 0 人点击发起购买",
             "强化升级页核心权益对比与具体收益锚点，并将触发时机后置至用户完成首次核心功能体验之后。")

    c_dau = int(ga4_summary.get("dau_curr", 0))
    p_act_u = int(ga4_summary.get("core_action_prev_users", 0))
    c_act_u = int(ga4_summary.get("core_action_curr_users", 0))
    c_cov = float(ga4_summary.get("core_action_coverage_pct", round(c_act_u * 100.0 / c_dau, 1) if c_dau > 0 else 0.0))
    if c_dau >= 15 and (c_act_u < p_act_u or c_cov < 20.0):
        _add("P1", "端内激活与核心功能引导", f"完整日核心功能覆盖 {c_act_u}/{c_dau} 人（覆盖率 {c_cov}%，前一日 {p_act_u} 人）",
             "复盘新用户首次启动（first_open）到完成首次核心动作之间的权限授权/连接引导链路，压缩首屏操作步数。")
    if win_suc > 0 and v_win == 0:
        _add("P2", "购买成功信号核对", f"窗口内升级页曝光 {win_pw} 人日，发起购买 {win_st} 人日，GA4 成功信号 {win_suc} 次",
             "先核对订单、退款和新老用户分布，再评估定价效果。")
    elif not actions:
        _add("P2", "常规自然量与转化观测", "当前各渠道指标运行平稳，无异常退单或杂音超标告警",
             "维持现有高权重元数据与真实 UI 截图规范，按周复盘核心词排位与付费墙转化漏斗。")

    target_l23 = [r["locale"] for r in (t2_rows + t3_rows)[:5]]
    l23_txt = "、".join(target_l23) if target_l23 else "非 Top 10 潜力语种"
    p1_focus = (
        f"锁定 {len(t1_rows)} 个 Top 10 市场静默满 72h（剩余 ~{rem_h}h），跟踪核心词排位与完整日 DAU 留存"
        if in_freeze else (
            "立即核查付费购买回调与 PPP 价格档位摩擦，同时锁定 Top 10 语种标题不动"
            if (win_st > 0 and win_suc == 0) else "保持 Top 10 优势语种标题核心词稳定，跟踪核心词冲刺前五与端内转化表现"
        )
    )
    roadmap = [
        {"phase": "阶段一（当前窗口 / Day 1~2）", "title": "高优止损与头部词盘保护", "detail": p1_focus + "。"},
        {"phase": "阶段二（草案准备 / Day 2~3）", "title": "定向打磨增量优化提案", "detail": f"针对 {l23_txt} 准备纯母语去杂音与短描述动词前置 diff 草案，经人工审阅确认。"},
        {"phase": "阶段三（分批验证 / Day 4+）", "title": "非头部语种独立提审与漏斗复盘", "detail": "避开 Top 10 语种分批提审增量市场，跟踪提审后 72h 搜索排位跃迁、核心功能覆盖率及付费成交率。"},
    ]
    return {"window_gate": gate, "prioritized_actions": actions, "roadmap": roadmap}


def build_attributions_and_aso_plan(
    cfg: ProjectAnalyticsConfig,
    us_keywords: list[dict[str, Any]],
    global_serp: dict[str, Any],
    ga4_summary: dict[str, Any],
    gcs_data: dict[str, Any],
    context: dict[str, Any],
    report_date: str,
) -> dict[str, Any]:
    attributions: list[dict[str, str]] = []
    records = context.get("recent_release_records", [])
    recent_meta_push = next((r for r in records if "upload-metadata" in r.get("action", "")), None)
    hours_since_push: float | None = None
    if recent_meta_push:
        try:
            push_dt = datetime.fromisoformat(recent_meta_push["timestamp"])
            hours_since_push = round(max(0.0, (datetime.now() - push_dt).total_seconds()) / 3600.0, 1)
        except Exception:
            hours_since_push = None

    top10_kws = [k for k in us_keywords if k.get("curr_rank") and k["curr_rank"] <= 10]
    lead_kw = sorted(top10_kws, key=lambda x: (-x["hot"], x["curr_rank"]))[0] if top10_kws else (us_keywords[0] if us_keywords else None)
    freeze_note = (
        f"（距最近元数据提审 `{recent_meta_push['file']}` 约 {hours_since_push}h，处于提审后观察期，须执行 48~72h 静默冻结保护）。"
        if recent_meta_push and hours_since_push is not None and hours_since_push <= 72
        else "。"
    )
    if lead_kw and lead_kw.get("curr_rank") and lead_kw["curr_rank"] <= 10:
        hot_note = f"（Hot {lead_kw['hot']}）" if lead_kw["hot"] > 0 else ""
        attributions.append({"tag": "搜索排名快照", "detail": f"{cfg.default_region} 核心大词 `{lead_kw['keyword']}`{hot_note}排位达 **#{lead_kw['curr_rank']}** 位于 Top 10{freeze_note}"})
    elif global_serp.get("top10_count", 0) > 0:
        attributions.append({"tag": "多语种最佳排名覆盖", "detail": f"实时 SERP 监测显示 **{global_serp['top10_count']}/{global_serp['total_locales']}** 个目标市场至少一个受测词进入前十{freeze_note}"})

    if ga4_summary["curr_full_day"] != "N/A" and ga4_summary["dau_curr"] > ga4_summary["dau_prev"]:
        attributions.append({"tag": "完整日活跃增长", "detail": f"完整日 DAU 从 {ga4_summary['dau_prev']} 人升至 **{ga4_summary['dau_curr']} 人（{ga4_summary['dau_dod_pct']}）**，需分渠道核对新增与核心行为，不能据此判断流量来源。"})

    ft = ga4_summary.get("funnel_timeline", [])
    win_pw, win_st, win_clicks = (sum(x.get(k, 0) for x in ft) for k in ("paywall_users", "purchase_start_users", "purchase_clicks"))
    v_win, v_tot = ga4_summary.get("voided_window", ga4_summary["voided_total"]), ga4_summary["voided_total"]

    if context.get("ppp_pricing_deployed") and ga4_summary["total_purchases_window"] > 0:
        paid_c = [c for c in ga4_summary.get("paid_countries", []) if c.get("country") and c["country"] != "(not set)"]
        paid_note = ("，事件分布：" + "、".join(f"{c['country']} {c['orders']}次" for c in paid_c[:5])) if paid_c else ""
        v_note = f"当期撤单 **{v_win} 笔**（历史累计 {v_tot} 笔）" if v_tot > v_win else f"撤单 **{v_win} 笔**"
        if ga4_summary.get("voided_status") != "ok":
            v_note = "撤单数据未核实"
        attributions.append({"tag": "本地定价效果待验证", "detail": f"窗口内 GA4 记录 **{ga4_summary['total_purchases_window']} 次购买成功信号**{paid_note}。{v_note}，须另核订单和退款。"})
    elif win_st > 0 and ga4_summary["total_purchases_window"] == 0:
        attributions.append({"tag": "购买结果待核查", "detail": f"窗口内累计 **{win_pw} 人日**触达升级页、**{win_st} 人日**发起购买（{win_clicks} 次点击），但未观察到成功事件，需重点排查支付成功事件回传、商品状态或地区 PPP 定价门槛摩擦。"})

    if ga4_summary["curr_full_day"] != "N/A" or gcs_data.get("status") == "ok":
        gcs_clause = (
            f"Play Console GCS 官方安装报表存在 3~4 天常规延迟（当前最新至 `{gcs_data.get('latest_date', 'N/A')}`，日装 {gcs_data.get('latest_installs', 0)} 台 / 活跃设备 {gcs_data.get('latest_active_devices', 0)} 台）。"
            if gcs_data.get("status") == "ok" else "当前未配置 GCS 下载报表桶，新增与活跃统一以 GA4 实时口径为准。"
        )
        attributions.append({"tag": "数据口径与时效校验", "detail": f"GA4 当日（{ga4_summary['partial_day'] or report_date}）为实时半天统计，环比严格采用最近两完整日（{ga4_summary['prev_full_day']} vs {ga4_summary['curr_full_day']}）；{gcs_clause}"})

    serp_rows = global_serp.get("rows", [])
    tier1 = [f"{r['flag']} {r['country_cn']} (#{r['best_rank']})" for r in serp_rows if r["tier"] == "top10"]
    tier2 = [f"{r['flag']} {r['country_cn']} (当前 #{r['best_rank']}，英文杂音率 {r['english_noise_pct']}%)" for r in serp_rows if r["tier"] == "top20"]
    tier3 = [f"{r['flag']} {r['country_cn']} ({r['shift_label']}，Top1 竞品：{r['top1_competitor']})" for r in serp_rows if r["tier"] == "weak"]
    hygiene_alerts = [
        f"`{r['locale']}` ({r['country_cn']}) 描述英文杂音占比达 {r['english_noise_pct']}%，建议二梯队本土化优化时清理未翻译英文填充词并检查核心词是否自然"
        for r in serp_rows if r["english_noise_pct"] >= 12.0 and r["tier"] != "top10"
    ]
    opt_recs = build_optimization_recommendations(cfg, us_keywords, global_serp, ga4_summary, hours_since_push, recent_meta_push["file"] if recent_meta_push else "")

    segments: list[str] = []
    if lead_kw and lead_kw.get("curr_rank"):
        segments.append(f"{cfg.default_region} 核心词 `{lead_kw['keyword']}` 排位 #{lead_kw['curr_rank']}")
    if ga4_summary["curr_full_day"] != "N/A":
        segments.append(f"完整日 DAU 达 {ga4_summary['dau_curr']} 人（{ga4_summary['dau_dod_pct']}）")
    if serp_rows:
        segments.append(f"{'全球' if len(serp_rows) >= 12 else f'已查 {len(serp_rows)} 语种中'} {global_serp['top10_count']} 个市场至少一个词进入 Top 10")
    if ga4_summary["curr_full_day"] != "N/A":
        segments.append(
            f"GA4 购买成功信号 {ga4_summary['total_purchases_window']} 次，净成交待核对。" if ga4_summary["total_purchases_window"] > 0
            else (f"窗口内发起购买 {win_st} 人日，结果待核对。" if win_st > 0 else "当前处于转化漏斗持续观测期。")
        )
    body = ("、".join(segments[:3]) + (f"，{segments[3]}" if len(segments) > 3 else "")) if segments else f"{cfg.project_name} 日常数据分析已完成。"
    executive_headline = body if body.endswith(("。", "！")) else f"{body}。"

    return {
        "executive_headline": executive_headline, "attributions": attributions, "optimization_recommendations": opt_recs,
        "aso_plan": {
            "tier1_freeze": tier1, "tier2_doorstep": tier2, "tier3_rebuild": tier3,
            "metadata_hygiene_alerts": hygiene_alerts, "creative_checklist": cfg.creative_guidelines, "cvr_monetization_actions": cfg.cvr_guidelines,
        },
    }

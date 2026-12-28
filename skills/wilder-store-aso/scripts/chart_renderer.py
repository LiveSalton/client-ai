#!/usr/bin/env python3
"""
Project-agnostic Visual Chart & Multi-Format Exporter for `wilder-store-aso` (Module 4).
Generates:
1. 4 Pure-Python High-DPI Vector SVG Charts (`charts/*.svg`)
2. Multi-sheet Reusable Excel Workbook (`analytics-data.xlsx`)
"""

from __future__ import annotations

import html
import sys
from pathlib import Path
from typing import Any

FONT_STACK = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'PingFang SC', 'Microsoft YaHei', sans-serif"


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""))


def render_us_keywords_svg(us_keywords: list[dict[str, Any]], region: str = "US") -> str:
    rows = us_keywords[:8]
    height = 96 + max(len(rows), 1) * 38
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 {height}" width="820" height="{height}" font-family="{FONT_STACK}">',
        f'<rect width="820" height="{height}" rx="14" fill="#FFFFFF" stroke="#E2E8F0" stroke-width="1.5"/>',
        f'<text x="28" y="36" font-size="16" font-weight="700" fill="#0F172A">{_esc(region)} Core Keywords — Live Rank &amp; ASO World Hotness</text>',
        '<text x="28" y="56" font-size="12" fill="#64748B">Lower rank # = stronger search position (Blue: Top 10 | Sky: Top 11-20 | Slate: #21+)</text>',
    ]
    if not rows:
        parts.append('<text x="28" y="95" font-size="13" fill="#94A3B8">No keyword data queried in this mode or unconfigured.</text>')
    for idx, r in enumerate(rows):
        y = 78 + idx * 38
        rank = r.get("curr_rank")
        prev = r.get("prev_rank")
        hot = r.get("hot", 0)
        hot_lbl = f"Hot {hot}" if hot and hot > 0 else "核心长尾"
        score_w = max(36, int((32 - min(rank or 30, 30)) / 31.0 * 340)) if rank else 24
        color = "#2563EB" if (rank and rank <= 10) else ("#0284C7" if (rank and rank <= 20) else "#64748B")
        bg_pill = "#EFF6FF" if (rank and rank <= 10) else ("#F0F9FF" if (rank and rank <= 20) else "#F1F5F9")
        delta = r.get("delta")
        d_txt = f"↑{delta}" if (delta and delta > 0) else (f"↓{abs(delta)}" if (delta and delta < 0) else "=")
        rank_lbl = f"#{rank}" if rank else "Unranked"
        prev_lbl = f"(Prev #{prev}, {d_txt})" if prev else ""

        parts.extend(
            [
                f'<text x="28" y="{y + 17}" font-size="13" font-weight="600" fill="#1E293B">{_esc(r["keyword"])}</text>',
                f'<rect x="195" y="{y + 3}" width="102" height="22" rx="6" fill="#F8FAFC" stroke="#E2E8F0"/>',
                f'<text x="246" y="{y + 18}" text-anchor="middle" font-size="11" font-weight="600" fill="#475569">{_esc(hot_lbl)}</text>',
                f'<rect x="312" y="{y + 4}" width="340" height="20" rx="6" fill="#F1F5F9"/>',
                f'<rect x="312" y="{y + 4}" width="{score_w}" height="20" rx="6" fill="{color}"/>',
                f'<rect x="666" y="{y + 2}" width="128" height="24" rx="12" fill="{bg_pill}"/>',
                f'<text x="730" y="{y + 18}" text-anchor="middle" font-size="12" font-weight="700" fill="{color}">{_esc(rank_lbl)} {_esc(prev_lbl)}</text>',
            ]
        )
    parts.append("</svg>")
    return "\n".join(parts)


def render_dau_engagement_svg(ga4_data: dict[str, Any], event_mapping: dict[str, str] | None = None) -> str:
    ev_m = event_mapping or {}
    open_ev = ev_m.get("app_open", "app_open")
    act_ev = ev_m.get("core_action", "core_action_completed")
    days = ga4_data.get("daily_rows", [])[-7:]
    w, h = 820, 310
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="{FONT_STACK}">',
        f'<rect width="{w}" height="{h}" rx="14" fill="#FFFFFF" stroke="#E2E8F0" stroke-width="1.5"/>',
        '<text x="28" y="36" font-size="16" font-weight="700" fill="#0F172A">GA4 Real-Time Active Users (DAU) &amp; Core Action Engagement</text>',
        f'<text x="28" y="56" font-size="12" fill="#64748B">Blue Bar: DAU | Emerald Bar: App Opens (`{_esc(open_ev)}`) | Amber Badge: Core Action (`{_esc(act_ev)}`)</text>',
        '<line x1="50" y1="245" x2="780" y2="245" stroke="#CBD5E1" stroke-width="1.2"/>',
    ]
    if not days:
        parts.append('<text x="28" y="150" font-size="13" fill="#94A3B8">No GA4 daily rows available.</text></svg>')
        return "\n".join(parts)

    max_val = max(
        [max(d.get("active_users", 0), d.get("events", {}).get(open_ev, {}).get("count", 0), 10) for d in days]
    )
    slot_w = 700 // max(len(days), 1)
    for i, d in enumerate(days):
        cx = 75 + i * slot_w + slot_w // 2
        dau = int(d.get("active_users", 0))
        opens = int(d.get("events", {}).get(open_ev, {}).get("count", 0))
        core_cnt = int(d.get("events", {}).get(act_ev, {}).get("count", 0))
        is_part = bool(d.get("is_partial"))

        h_dau = int(dau / max_val * 145)
        h_open = int(opens / max_val * 145)
        dash = ' stroke-dasharray="4,3" stroke="#1D4ED8" stroke-width="1.5" fill-opacity="0.55"' if is_part else ""
        dash2 = ' stroke-dasharray="4,3" stroke="#047857" stroke-width="1.5" fill-opacity="0.55"' if is_part else ""

        parts.extend(
            [
                f'<rect x="{cx - 30}" y="{245 - h_dau}" width="26" height="{max(h_dau, 3)}" rx="4" fill="#2563EB"{dash}/>',
                f'<text x="{cx - 17}" y="{239 - h_dau}" text-anchor="middle" font-size="11" font-weight="700" fill="#1E40AF">{dau}u</text>',
                f'<rect x="{cx + 4}" y="{245 - h_open}" width="26" height="{max(h_open, 3)}" rx="4" fill="#10B981"{dash2}/>',
                f'<text x="{cx + 17}" y="{239 - h_open}" text-anchor="middle" font-size="11" font-weight="700" fill="#065F46">{opens}</text>',
                f'<rect x="{cx - 44}" y="72" width="88" height="20" rx="10" fill="#FEF3C7"/>',
                f'<text x="{cx}" y="86" text-anchor="middle" font-size="10.5" font-weight="700" fill="#B45309">核心 {core_cnt} 次</text>',
                f'<text x="{cx}" y="266" text-anchor="middle" font-size="12" font-weight="600" fill="#334155">{_esc(d["date"][5:])}</text>',
            ]
        )
        if is_part:
            parts.append(f'<text x="{cx}" y="283" text-anchor="middle" font-size="10" fill="#D97706">(实时半天)</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def render_monetization_funnel_svg(ga4_summary: dict[str, Any], ga4_prop: str = "") -> str:
    tl = ga4_summary.get("funnel_timeline", [])
    pw_u = sum(x["paywall_users"] for x in tl)
    pw_c = sum(x["paywall_count"] for x in tl)
    st_u = sum(x["purchase_start_users"] for x in tl)
    st_c = sum(x["purchase_clicks"] for x in tl)
    suc = sum(x["purchase_success"] for x in tl)
    voided = ga4_summary.get("voided_window", ga4_summary.get("voided_total", 0))
    voided_hist = ga4_summary.get("voided_total", voided)
    voided_lbl = (
        f"0 笔当期撤单 (历史累计 {voided_hist} 笔)"
        if (voided == 0 and voided_hist > 0)
        else ("0 笔坏账 (健康)" if voided == 0 else f"{voided} 笔当期撤单")
    )

    stages = [
        ("1. 升级页曝光 (Paywall)", f"{pw_u} 人 / {pw_c} 次", 560, "#2563EB"),
        ("2. 发起购买点击 (Purchase Start)", f"{st_u} 人 / {st_c} 次点击", 380, "#0284C7"),
        ("3. 真实付费成交 (Purchase Success)", f"{suc} 笔成交" if suc > 0 else "0 笔成交", 250, "#10B981" if suc > 0 else "#64748B"),
        ("4. 撤单/退款核验 (Voided Orders)", voided_lbl, 210, "#0F766E"),
    ]
    sub_lbl = f"Cross-verified between GA4 ({ga4_prop or 'Real-time'}) & Google Play VoidedPurchases API"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 275" width="820" height="275" font-family="{FONT_STACK}">',
        '<rect width="820" height="275" rx="14" fill="#FFFFFF" stroke="#E2E8F0" stroke-width="1.5"/>',
        '<text x="28" y="36" font-size="16" font-weight="700" fill="#0F172A">In-App Monetization &amp; Store Billing Verification Funnel (Window Aggregate)</text>',
        f'<text x="28" y="56" font-size="12" fill="#64748B">{_esc(sub_lbl)}</text>',
    ]
    for i, (label, val_txt, bar_w, color) in enumerate(stages):
        y = 78 + i * 44
        x0 = 290
        parts.extend(
            [
                f'<text x="28" y="{y + 20}" font-size="13" font-weight="600" fill="#1E293B">{_esc(label)}</text>',
                f'<rect x="{x0}" y="{y + 3}" width="{bar_w}" height="26" rx="7" fill="{color}" fill-opacity="0.14" stroke="{color}" stroke-width="1.2"/>',
                f'<text x="{x0 + 14}" y="{y + 20}" font-size="12.5" font-weight="700" fill="{color}">{_esc(val_txt)}</text>',
            ]
        )
    parts.append("</svg>")
    return "\n".join(parts)


def render_global_locales_svg(global_serp: dict[str, Any]) -> str:
    rows = global_serp.get("rows", [])[:20]
    cols = 4
    n_rows = max((len(rows) + cols - 1) // cols, 1)
    h = 88 + n_rows * 68
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 {h}" width="820" height="{h}" font-family="{FONT_STACK}">',
        f'<rect width="820" height="{h}" rx="14" fill="#FFFFFF" stroke="#E2E8F0" stroke-width="1.5"/>',
        f'<text x="28" y="36" font-size="16" font-weight="700" fill="#0F172A">Global Multi-Locale Store Search Matrix (Top 10: {global_serp.get("top10_count", 0)} / {global_serp.get("total_locales", 0)} Markets)</text>',
        '<text x="28" y="56" font-size="12" fill="#64748B">Blue: Top 10 (Title Freeze) | Amber: #11-#20 (Doorstep Sprint) | Rose: &gt;#20 / Unranked (Native Rebuild)</text>',
    ]
    if not rows:
        parts.append('<text x="28" y="105" font-size="13" fill="#94A3B8">No locale SERP queries configured or requested.</text>')
    for idx, r in enumerate(rows):
        c_idx = idx % cols
        r_idx = idx // cols
        x = 24 + c_idx * 194
        y = 74 + r_idx * 68
        tier = r.get("tier")
        if tier == "top10":
            bg, bd, fg = "#EFF6FF", "#93C5FD", "#1D4ED8"
        elif tier == "top20":
            bg, bd, fg = "#FFFBEB", "#FCD34D", "#B45309"
        else:
            bg, bd, fg = "#FFF1F2", "#FDA4AF", "#BE123C"
        rk = f"#{r['best_rank']}" if r.get("best_rank") else "未入榜"
        parts.extend(
            [
                f'<rect x="{x}" y="{y}" width="182" height="56" rx="10" fill="{bg}" stroke="{bd}" stroke-width="1.2"/>',
                f'<text x="{x + 12}" y="{y + 22}" font-size="12.5" font-weight="700" fill="#0F172A">{_esc(r["country_cn"])}</text>',
                f'<text x="{x + 170}" y="{y + 22}" text-anchor="end" font-size="14" font-weight="800" fill="{fg}">{_esc(rk)}</text>',
                f'<text x="{x + 12}" y="{y + 42}" font-size="11" fill="#475569">{_esc(r["locale"])} · {_esc(r["shift_label"])}</text>',
            ]
        )
    parts.append("</svg>")
    return "\n".join(parts)



def export_excel_workbook(bundle: dict[str, Any], out_path: Path, event_mapping: dict[str, str] | None = None) -> bool:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
    except ImportError:
        print("[WARN] openpyxl not installed in active Python env; skipping .xlsx export.", file=sys.stderr)
        return False

    ev_m = event_mapping or {}
    open_ev = ev_m.get("app_open", "app_open")
    act_ev = ev_m.get("core_action", "core_action_completed")
    pw_ev = ev_m.get("paywall_impression", "paywall_impression")
    st_ev = ev_m.get("purchase_start", "purchase_start")
    suc_ev = ev_m.get("purchase_success", "purchase_success")
    sub_ev = ev_m.get("sub_purchase_success", "in_app_purchase")

    wb = Workbook()
    hdr_fill = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")
    hdr_font = Font(bold=True, color="1E3A8A")

    def style_header(ws: Any, headers: list[str]) -> None:
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = hdr_fill
            cell.font = hdr_font
            cell.alignment = Alignment(horizontal="left")

    ws1 = wb.active
    ws1.title = "Core_Keywords"
    style_header(ws1, ["Keyword", "Hotness", "Prev_Rank", "Curr_Rank", "Delta", "Badge", "Status"])
    for r in bundle.get("us_keywords", []):
        ws1.append([r["keyword"], r["hot"], r["prev_rank"], r["curr_rank"], r["delta"], r["badge"], r["status_text"]])

    ws2 = wb.create_sheet("Global_Locales")
    style_header(ws2, ["Locale", "Country", "Best_Rank", "Main_Query", "Main_Rank", "Alt_Query", "Alt_Rank", "Shift", "Top1_Competitor", "English_Noise_Pct"])
    for r in bundle.get("global_serp", {}).get("rows", []):
        ws2.append([r["locale"], r["country_cn"], r["best_rank"], r["main_query"], r["main_rank"], r["alt_query"], r["alt_rank"], r["shift_label"], r["top1_competitor"], r["english_noise_pct"]])

    ws3 = wb.create_sheet("GA4_Daily_Funnel")
    style_header(ws3, ["Date", "Is_Partial", "DAU", "Total_Events", "App_Opens", "Core_Action_Completed", "Paywall_Users", "Paywall_Count", "Purchase_Start_Users", "Purchase_Success"])
    for d in bundle.get("ga4", {}).get("daily_rows", []):
        ev = d.get("events", {})
        ws3.append([
            d["date"],
            d.get("is_partial", False),
            d.get("active_users", 0),
            d.get("event_count", 0),
            ev.get(open_ev, {}).get("count", 0),
            ev.get(act_ev, {}).get("count", 0),
            ev.get(pw_ev, {}).get("users", 0),
            ev.get(pw_ev, {}).get("count", 0),
            ev.get(st_ev, {}).get("users", 0),
            max(ev.get(suc_ev, {}).get("count", 0), ev.get(sub_ev, {}).get("count", 0)),
        ])

    ws4 = wb.create_sheet("GCS_Store_Installs")
    style_header(ws4, ["Date", "Daily_Device_Installs", "Daily_Device_Uninstalls", "Active_Device_Installs"])
    for row in bundle.get("gcs", {}).get("history_7d", []):
        ws4.append([row["date"], row["daily_device_installs"], row["daily_device_uninstalls"], row["active_device_installs"]])

    ws5 = wb.create_sheet("Attribution_ASO_Plan")
    style_header(ws5, ["Category", "Item"])
    for a in bundle.get("attributions", []):
        ws5.append([f"Attribution:{a['tag']}", a["detail"]])
    for k, items in bundle.get("aso_plan", {}).items():
        for item in items:
            ws5.append([f"ASO:{k}", item])
    opt = bundle.get("optimization_recommendations") or {}
    if opt.get("window_gate"):
        wg = opt["window_gate"]
        ws5.append(["Optimization:WindowGate", f"{wg.get('status_label', '')} — {wg.get('rule_summary', '')}"])
    for act in opt.get("prioritized_actions", []):
        ws5.append([f"Optimization:{act['priority']}:{act['dimension']}", f"[{act['evidence']}] -> {act['action']}"])
    for st in opt.get("roadmap", []):
        ws5.append([f"Roadmap:{st['phase']}", f"{st['title']}：{st['detail']}"])

    wb.save(str(out_path))
    return True

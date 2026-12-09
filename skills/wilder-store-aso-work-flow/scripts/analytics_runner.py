#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "google-analytics-data>=0.18.0",
#   "google-cloud-storage>=2.14.0",
#   "google-auth>=2.27.0",
#   "openpyxl>=3.1.2",
# ]
# ///
"""
Global Multi-Project Store Data Analytics CLI Runner (`wilder-store-aso-work-flow`).
Supports any Android / Flutter / iOS repository via `<project>/docs/aso/store-analytics.json`
or `--init-config` automatic discovery.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from attribution_and_aso import (
    analyze_ga4_and_funnel,
    analyze_global_serp,
    analyze_us_keywords,
    build_attributions_and_aso_plan,
)
from chart_renderer import (
    export_excel_workbook,
    render_dau_engagement_svg,
    render_global_locales_svg,
    render_html_dashboard,
    render_monetization_funnel_svg,
    render_us_keywords_svg,
)
from data_collectors import (
    collect_asoworld_keywords,
    collect_ga4_funnel,
    collect_gcs_installs,
    collect_serp_rankings,
    collect_voided_purchases,
    load_release_and_metadata_context,
)
from project_config import init_project_config, load_project_config, resolve_project_root


def _auto_select_baseline(snapshots_dir: Path, today_compact: str) -> Path | None:
    candidates = sorted(snapshots_dir.glob("serp_baseline_*.json"))
    prior = [p for p in candidates if today_compact not in p.name]
    return prior[-1] if prior else (candidates[-1] if candidates else None)


def _md_safe(text: str) -> str:
    return text.replace("$", r"\$")


def _load_json(path: Path | None) -> dict[str, Any]:
    if not path or not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def render_markdown_report(bundle: dict[str, Any], has_svg: bool = True) -> str:
    meta = bundle["meta"]
    us_kw = bundle.get("us_keywords", [])
    ga4_s = bundle["ga4_summary"]
    g_serp = bundle["global_serp"]
    gcs = bundle.get("gcs", {})
    aso = bundle["aso_plan"]
    attrs = bundle.get("attributions", [])
    opt_recs = bundle.get("optimization_recommendations") or {}
    ev_m = meta.get("event_mapping", {})
    proj_name = meta.get("project_name", meta["app_id"])
    ga4_prop = meta.get("ga4_property_id") or "未配置"
    gcs_hdr = f"最新至 {gcs.get('latest_date', 'N/A')}" if gcs.get("status") == "ok" else "未配置"

    lines = [
        f"# {proj_name} 应用商店日常数据分析报告（{meta['report_date']}）",
        "",
        f"> **核心总结**：**{bundle['executive_headline']}**",
        f"> - 项目/包名：`{proj_name}` / `{meta['app_id']}` (`{meta['target']}`) | 查询模式：`{meta['mode']}` | 生成时间：`{meta['generated_at']}`",
        f"> - 数据源：`ASO World OpenAPI` + `Google Play 实时 SERP` + `GA4 ({ga4_prop})` + `GCS 官方报表 ({gcs_hdr})` + `Play 撤单核验`",
        "",
        "---",
        "",
        f"## 一、 ASO 排名最新战报：核心大词热度与排位升降（{meta['region']}）",
        "",
    ]
    if has_svg:
        lines.extend(["![核心搜索词排位与热度图](charts/us_keywords_rank_hot.svg)", ""])

    if us_kw:
        lines.extend(
            [
                f"| 搜索词（{meta['region']}） | 搜索热度（Hot） | 基线排位 | **最新排位（实测）** | 状态与进展 |",
                "| :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for r in us_kw:
            prev_s = f"#{r['prev_rank']}" if r.get("prev_rank") else "-"
            curr_s = f"**#{r['curr_rank']}** ({r['badge']})" if r.get("curr_rank") else "未入榜"
            hot_s = f"**{r['hot']}**" if r.get("hot", 0) >= 5000 else (str(r["hot"]) if r.get("hot", 0) > 0 else "核心长尾")
            lines.append(f"| **`{r['keyword']}`** | {hot_s} | {prev_s} | {curr_s} | {r['status_text']} |")
    else:
        lines.append("*当前未配置核心词表或当前查询模式未请求 ASO World 模块。*")

    lines.extend(["", "---", "", "## 二、 GA4 端内活跃度与核心功能使用", ""])
    if has_svg:
        lines.extend(["![GA4 端内活跃度与核心功能趋势](charts/dau_engagement_trend.svg)", ""])

    d_rows = bundle.get("ga4", {}).get("daily_rows", [])
    if d_rows:
        x_labels = ", ".join(f'"{d["date"][5:]}"' for d in d_rows)
        dau_vals = ", ".join(str(d.get("active_users", 0)) for d in d_rows)
        y_max = max(int(max(d.get("active_users", 0) for d in d_rows) * 1.3), 20)
        lines.extend(
            [
                "```mermaid",
                "xychart-beta",
                '    title "GA4 Daily Active Users (DAU)"',
                f"    x-axis [{x_labels}]",
                f'    y-axis "Active Users" 0 --> {y_max}',
                f"    bar [{dau_vals}]",
                "```",
                "",
            ]
        )

    part_hdr = f"{ga4_s['partial_day'][5:]}（实时半天）" if ga4_s.get("partial_day") else "当日实时"
    lines.extend(
        [
            f"| 核心指标 | {ga4_s['prev_full_day']} | **{ga4_s['curr_full_day']}** | **完整日环比** | {part_hdr} | 业务解读 |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for row in ga4_s.get("engagement_comparison", []):
        lines.append(
            f"| **{row['metric']}** | {row['prev_val']} | **{row['curr_val']}** | **{row['dod_pct']}** | {row['partial_val']} | {row['insight']} |"
        )

    cohorts = bundle.get("ga4", {}).get("retention", {}).get("cohorts", [])
    if cohorts:
        lines.extend(["", "### 新增与 Cohort 留存（D0~D7）", "", "| 队列日期 | D0 新增 | D1 次日留存 | D2 | D3 | D7 |", "| :--- | ---: | ---: | ---: | ---: | ---: |"])
        for c in cohorts:
            def _cf(k: str, p: str) -> str:
                return f"{c[k]} ({c[p]}%)" if c.get(k) is not None else "-"
            d1_s = f"{_cf('d1', 'd1_pct')}{'*' if c.get('d1_partial') else ''}"
            lines.append(f"| {c['date']} | {c['d0']} | {d1_s} | {_cf('d2', 'd2_pct')} | {_cf('d3', 'd3_pct')} | {_cf('d7', 'd7_pct')} |")
        by_s = bundle.get("ga4", {}).get("retention", {}).get("by_stream", {})
        if len(by_s) > 1:
            parts = []
            for sname, srows in by_s.items():
                done = [r for r in srows if r.get("d1") is not None and not any(x["date"] == r["date"] and x.get("d1_partial") for x in cohorts)]
                d0_sum, d1_sum = sum(r["d0"] for r in done), sum(r["d1"] for r in done)
                if d0_sum > 0:
                    parts.append(f"{sname}: {d1_sum}/{d0_sum} (**{d1_sum * 100.0 / d0_sum:.1f}%**)")
            if parts:
                lines.extend(["", f"*分端完整 D1 留存均值：{' | '.join(parts)}（带 `*` 为今日未完结半天）。*"])

    gcs_note = (
        f"*注：Play Console GCS 官方下载报表存在 3~4 天延迟，当前最新可得日期为 `{gcs.get('latest_date', 'N/A')}`（当日新增安装 **{gcs.get('latest_installs', 0)} 台**，活跃设备 **{gcs.get('latest_active_devices', 0)} 台**）。*"
        if gcs.get("status") == "ok" else "*注：当前项目未配置 GCS 下载报表桶（或暂无同步数据），安装与活跃指标统一以 GA4 实时口径为准。*"
    )
    lines.extend(["", gcs_note, "", "---", "", "## 三、 商业化变现与付费漏斗：曝光、点击、成交与撤单核验", ""])
    if has_svg:
        lines.extend(["![商业化变现转化漏斗](charts/monetization_funnel.svg)", ""])

    ft = ga4_s.get("funnel_timeline", [])
    if ft:
        pw_ev = ev_m.get("paywall_impression", "paywall_impression")
        st_ev = ev_m.get("purchase_start", "purchase_start")
        sc_ev = ev_m.get("purchase_success", "purchase_success")
        sc_lbl = (
            f"{sc_ev} [{ev_m['purchase_success_dim']}={ev_m['purchase_success_val']}]"
            if ev_m.get("purchase_success_dim") and ev_m.get("purchase_success_val") else sc_ev
        )
        v_win, v_tot = ga4_s.get("voided_window", ga4_s["voided_total"]), ga4_s["voided_total"]
        col_hdrs = " | ".join(f"**{x['label']}**" if idx == len(ft) - 1 else x["label"] for idx, x in enumerate(ft))
        sep_cols = " | ".join(":---" for _ in ft)
        pw_vals = " | ".join(f"{x['paywall_users']}人 / {x['paywall_count']}次" for x in ft)
        st_vals = " | ".join(f"{x['purchase_start_users']}人（{x['purchase_clicks']}次点击）" for x in ft)
        sc_vals = " | ".join(f"**{x['purchase_success']} 笔 🎯**" if x["purchase_success"] > 0 else "0 笔" for x in ft)
        vd_vals = " | ".join(f"**{x.get('voided_count', 0)} 笔**" if x.get("voided_count", 0) > 0 else "0 笔" for x in ft)
        ft_full = [x for x in ft if not x.get("is_partial")]
        pw_prev, pw_curr = (ft_full[-2]["paywall_users"], ft_full[-1]["paywall_users"]) if len(ft_full) >= 2 else (ft[-1]["paywall_users"], ft[-1]["paywall_users"])
        pw_diag = "流量扩容推高付费墙触达人数" if pw_curr > pw_prev else ("付费墙日常触达规模保持稳定" if pw_curr == pw_prev else "付费墙触达人数随活跃基数小幅回落")
        tot_pw, tot_st = max(sum(x["paywall_users"] for x in ft), 1), sum(x["purchase_start_users"] for x in ft)
        st_diag = f"窗口内共 {tot_st} 人发起购买（触达转点击率 {tot_st * 100.0 / tot_pw:.1f}%）" if tot_st > 0 else "暂无用户点击发起购买，需强化首屏权益吸引力"
        vd_diag = (
            f"当期 0 退单（近30天历史累计 {v_tot} 笔）" if v_win == 0 and v_tot > 0
            else ("Play Developer API 核验无退订坏账" if v_win == 0 else f"当期检出 {v_win} 笔撤单，需排查计费预期")
        )
        lines.extend([
            f"| 漏斗阶段（GA4 / Play API） | {col_hdrs} | 变化趋势与诊断 |",
            f"| :--- | {sep_cols} | :--- |",
            f"| **升级页曝光 (`{pw_ev}`)** | {pw_vals} | {pw_diag} |",
            f"| **发起购买 (`{st_ev}`)** | {st_vals} | {st_diag} |",
            f"| **付费成功 (`{sc_lbl}`)** | {sc_vals} | {'本地化定价转化成功破冰！' if ga4_s['total_purchases_window'] > 0 else '持续追踪本地化支付转化'} |",
            f"| **撤回/退款订单 (`voidedPurchases`)** | {vd_vals} | {vd_diag} |",
        ])
        real_paid = [c for c in ga4_s.get("paid_countries", []) if c.get("country") and c["country"] != "(not set)"]
        if real_paid:
            paid_str = "、".join(f"{c['country']} ({c['orders']}笔)" for c in real_paid)
            lines.extend(["", f"*注：窗口内付费成交国家分布：{paid_str}。*"])

    lines.extend(["", "---", "", f"## 四、 全球多语种排位全景：{g_serp['top10_count']} / {g_serp['total_locales']} 国稳居 Top 10", ""])
    if has_svg:
        lines.extend(["![全球多语种排位矩阵](charts/global_16_locales.svg)", ""])

    lines.append("### 1. Top 10 优势阵营（执行标题核心词 100% 冻结保护）")
    for r in g_serp.get("rows", []):
        if r["tier"] == "top10":
            extra = f" / `{r['us_kw_note']}`" if r.get("us_kw_note") else ""
            mr = f"#{r['main_rank']} (`{r['main_query']}`)" if r.get("main_rank") else "-"
            ar = f"#{r['alt_rank']} (`{r['alt_query']}`)" if r.get("alt_rank") else "-"
            lines.append(f"- {r['flag']} **{r['country_cn']} (`{r['locale']}`)**: 最优 **#{r['best_rank']}** — 主词 {mr} / 副词 {ar}{extra}")

    lines.extend(["", "### 2. 临界冲榜阵营（#11~#20）与待重构高人口市场（含 Top 1 竞品参考）", "",
                  "| 国家/语种 | 最优排位 | 主词排位 | 副词排位 | 排位变动 | 当地 Top 1 标杆竞品 | 描述英文杂音率 |",
                  "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |"])
    for r in g_serp.get("rows", []):
        if r["tier"] != "top10":
            best_s = f"**#{r['best_rank']}**" if r.get("best_rank") else "未入前30"
            ms = f"#{r['main_rank']}" if r.get("main_rank") else "-"
            als = f"#{r['alt_rank']}" if r.get("alt_rank") else "-"
            lines.append(f"| {r['flag']} {r['country_cn']} (`{r['locale']}`) | {best_s} | {ms} (`{r['main_query']}`) | {als} (`{r['alt_query']}`) | {r['shift_label']} | {r['top1_competitor']} | {r['english_noise_pct']}% |")

    lines.extend(["", "---", "", "## 五、 波动自动归因与 ASO 分梯队策略", "", "### 1. 波动原因自动归因"])
    for a in attrs:
        lines.append(f"- **{a['tag']}**：{_md_safe(a['detail'])}")

    lines.extend([
        "", "### 2. ASO 全流程分梯队覆盖矩阵",
        f"- **第一梯队（Top 10 优势阵营 — 静默观察与标题冻结）**：覆盖 {', '.join(aso['tier1_freeze']) or '暂无'}。严禁频繁改动标题核心词，避免打断商店索引提权爬坡。",
        f"- **第二梯队（#11~#20 临界冲榜阵营 — 短描述动词前置 + 描述去英文杂音）**：覆盖 {', '.join(aso['tier2_doorstep']) or '暂无'}。",
        f"- **第三梯队（未入榜高人口市场 — 本土双词根重构）**：覆盖 {', '.join(aso['tier3_rebuild']) or '暂无'}。",
    ])
    for alert in aso.get("metadata_hygiene_alerts", []):
        lines.append(f"  - ⚠️ 元数据诊断：{alert}")
    for c_item in aso.get("creative_checklist", []):
        lines.append(f"- **视觉素材规范**：{c_item}")
    for m_item in aso.get("cvr_monetization_actions", []):
        lines.append(f"- **转化率与变现防线**：{_md_safe(m_item)}")

    if opt_recs:
        wg = opt_recs.get("window_gate", {})
        p_acts = opt_recs.get("prioritized_actions", [])
        rmap = opt_recs.get("roadmap", [])
        lines.extend([
            "", "---", "", "## 六、 可执行优化建议与分阶段路线图", "",
            f"> **窗口期与执行门禁**：**{wg.get('status_label', '')}** — {_md_safe(wg.get('rule_summary', ''))}",
            "", "### 1. 分优先级可执行优化动作（P0 / P1 / P2）", "",
            "| 优先级 | 优化维度 | 实证依据（当前数据表现） | 具体可执行动作 |",
            "| :--- | :--- | :--- | :--- |",
        ])
        for item in p_acts:
            lines.append(f"| **{item['priority']}** | **{item['dimension']}** | {_md_safe(item['evidence'])} | {_md_safe(item['action'])} |")
        if rmap:
            lines.extend(["", "### 2. 三阶段执行节奏（Roadmap）", "", "```mermaid", "flowchart LR"])
            for idx, st in enumerate(rmap, 1):
                lbl = f"{st['phase']}: {st['title']}".replace('"', "'")
                lines.append(f'    P{idx}["{lbl}"]')
            if len(rmap) >= 2:
                lines.append("    " + " --> ".join(f"P{i}" for i in range(1, len(rmap) + 1)))
            lines.extend(["```", ""])
            for st in rmap:
                lines.append(f"- **{st['phase']} · {st['title']}**：{_md_safe(st['detail'])}")

    return "\n".join(lines) + "\n"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Multi-Project Standardized Daily Store Data Analytics Runner")
    p.add_argument("--project-root", default="", help="Target app repository root (defaults to git root of CWD)")
    p.add_argument("--config", default="", help="Path to store-analytics.json")
    p.add_argument("--init-config", action="store_true", help="Auto-detect project defaults and generate docs/aso/store-analytics.json")
    p.add_argument("--mode", choices=["full", "rank", "funnel", "aso", "optimize", "report"], default="full")
    p.add_argument("--target", default="")
    p.add_argument("--app-id", default="")
    p.add_argument("--region", default="")
    p.add_argument("--words", default="")
    p.add_argument("--locales", default="all")
    p.add_argument("--days", type=int, default=3)
    p.add_argument("--start-date", default="")
    p.add_argument("--end-date", default="")
    p.add_argument("--baseline", default="")
    p.add_argument("--from-bundle", default="")
    p.add_argument("--export-formats", default="md,html,svg,json,xlsx")
    p.add_argument("--output-dir", default="")
    p.add_argument("--no-snapshot-update", action="store_true")
    p.add_argument("--json-stdout", action="store_true")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    project_root = resolve_project_root(args.project_root)

    if args.init_config:
        cfg_out = init_project_config(project_root, args.config)
        print(f"[OK] Project analytics config ready at: {cfg_out}")
        return

    cfg = load_project_config(project_root, args.config)
    now_local = datetime.now().astimezone()
    report_date = args.end_date or now_local.date().isoformat()
    today_compact = report_date.replace("-", "")
    target_name, app_id = cfg.resolve_app_id(args.target, args.app_id)
    region = args.region or cfg.default_region
    formats = {x.strip().lower() for x in args.export_formats.split(",") if x.strip()}
    out_dir = (
        (Path(args.output_dir).expanduser() if Path(args.output_dir).is_absolute() else project_root / args.output_dir)
        if args.output_dir
        else (project_root / "temp/aso/daily_reports" / report_date)
    )
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.from_bundle:
        bp = Path(args.from_bundle).expanduser()
        bundle_path = bp if bp.is_absolute() else (project_root / bp)
        if not bundle_path.is_file():
            raise SystemExit(f"[ERROR] Bundle file not found: {bundle_path}")
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
        bundle["meta"]["reloaded_from_bundle"] = str(bundle_path)
        if not bundle.get("optimization_recommendations") or args.mode == "optimize":
            if args.mode == "optimize":
                bundle["meta"]["query_mode"] = "optimize"
            context = load_release_and_metadata_context(cfg, target=bundle["meta"].get("target", target_name))
            ga4_s = analyze_ga4_and_funnel(cfg, bundle.get("ga4", {}), bundle.get("voided_purchases", {}))
            synth = build_attributions_and_aso_plan(
                cfg, bundle.get("us_keywords", []), bundle.get("global_serp", {}), ga4_s, bundle.get("gcs", {}), context, bundle["meta"].get("report_date", report_date)
            )
            bundle.update({"executive_headline": synth["executive_headline"], "ga4_summary": ga4_s, "attributions": synth["attributions"], "aso_plan": synth["aso_plan"], "optimization_recommendations": synth["optimization_recommendations"]})
    else:
        snapshots_dir = project_root / "temp/aso/snapshots"
        legacy_snapshots_dir = project_root / "docs/aso/snapshots"
        bp_arg = (Path(args.baseline).expanduser() if Path(args.baseline).is_absolute() else project_root / args.baseline) if args.baseline else None
        baseline_path = bp_arg or _auto_select_baseline(snapshots_dir, today_compact) or _auto_select_baseline(legacy_snapshots_dir, today_compact)
        baseline_snap = _load_json(baseline_path)
        baseline_serp = baseline_snap.get("serp_rankings", baseline_snap) if isinstance(baseline_snap, dict) else {}
        latest_snap_file = snapshots_dir / "latest_serp.json"
        if not latest_snap_file.is_file() and (legacy_snapshots_dir / "latest_serp.json").is_file():
            latest_snap_file = legacy_snapshots_dir / "latest_serp.json"
        latest_fallback = _load_json(latest_snap_file).get("serp_rankings", baseline_serp)

        words = [w.strip() for w in args.words.split(",") if w.strip()] if args.words else cfg.core_keywords
        loc_filter = None if args.locales == "all" else [x.strip() for x in args.locales.split(",") if x.strip()]

        need_rank = args.mode in ("full", "rank", "aso", "optimize")
        need_funnel = args.mode in ("full", "funnel", "optimize")

        asoworld_res = collect_asoworld_keywords(cfg, words=words, region=region, app_id=app_id) if need_rank else {"status": "skipped", "keywords": {}}
        serp_res = collect_serp_rankings(cfg, primary_pkg=app_id, locales_filter=loc_filter, fallback_serp=latest_fallback) if need_rank else {}
        gcs_res = collect_gcs_installs(cfg, app_id=app_id) if need_funnel else {"status": "skipped", "history_7d": []}
        ga4_res = collect_ga4_funnel(cfg, start_date=args.start_date, end_date=args.end_date, days=args.days) if need_funnel else {"status": "skipped", "daily_rows": []}
        voided_res = collect_voided_purchases(cfg, start_date=args.start_date, end_date=args.end_date, days=args.days) if need_funnel else {"status": "skipped", "window_voided": 0, "total_voided": 0, "by_date": {}, "by_package": {}}
        context = load_release_and_metadata_context(cfg, target=target_name)

        if need_rank and loc_filter is None and not args.no_snapshot_update and serp_res:
            snapshots_dir.mkdir(parents=True, exist_ok=True)
            now_utc = datetime.now(timezone.utc)
            snap_payload = {
                "timestamp": now_utc.isoformat(), "date": now_utc.strftime("%Y%m%d"),
                "project_name": cfg.project_name, "app_id": app_id,
                "asoworld_keywords": asoworld_res.get("keywords", {}), "serp_rankings": serp_res,
                "gcs_metrics": gcs_res, "ga4_metrics": ga4_res,
            }
            snap_txt = json.dumps(snap_payload, ensure_ascii=False, indent=2)
            (snapshots_dir / f"serp_snapshot_{now_utc.strftime('%Y%m%d_%H%M%S')}.json").write_text(snap_txt, encoding="utf-8")
            (snapshots_dir / "latest_serp.json").write_text(snap_txt, encoding="utf-8")

        us_kw_rows = analyze_us_keywords(cfg, asoworld_res, baseline_snap) if need_rank else []
        global_serp = analyze_global_serp(cfg, target_name, serp_res, baseline_serp, us_kw_rows, context.get("metadata_variants")) if need_rank else {"total_locales": 0, "top10_count": 0, "top11_20_count": 0, "weak_count": 0, "rows": []}
        ga4_summary = analyze_ga4_and_funnel(cfg, ga4_res, voided_res)
        synth = build_attributions_and_aso_plan(cfg, us_kw_rows, global_serp, ga4_summary, gcs_res, context, report_date)

        bundle = {
            "meta": {
                "generated_at": now_local.isoformat(timespec="seconds"), "report_date": report_date,
                "project_name": cfg.project_name, "project_root": str(project_root),
                "config_file": str(cfg.config_file) if cfg.config_file else "(auto-detected)",
                "mode": args.mode, "target": target_name, "app_id": app_id, "region": region,
                "ga4_property_id": cfg.ga4_property_id, "event_mapping": cfg.event_mapping,
                "baseline_file": str(baseline_path.relative_to(project_root)) if (baseline_path and baseline_path.is_file() and baseline_path.is_relative_to(project_root)) else str(baseline_path or ""),
            },
            "executive_headline": synth["executive_headline"],
            "us_keywords": us_kw_rows, "global_serp": global_serp,
            "ga4": ga4_res, "ga4_summary": ga4_summary, "gcs": gcs_res, "voided_purchases": voided_res,
            "attributions": synth["attributions"], "aso_plan": synth["aso_plan"],
            "optimization_recommendations": synth["optimization_recommendations"],
            "artifacts": {},
        }

    ev_map = bundle["meta"].get("event_mapping", cfg.event_mapping)
    svgs = {
        "us_keywords": render_us_keywords_svg(bundle.get("us_keywords", []), bundle["meta"]["region"]),
        "dau_trend": render_dau_engagement_svg(bundle.get("ga4", {}), ev_map),
        "funnel": render_monetization_funnel_svg(bundle["ga4_summary"], bundle["meta"].get("ga4_property_id", "")),
        "global_locales": render_global_locales_svg(bundle["global_serp"]),
    }

    if "svg" in formats or "md" in formats:
        charts_dir = out_dir / "charts"
        charts_dir.mkdir(parents=True, exist_ok=True)
        svg_files = {
            "us_keywords": charts_dir / "us_keywords_rank_hot.svg",
            "dau_trend": charts_dir / "dau_engagement_trend.svg",
            "funnel": charts_dir / "monetization_funnel.svg",
            "global_locales": charts_dir / "global_16_locales.svg",
        }
        for key, path in svg_files.items():
            path.write_text(svgs[key], encoding="utf-8")
        bundle["artifacts"]["svg_charts"] = {k: str(v) for k, v in svg_files.items()}

    if "md" in formats:
        md_path = out_dir / "daily-report.md"
        md_path.write_text(render_markdown_report(bundle, has_svg=True), encoding="utf-8")
        bundle["artifacts"]["markdown_report"] = str(md_path)

    if "html" in formats:
        html_path = out_dir / "daily-dashboard.html"
        html_path.write_text(render_html_dashboard(bundle, svgs), encoding="utf-8")
        bundle["artifacts"]["html_dashboard"] = str(html_path)

    if "xlsx" in formats:
        xlsx_path = out_dir / "analytics-data.xlsx"
        if export_excel_workbook(bundle, xlsx_path, ev_map):
            bundle["artifacts"]["excel_workbook"] = str(xlsx_path)

    if "json" in formats:
        json_path = out_dir / "analytics-bundle.json"
        json_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
        bundle["artifacts"]["json_bundle"] = str(json_path)

    latest_link = out_dir.parent / "latest"
    if out_dir.parent == latest_link.parent and out_dir.name != "latest":
        if latest_link.is_symlink() or latest_link.is_file():
            latest_link.unlink()
        elif latest_link.is_dir():
            shutil.rmtree(latest_link)
        os.symlink(out_dir.name, latest_link)

    opt_out = bundle.get("optimization_recommendations", {})
    if args.json_stdout:
        print(json.dumps({"project": bundle["meta"]["project_name"], "headline": bundle["executive_headline"], "optimization_recommendations": opt_out, "artifacts": bundle["artifacts"]}, ensure_ascii=False, indent=2))
    else:
        print(f"=== Store Data Analytics Complete [{bundle['meta']['project_name']}] ({bundle['meta']['report_date']}) ===")
        print(f"核心结论: {bundle['executive_headline']}")
        if opt_out.get("window_gate"):
            print(f"窗口门禁: {opt_out['window_gate'].get('status_label', '')} | 优化动作: {len(opt_out.get('prioritized_actions', []))} 项")
        print("生成产物:")
        for k, v in bundle["artifacts"].items():
            print(f"  - {k}: {v}")


if __name__ == "__main__":
    main()

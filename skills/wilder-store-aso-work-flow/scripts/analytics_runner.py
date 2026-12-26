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
import re
import shutil
import subprocess
import sys
import urllib.request
import webbrowser
from dataclasses import replace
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
from data_collectors import (
    collect_asoworld_keywords,
    collect_ga4_funnel,
    collect_gcs_installs,
    collect_serp_rankings,
    load_release_and_metadata_context,
)
from project_config import init_project_config, load_project_config, resolve_project_root
from report_details import collect_details
from report_standard import render_standard_report, render_html_report
from report_funnel import collect_trial_funnels
from report_orders import collect_play_sales
from report_exports import render_report_svg, render_daily_plot, render_payment_plot, export_report_excel
from report_voids import collect_scoped_voids
from report_apple import collect_apple_history

def _auto_select_baseline(snapshots_dir: Path, today_compact: str) -> Path | None:
    candidates = sorted(snapshots_dir.glob("serp_baseline_*.json"))
    prior = [p for p in candidates if today_compact not in p.name]
    return prior[-1] if prior else (candidates[-1] if candidates else None)

def _load_json(path: Path | None) -> dict[str, Any]:
    if not path or not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _is_local_http_ok(url: str) -> bool:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url, timeout=1.5) as resp:
            return getattr(resp, "status", 0) == 200
    except Exception:
        return False

def _launch_browser(target: str) -> None:
    if sys.platform == "darwin" and shutil.which("open"):
        subprocess.Popen(["open", target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        webbrowser.open(target)

def _resolve_store_hub(project_root: Path, cli_hub: str = "") -> Path | None:
    """Discover the shared multi-app Store Hub directory (CLI > env > sibling/global > project-local)."""
    candidates: list[Path] = []
    if cli_hub.strip():
        candidates.append(Path(cli_hub).expanduser())
    env_hub = os.environ.get("WILDER_STORE_HUB", "").strip()
    if env_hub:
        candidates.append(Path(env_hub).expanduser())
    candidates.extend([
        project_root.parent / "store-hub",
        Path.home() / "codeGit/store-hub",
        Path.home() / ".local/share/wilder-store-hub",
        project_root / "store",
        project_root / "docs/data/store",
    ])
    seen: set[Path] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if resolved in seen or not resolved.is_dir():
            continue
        seen.add(resolved)
        if any(
            (resolved / marker).exists()
            for marker in ("scripts/restart_server.sh", "projects.local.json", "site/index.html", "index.html")
        ):
            return resolved
    return None

def _resolve_hub_app(
    hub_root: Path,
    project_root: Path,
    app_id: str,
    stream_id: str,
    platform: str,
    fallback_name: str,
) -> tuple[str, str, bool]:
    """Match current run to a registered Store Hub app ID and platform."""
    cfg = _load_json(hub_root / "projects.local.json")
    apps = cfg.get("apps") if isinstance(cfg.get("apps"), list) else []
    proj_real = project_root.resolve()
    matched: dict[str, Any] | None = None
    for app in apps:
        if not isinstance(app, dict):
            continue
        if app_id and app_id in (app.get("package"), app.get("report_ios_app_id")):
            matched = app
            break
    if matched is None and stream_id:
        for app in apps:
            if not isinstance(app, dict):
                continue
            if str(stream_id) in (str(app.get("ga4_stream_id", "")), str(app.get("ga4_detail_stream_id", ""))):
                matched = app
                break
    if matched is None:
        for app in apps:
            if not isinstance(app, dict) or not app.get("repo_path"):
                continue
            try:
                if Path(app["repo_path"]).expanduser().resolve() == proj_real:
                    matched = app
                    break
            except OSError:
                continue
    inferred_platform = platform
    if not inferred_platform:
        if matched and (
            (app_id and app_id == matched.get("report_ios_app_id"))
            or (stream_id and str(stream_id) == str(matched.get("ga4_detail_stream_id", "")))
        ):
            inferred_platform = "ios"
        else:
            inferred_platform = "android"
    if matched and isinstance(matched.get("id"), str) and matched["id"].strip():
        return matched["id"].strip(), inferred_platform, True
    slug = re.sub(r"[^a-z0-9-]+", "-", fallback_name.lower()).strip("-") or "app"
    return slug, inferred_platform, False

def _atomic_dir_symlink(link: Path, target: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    tmp = link.with_name(f".{link.name}.{os.getpid()}.tmp")
    if tmp.is_symlink() or tmp.exists():
        tmp.unlink()
    tmp.symlink_to(target.resolve(), target_is_directory=True)
    tmp.replace(link)

def _sync_store_hub_index(store_hub: Path) -> None:
    sync_py = store_hub / "scripts/sync_and_build.py"
    if not sync_py.is_file():
        return
    try:
        subprocess.run(
            [sys.executable, "-B", str(sync_py), "--skip-fetch"],
            cwd=str(store_hub),
            capture_output=True,
            text=True,
            timeout=20,
        )
    except Exception:
        pass

def _open_store_hub_site(
    store_hub: Path | None,
    out_dir: Path,
    *,
    hub_app_id: str = "",
    report_date: str = "",
    hub_platform: str = "android",
    registered: bool = False,
    internal_hub_call: bool = False,
) -> str | None:
    if internal_hub_call or store_hub is None:
        return None
    if os.environ.get("NO_OPEN_STORE", "").strip().lower() in ("1", "true", "yes"):
        return None
    restart_sh = store_hub / "scripts/restart_server.sh"
    if restart_sh.is_file():
        info = _load_json(store_hub / ".runtime/server.json")
        port = info.get("port") if isinstance(info.get("port"), int) and 1 <= info.get("port") <= 65535 else 8787
        base_url = f"http://127.0.0.1:{port}/"
        if not _is_local_http_ok(base_url):
            res = subprocess.run(["bash", str(restart_sh)], cwd=str(store_hub), capture_output=True, text=True, timeout=30)
            if res.returncode != 0:
                err = (res.stderr or res.stdout or "").strip().splitlines()
                raise RuntimeError(err[-1] if err else f"restart_server.sh exited {res.returncode}")
            m = re.search(r"http://127\.0\.0\.1:\d+/", res.stdout or "")
            if m:
                base_url = m.group(0)
        if registered and hub_app_id and report_date:
            url = f"{base_url}app.html?id={hub_app_id}&date={report_date}&platform={hub_platform}"
        else:
            url = base_url
        _launch_browser(url)
        return url
    for html_rel in ("site/index.html", "index.html"):
        html_file = store_hub / html_rel
        if html_file.is_file():
            _launch_browser(str(html_file))
            return str(html_file)
    return None

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Multi-Project Standardized Daily Store Data Analytics Runner")
    p.add_argument("--project-root", default="", help="Target app repository root (defaults to git root of CWD)")
    p.add_argument("--config", default="", help="Path to store-analytics.json")
    p.add_argument("--init-config", action="store_true", help="Auto-detect project defaults and generate docs/aso/store-analytics.json")
    p.add_argument("--mode", choices=["full", "rank", "funnel", "aso", "optimize", "report"], default="full")
    p.add_argument("--target", default="")
    p.add_argument("--stream-id", default="", help="Override GA4 stream for this run")
    p.add_argument("--platform", choices=["android", "ios"], default="", help="Platform of the selected GA4 stream")
    p.add_argument("--purchase-error-dim", default="", help="Existing GA4 custom dimension for purchase errors")
    p.add_argument("--trial-view-event", default="", help="GA4 trial prompt exposure event")
    p.add_argument("--trial-claim-event", default="", help="GA4 trial claim event")
    p.add_argument("--apple-api-config", default="", help="Local App Store server API key config")
    p.add_argument("--apple-transaction-ids-file", default="", help="Private JSON list of known transaction identifiers")
    p.add_argument("--app-id", default="")
    p.add_argument("--region", default="")
    p.add_argument("--words", default="")
    p.add_argument("--locales", default="all")
    p.add_argument("--days", type=int, default=3)
    p.add_argument("--start-date", default="")
    p.add_argument("--end-date", default="")
    p.add_argument("--baseline", default="")
    p.add_argument("--from-bundle", default="")
    p.add_argument("--export-formats", default="html,svg,json,xlsx")
    p.add_argument("--output-dir", default="")
    p.add_argument("--store-hub", default="", help="Shared multi-app Store Hub directory (defaults to WILDER_STORE_HUB or ~/codeGit/store-hub)")
    p.add_argument("--no-snapshot-update", action="store_true")
    p.add_argument("--no-open", action="store_true", help="Do not auto-open shared Store Hub website")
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
    if args.stream_id:
        cfg = replace(cfg, ga4_stream_id=args.stream_id)
    if args.purchase_error_dim:
        cfg = replace(cfg, event_mapping={**cfg.event_mapping, "purchase_error_dim": args.purchase_error_dim})
    now_local = datetime.now().astimezone()
    report_date = args.end_date or now_local.date().isoformat()
    today_compact = report_date.replace("-", "")
    target_name, app_id = cfg.resolve_app_id(args.target, args.app_id)
    region = args.region or cfg.default_region
    formats = {x.strip().lower() for x in args.export_formats.split(",") if x.strip()}
    store_hub = _resolve_store_hub(project_root, args.store_hub)
    hub_app_id, hub_platform, hub_registered = (
        _resolve_hub_app(store_hub, project_root, app_id, cfg.ga4_stream_id, args.platform, cfg.project_name)
        if store_hub is not None
        else ("", args.platform or "android", False)
    )
    explicit_out_dir = bool(args.output_dir)
    hub_report_parent: Path | None = None
    if explicit_out_dir:
        out_dir = Path(args.output_dir).expanduser() if Path(args.output_dir).is_absolute() else project_root / args.output_dir
    elif store_hub is not None:
        hub_report_parent = store_hub / "temp" / hub_app_id / report_date / "reports" / hub_platform
        versions_dir = hub_report_parent / "versions"
        versions_dir.mkdir(parents=True, exist_ok=True)
        stamp = now_local.strftime("%H%M%S")
        out_dir = versions_dir / stamp
        if out_dir.exists():
            out_dir = versions_dir / f"{stamp}-{os.getpid()}"
    else:
        out_dir = project_root / "temp/aso/daily_reports" / report_date
    out_dir.mkdir(parents=True, exist_ok=True)
    # Internal calls from store-hub/scripts/sync_and_build.py pass --output-dir inside store_hub.
    internal_hub_call = bool(
        explicit_out_dir and store_hub is not None and out_dir.resolve().is_relative_to(store_hub.resolve())
    )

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
        snapshots_dir = (
            store_hub / "temp" / hub_app_id / "snapshots"
            if (store_hub is not None and not explicit_out_dir)
            else project_root / "temp/aso/snapshots"
        )
        legacy_proj_snapshots = project_root / "temp/aso/snapshots"
        legacy_snapshots_dir = project_root / "docs/aso/snapshots"
        bp_arg = (Path(args.baseline).expanduser() if Path(args.baseline).is_absolute() else project_root / args.baseline) if args.baseline else None
        baseline_path = (
            bp_arg
            or _auto_select_baseline(snapshots_dir, today_compact)
            or _auto_select_baseline(legacy_proj_snapshots, today_compact)
            or _auto_select_baseline(legacy_snapshots_dir, today_compact)
        )
        baseline_snap = _load_json(baseline_path)
        baseline_serp = baseline_snap.get("serp_rankings", baseline_snap) if isinstance(baseline_snap, dict) else {}
        latest_snap_file = snapshots_dir / "latest_serp.json"
        if not latest_snap_file.is_file() and (legacy_proj_snapshots / "latest_serp.json").is_file():
            latest_snap_file = legacy_proj_snapshots / "latest_serp.json"
        if not latest_snap_file.is_file() and (legacy_snapshots_dir / "latest_serp.json").is_file():
            latest_snap_file = legacy_snapshots_dir / "latest_serp.json"
        latest_fallback = _load_json(latest_snap_file).get("serp_rankings", baseline_serp)

        words = [w.strip() for w in args.words.split(",") if w.strip()] if args.words else cfg.core_keywords
        loc_filter = None if args.locales == "all" else [x.strip() for x in args.locales.split(",") if x.strip()]

        need_rank = args.mode in ("full", "rank", "aso", "optimize")
        need_funnel = args.mode in ("full", "funnel", "optimize")

        asoworld_res = collect_asoworld_keywords(cfg, words=words, region=region, app_id=app_id) if need_rank else {"status": "skipped", "keywords": {}}
        serp_res = collect_serp_rankings(cfg, primary_pkg=app_id, locales_filter=loc_filter, fallback_serp=latest_fallback) if need_rank else {}
        gcs_res = collect_gcs_installs(cfg, app_id=app_id) if need_funnel and args.platform != "ios" else {"status": "skipped", "history_7d": []}
        ga4_res = collect_ga4_funnel(cfg, start_date=args.start_date, end_date=args.end_date, days=args.days) if need_funnel else {"status": "skipped", "daily_rows": []}
        try:
            report_details = collect_details(cfg, ga4_res) if need_funnel else {"status": "skipped", "queries": {}}
        except Exception as exc:
            report_details = {"status": "error", "message": str(exc)[:300], "queries": {}}
        try:
            trial = collect_trial_funnels(cfg, ga4_res, args.trial_view_event, args.trial_claim_event) if need_funnel else {"status": "skipped"}
        except Exception as exc:
            trial = {"status": "error", "message": type(exc).__name__}
        voided_res = collect_scoped_voids(cfg, app_id, ga4_res["start_date"], ga4_res["end_date"]) if need_funnel and args.platform != "ios" and ga4_res.get("status") == "ok" else {"status": "skipped", "window_voided": 0, "total_voided": 0, "by_date": {}, "by_package": {}}
        play_sales = collect_play_sales(cfg, app_id, ga4_res["start_date"], ga4_res["end_date"]) if need_funnel and args.platform != "ios" and ga4_res.get("status") == "ok" else {"status": "skipped"}
        apple_history = collect_apple_history(project_root, app_id, args.apple_api_config, args.apple_transaction_ids_file) if need_funnel and args.platform == "ios" else {"status": "skipped"}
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
                "platform": args.platform,
                "asoworld_status": asoworld_res.get("status", "unknown"),
                "ga4_property_id": cfg.ga4_property_id, "event_mapping": cfg.event_mapping,
                "baseline_file": str(baseline_path.relative_to(project_root)) if (baseline_path and baseline_path.is_file() and baseline_path.is_relative_to(project_root)) else str(baseline_path or ""),
            },
            "executive_headline": synth["executive_headline"],
            "us_keywords": us_kw_rows, "global_serp": global_serp,
            "ga4": ga4_res, "ga4_summary": ga4_summary, "gcs": gcs_res, "voided_purchases": voided_res,
            "report_details": report_details,
            "trial_funnels": trial,
            "play_sales": play_sales,
            "apple_history": apple_history,
            "attributions": synth["attributions"], "aso_plan": synth["aso_plan"],
            "optimization_recommendations": synth["optimization_recommendations"],
            "artifacts": {},
        }

    bundle["artifacts"] = {}
    verified_report = render_standard_report(bundle)
    svgs = {
        "us_keywords": render_report_svg(verified_report, "搜索排名"),
        "dau_trend": render_daily_plot(bundle),
        "funnel": render_payment_plot(bundle),
        "global_locales": render_report_svg(verified_report, "搜索排名", "各语种排名"),
    }

    if "svg" in formats:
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

    if "html" in formats:
        html_path = out_dir / "daily-dashboard.html"
        html_path.write_text(render_html_report(verified_report), encoding="utf-8")
        bundle["artifacts"]["html_dashboard"] = str(html_path)

    if "xlsx" in formats:
        xlsx_path = out_dir / "analytics-data.xlsx"
        if export_report_excel(verified_report, xlsx_path):
            bundle["artifacts"]["excel_workbook"] = str(xlsx_path)

    if "json" in formats:
        json_path = out_dir / "analytics-bundle.json"
        json_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
        bundle["artifacts"]["json_bundle"] = str(json_path)

    if hub_report_parent is not None and store_hub is not None:
        _atomic_dir_symlink(hub_report_parent / "current", out_dir)
        _atomic_dir_symlink(store_hub / "temp" / hub_app_id / "latest", out_dir)
        _sync_store_hub_index(store_hub)
    else:
        latest_link = out_dir.parent / "latest"
        if out_dir.parent == latest_link.parent and out_dir.name != "latest":
            if latest_link.is_symlink() or latest_link.is_file():
                latest_link.unlink()
            elif latest_link.is_dir():
                shutil.rmtree(latest_link)
            os.symlink(out_dir.name, latest_link)

    store_opened: str | None = None
    if not args.no_open and not args.json_stdout:
        try:
            store_opened = _open_store_hub_site(
                store_hub,
                out_dir,
                hub_app_id=hub_app_id,
                report_date=report_date,
                hub_platform=hub_platform,
                registered=hub_registered,
                internal_hub_call=internal_hub_call,
            )
        except Exception as exc:
            print(f"[WARN] Store 网站自动打开已跳过: {exc}", file=sys.stderr)

    opt_out = bundle.get("optimization_recommendations", {})
    if args.json_stdout:
        print(json.dumps({"project": bundle["meta"]["project_name"], "headline": bundle["executive_headline"], "optimization_recommendations": opt_out, "artifacts": bundle["artifacts"]}, ensure_ascii=False, indent=2))
    else:
        print(f"=== Store Data Analytics Complete [{bundle['meta']['project_name']}] ({bundle['meta']['report_date']}) ===")
        print("数据及来源状态请查阅生成的日报。")
        if opt_out.get("window_gate"):
            print(f"窗口门禁: {opt_out['window_gate'].get('status_label', '')} | 优化动作: {len(opt_out.get('prioritized_actions', []))} 项")
        print("生成产物:")
        for k, v in bundle["artifacts"].items():
            print(f"  - {k}: {v}")
        if store_opened:
            print(f"  - store_site: {store_opened}")


if __name__ == "__main__":
    main()

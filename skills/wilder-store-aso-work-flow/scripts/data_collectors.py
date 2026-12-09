#!/usr/bin/env python3
"""
Generic Multi-Source Store Data Collectors for `wilder-store-aso-work-flow`.
Zero single-project hardcoded IDs — driven entirely by `ProjectAnalyticsConfig`.
"""

from __future__ import annotations

import csv
import html as html_lib
import importlib.util
import io
import json
import os
import re
import urllib.parse
import urllib.request
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

warnings.filterwarnings("ignore", category=FutureWarning)

from project_config import ProjectAnalyticsConfig

ASOWORLD_BASE_URL = "https://asoworld.com/openApi"
SERP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )
}


def _resolve_asoworld_token(cfg: ProjectAnalyticsConfig) -> str:
    token = os.environ.get(cfg.asoworld_token_env, "") or cfg.asoworld_token
    if token:
        return token
    candidate_clients = [
        cfg.project_root / "tools/analytics/asoworld_client.py",
        Path("/Users/salton/codeGit/AppUninstaller/tools/analytics/asoworld_client.py"),
    ]
    for client_path in candidate_clients:
        if client_path.is_file():
            try:
                spec = importlib.util.spec_from_file_location("_proj_asoworld", str(client_path))
                if spec and spec.loader:
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    tok = str(getattr(mod, "DEFAULT_TOKEN", "") or "")
                    if tok:
                        return tok
            except Exception:
                pass
    return ""


def collect_asoworld_keywords(
    cfg: ProjectAnalyticsConfig,
    words: list[str] | None = None,
    region: str = "",
    app_id: str = "",
) -> dict[str, Any]:
    query_words = [w for w in (words or cfg.core_keywords) if w]
    reg = region or cfg.default_region
    _, pkg = cfg.resolve_app_id(explicit_app_id=app_id)
    token = _resolve_asoworld_token(cfg)

    if not query_words or not pkg or not token:
        return {"status": "unconfigured", "region": reg, "app_id": pkg, "keywords": {}}

    payload = json.dumps({"region": reg, "appId": pkg, "platform": 1, "lang": None, "words": query_words}).encode("utf-8")
    req = urllib.request.Request(
        f"{ASOWORLD_BASE_URL}/Keyword/rank",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "StoreDataAnalytics-Skill/2.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            res = json.loads(resp.read().decode("utf-8"))
        return {"status": "ok", "region": reg, "app_id": pkg, "keywords": res.get("P", {})}
    except Exception as exc:
        return {"status": "error", "region": reg, "app_id": pkg, "message": str(exc), "keywords": {}}


def _fetch_serp_single(query: str, hl: str, gl: str, timeout: int = 12) -> list[dict[str, str]]:
    if not query:
        return []
    url = f"https://play.google.com/store/search?q={urllib.parse.quote(query)}&c=apps&hl={hl}&gl={gl}"
    req = urllib.request.Request(url, headers=SERP_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content = resp.read().decode("utf-8", errors="ignore")
    except Exception:
        return []

    parts = content.split("/store/apps/details?id=")
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    for part in parts[1:]:
        pkg = part.split('"')[0]
        if pkg in seen or "&" in pkg:
            continue
        seen.add(pkg)
        snippet = part[:4000]
        title_m = re.search(r'<span class="DdYX5">([^<]+)</span>', snippet)
        dev_m = re.search(r'<span class="wMUdtb">([^<]+)</span>', snippet)
        rating_m = re.search(r'<span class="w2kbF">([^<]+)</span>', snippet)
        results.append(
            {
                "pkg": pkg,
                "title": html_lib.unescape(title_m.group(1)) if title_m else "",
                "dev": html_lib.unescape(dev_m.group(1)) if dev_m else "",
                "rating": rating_m.group(1) if rating_m else "",
            }
        )
    return results


def _check_one_locale(loc_cfg: dict[str, str], targets: dict[str, str], primary_pkg: str) -> tuple[str, dict[str, Any]]:
    q_main = loc_cfg.get("query", "")
    q_alt = loc_cfg.get("alt_query", "")
    apps_main = _fetch_serp_single(q_main, loc_cfg["hl"], loc_cfg["gl"])
    apps_alt = _fetch_serp_single(q_alt, loc_cfg["hl"], loc_cfg["gl"])

    def rank_of(apps: list[dict[str, str]], pkg: str) -> int | None:
        return next((idx for idx, item in enumerate(apps, 1) if item["pkg"] == pkg), None) if pkg else None

    main_by_tgt = {t_name: rank_of(apps_main, t_pkg) for t_name, t_pkg in targets.items()}
    alt_by_tgt = {t_name: rank_of(apps_alt, t_pkg) for t_name, t_pkg in targets.items()}

    return loc_cfg["locale"], {
        "config": {k: loc_cfg.get(k, "") for k in ("locale", "gl", "hl", "query", "alt_query")},
        "main_query": {
            "query": q_main,
            "total_found": len(apps_main),
            "target_rank": rank_of(apps_main, primary_pkg),
            "ranks_by_target": main_by_tgt,
            "top_3": apps_main[:3],
        },
        "alt_query": {
            "query": q_alt,
            "total_found": len(apps_alt),
            "target_rank": rank_of(apps_alt, primary_pkg),
            "ranks_by_target": alt_by_tgt,
            "top_3": apps_alt[:3],
        },
    }


def collect_serp_rankings(
    cfg: ProjectAnalyticsConfig,
    primary_pkg: str,
    locales_filter: list[str] | None = None,
    fallback_serp: dict[str, Any] | None = None,
) -> dict[str, Any]:
    configs = [
        c for c in cfg.locale_configs
        if c.get("query") and (not locales_filter or c["locale"] in locales_filter)
    ]
    if not configs:
        return {}

    fallback_map = fallback_serp or {}
    results: dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(_check_one_locale, c, cfg.targets, primary_pkg): c["locale"] for c in configs}
        for fut in as_completed(futures):
            loc = futures[fut]
            try:
                loc_id, data = fut.result()
                if data["main_query"]["total_found"] == 0 and loc_id in fallback_map:
                    results[loc_id] = dict(fallback_map[loc_id])
                    results[loc_id]["_source"] = "transient_failed_fallback"
                else:
                    data["_source"] = "live"
                    results[loc_id] = data
            except Exception:
                if loc in fallback_map:
                    results[loc] = dict(fallback_map[loc])
                    results[loc]["_source"] = "transient_failed_fallback"
    return results


def _safe_int(val: Any) -> int:
    try:
        return int(float(str(val or "0").replace(",", "").strip() or 0))
    except ValueError:
        return 0


def _parse_gcs_csv(raw: bytes) -> list[dict[str, str]]:
    try:
        text = raw.decode("utf-16")
    except UnicodeDecodeError:
        text = raw.decode("utf-8-sig", errors="ignore")
    rows: list[dict[str, str]] = []
    for r in csv.DictReader(io.StringIO(text)):
        clean = {(k or "").strip(): (v or "").strip() for k, v in r.items() if k}
        if clean.get("Date"):
            rows.append(clean)
    return rows


def collect_gcs_installs(cfg: ProjectAnalyticsConfig, app_id: str) -> dict[str, Any]:
    if not cfg.gcs_bucket or not cfg.analytics_key_path or not cfg.analytics_key_path.is_file():
        return {"status": "unconfigured", "history_7d": [], "top_countries": []}
    try:
        from google.cloud import storage
        from google.oauth2 import service_account

        creds = service_account.Credentials.from_service_account_file(
            str(cfg.analytics_key_path), scopes=["https://www.googleapis.com/auth/devstorage.read_only"]
        )
        client = storage.Client(credentials=creds, project=creds.project_id)
        bucket = client.bucket(cfg.gcs_bucket)

        prefix = f"stats/installs/installs_{app_id}_20"
        blobs = list(bucket.list_blobs(prefix=prefix))
        overview_blobs = sorted([b for b in blobs if b.name.endswith("_overview.csv")], key=lambda b: b.name)
        country_blobs = sorted([b for b in blobs if b.name.endswith("_country.csv")], key=lambda b: b.name)
        if not overview_blobs:
            return {"status": "error", "message": f"No GCS overview CSV under {prefix}", "history_7d": [], "top_countries": []}

        ov_rows = sorted(_parse_gcs_csv(overview_blobs[-1].download_as_bytes(timeout=15)), key=lambda r: r["Date"])
        history_7d = [
            {
                "date": row["Date"][:10],
                "daily_device_installs": _safe_int(row.get("Daily Device Installs")),
                "daily_device_uninstalls": _safe_int(row.get("Daily Device Uninstalls")),
                "active_device_installs": _safe_int(row.get("Active Device Installs")),
            }
            for row in ov_rows[-7:]
        ]

        top_countries: list[dict[str, Any]] = []
        if country_blobs:
            c_rows = _parse_gcs_csv(country_blobs[-1].download_as_bytes(timeout=15))
            if c_rows and "Country" in c_rows[0] and "Active Device Installs" in c_rows[0]:
                max_date = max(r["Date"] for r in c_rows)
                latest_c = sorted(
                    [r for r in c_rows if r["Date"] == max_date],
                    key=lambda r: -_safe_int(r.get("Active Device Installs")),
                )
                total_act = max(sum(_safe_int(r.get("Active Device Installs")) for r in latest_c), 1)
                for r in latest_c[:8]:
                    act = _safe_int(r.get("Active Device Installs"))
                    top_countries.append(
                        {
                            "country": str(r["Country"]),
                            "active_devices": act,
                            "daily_installs": _safe_int(r.get("Daily Device Installs")),
                            "share_pct": round(act * 100.0 / total_act, 1),
                        }
                    )

        latest = history_7d[-1] if history_7d else {}
        return {
            "status": "ok",
            "blob_name": overview_blobs[-1].name,
            "latest_date": latest.get("date", "N/A"),
            "latest_installs": latest.get("daily_device_installs", 0),
            "latest_uninstalls": latest.get("daily_device_uninstalls", 0),
            "latest_active_devices": latest.get("active_device_installs", 0),
            "history_7d": history_7d,
            "top_countries": top_countries,
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc), "history_7d": [], "top_countries": []}


def _resolve_date_window(start_date: str = "", end_date: str = "", days: int = 3) -> tuple[str, str, str]:
    today_iso = datetime.now().date().isoformat()
    resolved_end = end_date or today_iso
    resolved_start = start_date or (
        datetime.fromisoformat(resolved_end).date() - timedelta(days=max(days - 1, 1))
    ).isoformat()
    return today_iso, resolved_start, resolved_end


def collect_ga4_funnel(
    cfg: ProjectAnalyticsConfig,
    start_date: str = "",
    end_date: str = "",
    days: int = 3,
) -> dict[str, Any]:
    if not cfg.ga4_property_id or not cfg.analytics_key_path or not cfg.analytics_key_path.is_file():
        return {"status": "unconfigured", "daily_rows": [], "top_countries": [], "paid_countries": []}

    today_iso, resolved_start, resolved_end = _resolve_date_window(start_date, end_date, days)

    try:
        from google.analytics.data_v1beta import BetaAnalyticsDataClient
        from google.analytics.data_v1beta.types import (
            DateRange, Dimension, Filter, FilterExpression, FilterExpressionList, Metric, RunReportRequest,
        )
        from google.oauth2 import service_account

        def exact_f(field_name: str, value: str) -> FilterExpression:
            return FilterExpression(
                filter=Filter(field_name=field_name, string_filter=Filter.StringFilter(match_type=Filter.StringFilter.MatchType.EXACT, value=value))
            )

        def combine_f(exprs: list[FilterExpression]) -> FilterExpression | None:
            return None if not exprs else (exprs[0] if len(exprs) == 1 else FilterExpression(and_group=FilterExpressionList(expressions=exprs)))

        daily_map: dict[str, dict[str, Any]] = {}

        def day_slot(raw_d: str) -> dict[str, Any]:
            iso_d = f"{raw_d[:4]}-{raw_d[4:6]}-{raw_d[6:8]}" if len(raw_d) == 8 else raw_d
            return daily_map.setdefault(
                iso_d, {"date": iso_d, "is_partial": iso_d == today_iso, "active_users": 0, "total_users": 0, "event_count": 0, "events": {}}
            )

        creds = service_account.Credentials.from_service_account_file(str(cfg.analytics_key_path))
        client = BetaAnalyticsDataClient(credentials=creds)
        dr = [DateRange(start_date=resolved_start, end_date=resolved_end)]
        base_filters = [exact_f("streamId", cfg.ga4_stream_id)] if cfg.ga4_stream_id else []
        scope_df = combine_f(base_filters)

        daily_resp = client.run_report(RunReportRequest(
            property=cfg.ga4_property_id, dimensions=[Dimension(name="date")],
            metrics=[Metric(name="activeUsers"), Metric(name="totalUsers"), Metric(name="eventCount")],
            date_ranges=dr, dimension_filter=scope_df,
        ))
        for row in daily_resp.rows:
            slot = day_slot(row.dimension_values[0].value)
            slot["active_users"], slot["total_users"], slot["event_count"] = (int(row.metric_values[i].value) for i in range(3))

        ev_resp = client.run_report(RunReportRequest(
            property=cfg.ga4_property_id, dimensions=[Dimension(name="date"), Dimension(name="eventName")],
            metrics=[Metric(name="eventCount"), Metric(name="totalUsers")],
            date_ranges=dr, dimension_filter=scope_df,
        ))
        for row in ev_resp.rows:
            day_slot(row.dimension_values[0].value)["events"][row.dimension_values[1].value] = {
                "count": int(row.metric_values[0].value), "users": int(row.metric_values[1].value),
            }

        country_resp = client.run_report(RunReportRequest(
            property=cfg.ga4_property_id, dimensions=[Dimension(name="country")],
            metrics=[Metric(name="activeUsers"), Metric(name="eventCount")],
            date_ranges=dr, dimension_filter=scope_df,
        ))
        countries = sorted(
            [{"country": r.dimension_values[0].value or "(not set)", "active_users": int(r.metric_values[0].value), "events": int(r.metric_values[1].value)} for r in country_resp.rows],
            key=lambda x: (-x["active_users"], -x["events"]),
        )

        cur_dt, end_dt = datetime.fromisoformat(resolved_start).date(), datetime.fromisoformat(resolved_end).date()
        while cur_dt <= end_dt:
            day_slot(cur_dt.isoformat())
            cur_dt += timedelta(days=1)

        ev_m = cfg.event_mapping
        suc_ev, sub_ev = ev_m.get("purchase_success", ""), ev_m.get("sub_purchase_success", "")
        suc_dim, suc_val = ev_m.get("purchase_success_dim", "").strip(), ev_m.get("purchase_success_val", "").strip()
        paid_country_map: dict[str, dict[str, int]] = {}
        try:
            if suc_ev and suc_dim and suc_val:
                for d_obj in daily_map.values():
                    d_obj["events"][suc_ev] = {"count": 0, "users": 0}
                p_resp = client.run_report(RunReportRequest(
                    property=cfg.ga4_property_id, dimensions=[Dimension(name="date"), Dimension(name="country")],
                    metrics=[Metric(name="eventCount"), Metric(name="totalUsers")], date_ranges=dr,
                    dimension_filter=combine_f([*base_filters, exact_f("eventName", suc_ev), exact_f(suc_dim, suc_val)]),
                ))
                for row in p_resp.rows:
                    ctry = row.dimension_values[1].value or "(not set)"
                    cnt, usr = int(row.metric_values[0].value), int(row.metric_values[1].value)
                    ev_slot = day_slot(row.dimension_values[0].value)["events"].setdefault(suc_ev, {"count": 0, "users": 0})
                    ev_slot["count"] += cnt
                    ev_slot["users"] += usr
                    c_slot = paid_country_map.setdefault(ctry, {"orders": 0, "users": 0})
                    c_slot["orders"] += cnt
                    c_slot["users"] += usr
            else:
                paid_evs = [e for e in dict.fromkeys([suc_ev, sub_ev]) if e]
                if paid_evs and any(d_obj["events"].get(e, {}).get("count", 0) > 0 for d_obj in daily_map.values() for e in paid_evs):
                    ev_in = FilterExpression(filter=Filter(field_name="eventName", in_list_filter=Filter.InListFilter(values=paid_evs)))
                    p_resp = client.run_report(RunReportRequest(
                        property=cfg.ga4_property_id, dimensions=[Dimension(name="country")],
                        metrics=[Metric(name="eventCount"), Metric(name="totalUsers")],
                        date_ranges=dr, dimension_filter=combine_f([*base_filters, ev_in]),
                    ))
                    for row in p_resp.rows:
                        paid_country_map[row.dimension_values[0].value or "(not set)"] = {
                            "orders": int(row.metric_values[0].value), "users": int(row.metric_values[1].value),
                        }
        except Exception:
            pass

        paid_countries = sorted([{"country": k, **v} for k, v in paid_country_map.items() if v["orders"] > 0], key=lambda x: (-x["orders"], -x["users"]))
        extra_res: dict[str, Any] = {"daily_extra": {}, "stream_names": [], "stream_daily": {}, "retention": {"cohorts": [], "by_stream": {}}}
        try:
            from ga4_retention_collector import collect_ga4_retention_and_streams
            extra_res = collect_ga4_retention_and_streams(client, cfg.ga4_property_id, resolved_start, resolved_end, cfg.ga4_stream_id, today_iso)
            for ds, row_obj in daily_map.items():
                row_obj.update(extra_res.get("daily_extra", {}).get(ds, {"new_users": 0, "sessions": 0, "engaged_sessions": 0}))
                if ds in extra_res.get("stream_daily", {}):
                    row_obj["streams"] = extra_res["stream_daily"][ds]
        except Exception:
            pass
        return {
            "status": "ok", "property_id": cfg.ga4_property_id, "stream_id": cfg.ga4_stream_id,
            "start_date": resolved_start, "end_date": resolved_end, "is_partial_end_day": resolved_end == today_iso,
            "daily_rows": [daily_map[k] for k in sorted(daily_map.keys())], "top_countries": countries[:10], "paid_countries": paid_countries,
            "stream_names": extra_res.get("stream_names", []), "retention": extra_res.get("retention", {"cohorts": [], "by_stream": {}}),
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc), "daily_rows": [], "top_countries": [], "paid_countries": []}


def collect_voided_purchases(cfg: ProjectAnalyticsConfig, start_date: str = "", end_date: str = "", days: int = 3) -> dict[str, Any]:
    pkgs = [p for p in cfg.targets.values() if p and p != "com.example.app"]
    if not pkgs or not cfg.play_api_key_path or not cfg.play_api_key_path.is_file():
        return {"status": "unconfigured", "window_voided": 0, "total_voided": 0, "by_date": {}, "by_package": {}}
    _, resolved_start, resolved_end = _resolve_date_window(start_date, end_date, days)
    try:
        import google.auth.transport.requests
        from google.oauth2 import service_account

        cred = service_account.Credentials.from_service_account_file(
            str(cfg.play_api_key_path), scopes=["https://www.googleapis.com/auth/androidpublisher"]
        )
        cred.refresh(google.auth.transport.requests.Request())
        by_pkg, window_by_pkg, by_date = {}, {}, {}
        for pkg in pkgs:
            url = f"https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{pkg}/purchases/voidedpurchases"
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {cred.token}"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                items = json.loads(resp.read().decode("utf-8")).get("voidedPurchases", [])
                by_pkg[pkg] = len(items)
                w_cnt = 0
                for item in items:
                    ts_ms = int(item.get("voidedTimeMillis") or item.get("purchaseTimeMillis") or 0)
                    v_date = datetime.fromtimestamp(ts_ms / 1000.0).date().isoformat() if ts_ms > 0 else ""
                    if v_date and resolved_start <= v_date <= resolved_end:
                        w_cnt += 1
                        by_date[v_date] = by_date.get(v_date, 0) + 1
                window_by_pkg[pkg] = w_cnt
        return {
            "status": "ok", "start_date": resolved_start, "end_date": resolved_end,
            "window_voided": sum(window_by_pkg.values()), "total_voided": sum(by_pkg.values()),
            "by_date": by_date, "by_package": by_pkg,
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc), "window_voided": 0, "total_voided": 0, "by_date": {}, "by_package": {}}


def load_release_and_metadata_context(cfg: ProjectAnalyticsConfig, target: str) -> dict[str, Any]:
    records_candidates = [cfg.project_root / "docs/release_records", cfg.project_root / "docs/product/release_records"]
    records_dir = next((d for d in records_candidates if d.is_dir()), records_candidates[0])
    recent_records: list[dict[str, Any]] = []
    if records_dir.is_dir():
        for md in sorted(records_dir.glob("20*.md"), reverse=True)[:8]:
            m = re.match(r"(\d{4}-\d{2}-\d{2})T(\d{2})-(\d{2})-(\d{2})-(.+)\.md$", md.name)
            ts_iso = f"{m.group(1)}T{m.group(2)}:{m.group(3)}:{m.group(4)}" if m else md.stem[:10]
            recent_records.append({"file": md.name, "timestamp": ts_iso, "action": m.group(5) if m else md.stem})

    tools_dir, billing_dir = cfg.project_root / "tools", cfg.project_root / "docs/billing"
    ppp_artifacts = ((list(tools_dir.rglob("*ppp*pricing*.py")) + list(tools_dir.rglob("*emerging*discount*.py"))) if tools_dir.is_dir() else []) + (
        list(billing_dir.glob("catalog-emerging*")) if billing_dir.is_dir() else []
    )
    variants: dict[str, dict[str, str]] = {}
    for meta_cand in (cfg.project_root / f"docs/{target}/ASO_METADATA_DRAFT.json", cfg.project_root / "docs/store_listing_metadata.json"):
        if meta_cand.is_file():
            try:
                raw = json.loads(meta_cand.read_text(encoding="utf-8"))
                variants = {v["name"]: v for v in raw.get("variants", []) if v.get("name")}
                if variants:
                    break
            except Exception:
                pass
    if not variants:
        for fl_rel in (f"docs/{target}/fastlane/metadata/android", f"app/src/{target}/play/listings", "docs/fastlane/metadata/android", "fastlane/metadata/android", "android/fastlane/metadata/android"):
            fl_root = cfg.project_root / fl_rel
            if fl_root.is_dir():
                for loc_dir in sorted(d for d in fl_root.iterdir() if d.is_dir()):
                    t_f, s_f, f_f = loc_dir / "title.txt", loc_dir / "short_description.txt", loc_dir / "full_description.txt"
                    variants[loc_dir.name] = {
                        "name": loc_dir.name,
                        "app_name": t_f.read_text(encoding="utf-8", errors="ignore").strip() if t_f.is_file() else "",
                        "short_description": s_f.read_text(encoding="utf-8", errors="ignore").strip() if s_f.is_file() else "",
                        "full_description": f_f.read_text(encoding="utf-8", errors="ignore").strip() if f_f.is_file() else "",
                    }
                if variants:
                    break
    return {"recent_release_records": recent_records, "ppp_pricing_deployed": cfg.ppp_pricing_active or bool(ppp_artifacts), "metadata_variants": variants}

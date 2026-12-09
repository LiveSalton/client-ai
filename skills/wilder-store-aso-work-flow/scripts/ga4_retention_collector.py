#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "google-analytics-data>=0.18.0",
#   "google-auth>=2.29.0",
#   "openpyxl>=3.1.0",
# ]
# ///
"""Project-agnostic GA4 DAU, New Users, Stream Breakdown & Cohort Retention collector."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from project_config import load_project_config, resolve_project_root


def _pct(num: int, den: int) -> float | None:
    return round(num * 100.0 / den, 1) if den > 0 else None


def _iso_from_compact(raw: str) -> str:
    return f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}" if len(raw) == 8 else raw


def collect_ga4_retention_and_streams(
    client: Any,
    property_id: str,
    start_date: str,
    end_date: str,
    stream_id: str = "",
    today_iso: str = "",
) -> dict[str, Any]:
    """Collect newUsers, sessions, multi-stream splits, and D0..D7 Cohort retention."""
    from google.analytics.data_v1beta.types import (
        Cohort,
        CohortSpec,
        CohortsRange,
        DateRange,
        Dimension,
        Filter,
        FilterExpression,
        Metric,
        RunReportRequest,
    )

    today_str = today_iso or datetime.now().astimezone().date().isoformat()
    dr = [DateRange(start_date=start_date, end_date=end_date)]
    scope_df = (
        FilterExpression(filter=Filter(field_name="streamId", string_filter=Filter.StringFilter(value=stream_id)))
        if stream_id
        else None
    )

    daily_extra: dict[str, dict[str, int]] = {}
    sess_resp = client.run_report(
        RunReportRequest(
            property=property_id,
            dimensions=[Dimension(name="date")],
            metrics=[Metric(name="newUsers"), Metric(name="sessions"), Metric(name="engagedSessions")],
            date_ranges=dr,
            dimension_filter=scope_df,
        )
    )
    for row in sess_resp.rows:
        iso_d = _iso_from_compact(row.dimension_values[0].value)
        daily_extra[iso_d] = {
            "new_users": int(row.metric_values[0].value),
            "sessions": int(row.metric_values[1].value),
            "engaged_sessions": int(row.metric_values[2].value),
        }

    stream_daily: dict[str, dict[str, dict[str, int]]] = defaultdict(dict)
    stream_names: list[str] = []
    if not stream_id:
        st_resp = client.run_report(
            RunReportRequest(
                property=property_id,
                dimensions=[Dimension(name="date"), Dimension(name="streamName")],
                metrics=[Metric(name="activeUsers"), Metric(name="newUsers")],
                date_ranges=dr,
                limit=500,
            )
        )
        seen_streams: set[str] = set()
        for row in st_resp.rows:
            iso_d = _iso_from_compact(row.dimension_values[0].value)
            sname = row.dimension_values[1].value or "(default)"
            seen_streams.add(sname)
            stream_daily[iso_d][sname] = {
                "active_users": int(row.metric_values[0].value),
                "new_users": int(row.metric_values[1].value),
            }
        stream_names = sorted(seen_streams)

    start_dt = date.fromisoformat(start_date)
    end_dt = date.fromisoformat(end_date)
    # Exclude partial end-day from cohort anchor list when end_date == today so D0 is complete.
    cohort_end_dt = end_dt - timedelta(days=1) if end_date == today_str and end_dt > start_dt else end_dt
    cohort_dates: list[date] = []
    cur = cohort_end_dt
    while cur >= start_dt and len(cohort_dates) < 12:
        cohort_dates.append(cur)
        cur -= timedelta(days=1)
    cohort_dates.reverse()

    cohorts_out: list[dict[str, Any]] = []
    by_stream_retention: dict[str, list[dict[str, Any]]] = {}

    if cohort_dates:
        cohorts = [
            Cohort(
                name=d.isoformat(),
                dimension="firstSessionDate",
                date_range=DateRange(start_date=d.isoformat(), end_date=d.isoformat()),
            )
            for d in cohort_dates
        ]
        c_resp = client.run_report(
            RunReportRequest(
                property=property_id,
                dimensions=[Dimension(name="cohort"), Dimension(name="cohortNthDay")],
                metrics=[Metric(name="cohortActiveUsers")],
                dimension_filter=scope_df,
                cohort_spec=CohortSpec(
                    cohorts=cohorts,
                    cohorts_range=CohortsRange(
                        granularity=CohortsRange.Granularity.DAILY, start_offset=0, end_offset=7
                    ),
                ),
                limit=500,
            )
        )
        c_map: dict[str, dict[str, int]] = defaultdict(dict)
        for row in c_resp.rows:
            c_map[row.dimension_values[0].value][row.dimension_values[1].value] = int(row.metric_values[0].value)

        for d in cohort_dates:
            ds = d.isoformat()
            d_vals = c_map.get(ds, {})
            d0 = d_vals.get("0000", 0)
            entry: dict[str, Any] = {
                "date": ds,
                "d0": d0,
                "d1_partial": (d + timedelta(days=1)).isoformat() == today_str,
            }
            for off, key in ((1, "d1"), (2, "d2"), (3, "d3"), (7, "d7")):
                target_d = (d + timedelta(days=off)).isoformat()
                if target_d > end_date:
                    entry[key] = None
                    entry[f"{key}_pct"] = None
                else:
                    val = d_vals.get(f"{off:04d}", 0)
                    entry[key] = val
                    entry[f"{key}_pct"] = _pct(val, d0)
            cohorts_out.append(entry)

        if len(stream_names) > 1:
            recent_dates = cohort_dates[-7:]
            recent_cohorts = [
                Cohort(
                    name=d.isoformat(),
                    dimension="firstSessionDate",
                    date_range=DateRange(start_date=d.isoformat(), end_date=d.isoformat()),
                )
                for d in recent_dates
            ]
            for sname in stream_names:
                s_filter = FilterExpression(
                    filter=Filter(field_name="streamName", string_filter=Filter.StringFilter(value=sname))
                )
                s_resp = client.run_report(
                    RunReportRequest(
                        property=property_id,
                        dimensions=[Dimension(name="cohort"), Dimension(name="cohortNthDay")],
                        metrics=[Metric(name="cohortActiveUsers")],
                        dimension_filter=s_filter,
                        cohort_spec=CohortSpec(
                            cohorts=recent_cohorts,
                            cohorts_range=CohortsRange(
                                granularity=CohortsRange.Granularity.DAILY, start_offset=0, end_offset=3
                            ),
                        ),
                        limit=300,
                    )
                )
                s_map: dict[str, dict[str, int]] = defaultdict(dict)
                for row in s_resp.rows:
                    s_map[row.dimension_values[0].value][row.dimension_values[1].value] = int(row.metric_values[0].value)
                s_rows = []
                for d in recent_dates:
                    ds = d.isoformat()
                    dv = s_map.get(ds, {})
                    d0 = dv.get("0000", 0)
                    d1 = dv.get("0001", 0) if (d + timedelta(days=1)).isoformat() <= end_date else None
                    s_rows.append({"date": ds, "d0": d0, "d1": d1, "d1_pct": _pct(d1, d0) if d1 is not None else None})
                by_stream_retention[sname] = s_rows

    return {
        "daily_extra": daily_extra,
        "stream_names": stream_names,
        "stream_daily": dict(stream_daily),
        "retention": {"cohorts": cohorts_out, "by_stream": by_stream_retention},
    }


def main() -> None:
    p = argparse.ArgumentParser(description="GA4 DAU, New Users & Cohort Retention Standalone Query")
    p.add_argument("--project-root", default="")
    p.add_argument("--config", default="")
    p.add_argument("--days", type=int, default=10)
    p.add_argument("--start-date", default="")
    p.add_argument("--end-date", default="")
    p.add_argument("--json-stdout", action="store_true")
    args = p.parse_args()

    root = resolve_project_root(args.project_root)
    cfg = load_project_config(root, args.config)
    if not cfg.ga4_property_id or not cfg.analytics_key_path or not cfg.analytics_key_path.is_file():
        raise SystemExit("[ERROR] GA4 property or analytics key is not configured.")

    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.oauth2 import service_account
    from data_collectors import collect_ga4_funnel

    res = collect_ga4_funnel(cfg, start_date=args.start_date, end_date=args.end_date, days=args.days)
    if args.json_stdout:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    print(f"=== GA4 DAU, New Users & Retention [{cfg.project_name}] ({res['start_date']} ~ {res['end_date']}) ===")
    for r in res.get("daily_rows", []):
        fo = r.get("events", {}).get("first_open", {}).get("users", 0)
        rem = r.get("events", {}).get("app_remove", {}).get("users", 0)
        tag = " (partial)" if r.get("is_partial") else ""
        print(f"  {r['date']}{tag}: DAU={r['active_users']}, new={r.get('new_users', 0)}, first_open={fo}, sessions={r.get('sessions', 0)}, app_remove={rem}")
    print("\n--- Cohort Retention ---")
    for c in res.get("retention", {}).get("cohorts", []):
        d1s = f"{c['d1']} ({c['d1_pct']}%)" if c["d1"] is not None else "-"
        d3s = f"{c['d3']} ({c['d3_pct']}%)" if c["d3"] is not None else "-"
        d7s = f"{c['d7']} ({c['d7_pct']}%)" if c["d7"] is not None else "-"
        p_mark = "*" if c.get("d1_partial") else ""
        print(f"  {c['date']}: D0={c['d0']}, D1={d1s}{p_mark}, D3={d3s}, D7={d7s}")


if __name__ == "__main__":
    main()

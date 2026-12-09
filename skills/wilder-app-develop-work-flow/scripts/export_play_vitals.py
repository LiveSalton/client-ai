#!/usr/bin/env python3
"""Export Android Vitals ANR/Crash issues, stack traces, and daily rate metrics
from the Google Play Developer Reporting API (v1beta1).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

BASE_URL = "https://playdeveloperreporting.googleapis.com/v1beta1"
SCOPE = "https://www.googleapis.com/auth/playdeveloperreporting"
METRIC_TIMEZONE = "America/Los_Angeles"
RETRY_STATUS_CODES = {429, 500, 502, 503, 504}
VALID_ERROR_TYPES = {"ANR", "CRASH", "NON_FATAL"}


def _require_deps() -> tuple[Any, Any, Any]:
    try:
        import requests  # type: ignore
        from google.auth.transport.requests import Request  # type: ignore
        from google.oauth2 import service_account  # type: ignore
    except ImportError as exc:
        raise SystemExit(
            "Missing required packages (google-auth, requests). "
            "Run with your project's analytics venv python or install them via:\n"
            "  pip install google-auth requests\n"
            f"Original error: {exc}"
        ) from exc
    return requests, service_account, Request


def _call_with_retry(fn: Any, max_attempts: int = 5, base_delay: float = 1.5) -> Any:
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            resp = fn()
            if resp is not None and getattr(resp, "status_code", 200) in RETRY_STATUS_CODES:
                if attempt + 1 < max_attempts:
                    time.sleep(base_delay * (attempt + 1))
                    continue
            return resp
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if attempt + 1 >= max_attempts:
                raise
            time.sleep(base_delay * (attempt + 1))
    if last_exc is not None:
        raise last_exc
    raise RuntimeError("Retry loop exited unexpectedly")


def _get_headers(credentials_path: Path) -> dict[str, str]:
    _, service_account, Request = _require_deps()
    creds = service_account.Credentials.from_service_account_file(
        str(credentials_path),
        scopes=[SCOPE],
    )
    _call_with_retry(lambda: creds.refresh(Request()))
    return {"Authorization": f"Bearer {creds.token}"}


def _utc_interval_params(days: int) -> dict[str, Any]:
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    start = now - dt.timedelta(days=days)
    return {
        "interval.startTime.year": start.year,
        "interval.startTime.month": start.month,
        "interval.startTime.day": start.day,
        "interval.startTime.hours": start.hour,
        "interval.endTime.year": now.year,
        "interval.endTime.month": now.month,
        "interval.endTime.day": now.day,
        "interval.endTime.hours": now.hour,
    }


def _search_paginated(
    package: str,
    endpoint: str,
    result_key: str,
    headers: dict[str, str],
    base_params: dict[str, Any],
    limit: int,
) -> list[dict[str, Any]]:
    requests, _, _ = _require_deps()
    items: list[dict[str, Any]] = []
    page_token: str | None = None

    while len(items) < limit:
        page_size = min(100, limit - len(items))
        params = {**base_params, "pageSize": page_size}
        if page_token:
            params["pageToken"] = page_token

        url = f"{BASE_URL}/apps/{package}/{endpoint}"
        resp = _call_with_retry(
            lambda: requests.get(url, headers=headers, params=params, timeout=30)
        )
        if resp.status_code != 200:
            raise RuntimeError(
                f"GET {endpoint} failed ({resp.status_code}): {resp.text[:600]}"
            )
        payload = resp.json()
        batch = payload.get(result_key, [])
        items.extend(batch)
        page_token = payload.get("nextPageToken")
        if not page_token or not batch:
            break

    return items[:limit]


def _get_daily_fresh_end_date(
    package: str,
    metric_set: str,
    headers: dict[str, str],
) -> dt.date:
    requests, _, _ = _require_deps()
    url = f"{BASE_URL}/apps/{package}/{metric_set}"
    resp = _call_with_retry(lambda: requests.get(url, headers=headers, timeout=30))
    if resp.status_code == 200:
        freshnesses = (resp.json().get("freshnessInfo") or {}).get("freshnesses", [])
        for item in freshnesses:
            if item.get("aggregationPeriod") == "DAILY":
                latest = item.get("latestEndTime") or {}
                if all(k in latest for k in ("year", "month", "day")):
                    return dt.date(int(latest["year"]), int(latest["month"]), int(latest["day"]))
    return dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=2)


def _query_daily_metric_set(
    package: str,
    metric_set: str,
    metrics: list[str],
    headers: dict[str, str],
    days: int,
) -> dict[str, Any]:
    requests, _, _ = _require_deps()
    end_date = _get_daily_fresh_end_date(package, metric_set, headers)
    start_date = end_date - dt.timedelta(days=days)
    body = {
        "timelineSpec": {
            "aggregationPeriod": "DAILY",
            "startTime": {
                "year": start_date.year,
                "month": start_date.month,
                "day": start_date.day,
                "timeZone": {"id": METRIC_TIMEZONE},
            },
            "endTime": {
                "year": end_date.year,
                "month": end_date.month,
                "day": end_date.day,
                "timeZone": {"id": METRIC_TIMEZONE},
            },
        },
        "metrics": metrics,
        "pageSize": max(31, days + 2),
    }
    url = f"{BASE_URL}/apps/{package}/{metric_set}:query"
    resp = _call_with_retry(
        lambda: requests.post(url, headers=headers, json=body, timeout=30)
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"POST {metric_set}:query failed ({resp.status_code}): {resp.text[:600]}"
        )
    return resp.json()


def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _build_summary_md(
    package: str,
    days: int,
    issues_by_type: dict[str, list[dict[str, Any]]],
    reports_by_type: dict[str, list[dict[str, Any]]],
    metrics_data: dict[str, Any] | None,
) -> str:
    lines: list[str] = [
        f"# Android Vitals Summary (`{package}`)",
        "",
        f"- Window: last {days} days (UTC hour-aligned for errors, `{METRIC_TIMEZONE}` for daily rates)",
        f"- Generated at: {dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        "",
    ]

    if metrics_data:
        lines.append("## Daily Rate Metrics")
        lines.append("")
        for key, label in (("anrRateMetricSet", "ANR"), ("crashRateMetricSet", "Crash")):
            rows = (metrics_data.get(key) or {}).get("rows", [])
            lines.append(f"- **{label}** daily rows: {len(rows)}")
            if rows:
                latest = rows[-1]
                st = latest.get("startTime", {})
                date_str = f"{st.get('year', '')}-{st.get('month', 0):02d}-{st.get('day', 0):02d}"
                vals = {
                    m.get("metric"): m.get("decimalValue", {}).get("value")
                    for m in latest.get("metrics", [])
                }
                lines.append(f"  - Latest ({date_str}): {json.dumps(vals, ensure_ascii=False)}")
        lines.append("")

    for err_type, issues in issues_by_type.items():
        lines.append(f"## {err_type} Issues ({len(issues)})")
        lines.append("")
        if not issues:
            lines.append("No issues returned in this window.")
            lines.append("")
            continue
        lines.append("| Reports | Users | Last Version | Cause | Location | Last Seen |")
        lines.append("|---:|---:|---:|---|---|---|")
        for issue in issues[:20]:
            count = issue.get("errorReportCount", "0")
            users = issue.get("distinctUsers", "0")
            ver = (issue.get("lastAppVersion") or {}).get("versionCode", "-")
            cause = str(issue.get("cause", "-")).replace("|", "\\|").replace("\n", " ")[:80]
            loc = str(issue.get("location", "-")).replace("|", "\\|").replace("\n", " ")[:60]
            last_seen = issue.get("lastErrorReportTime", "-")
            lines.append(f"| {count} | {users} | {ver} | `{cause}` | `{loc}` | {last_seen} |")
        lines.append("")

        reports = reports_by_type.get(err_type, [])
        if reports:
            lines.append(f"### Sample {err_type} Stack Traces (top {min(5, len(reports))})")
            lines.append("")
            for idx, rep in enumerate(reports[:5], 1):
                ver = (rep.get("appVersion") or {}).get("versionCode", "-")
                os_api = (rep.get("osVersion") or {}).get("apiLevel", "-")
                dev = (rep.get("deviceModel") or {}).get("deviceId", "-")
                text = (rep.get("reportText") or "").strip()
                snippet = "\n".join(text.splitlines()[:25])
                lines.append(f"#### {err_type} #{idx} (v{ver}, API {os_api}, device `{dev}`)")
                lines.append("```text")
                lines.append(snippet)
                lines.append("```")
                lines.append("")

    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export Google Play Android Vitals ANR & Crash issues, stack traces, and daily rates."
    )
    parser.add_argument("--package", required=True, help="Android applicationId, e.g. com.example.app")
    parser.add_argument(
        "--credentials",
        default=os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", ""),
        help="Path to Google Play Service Account JSON (or set GOOGLE_APPLICATION_CREDENTIALS).",
    )
    parser.add_argument("--days", type=int, default=30, help="Lookback window in days (default: 30).")
    parser.add_argument(
        "--types",
        default="ANR,CRASH",
        help="Comma-separated errorIssueType values: ANR, CRASH, NON_FATAL (default: ANR,CRASH).",
    )
    parser.add_argument("--max-issues", type=int, default=50, help="Max issues per type (default: 50).")
    parser.add_argument("--max-reports", type=int, default=20, help="Max stack-trace reports per type (default: 20).")
    parser.add_argument("--out-dir", default="temp/vitals", help="Output directory (default: temp/vitals).")
    parser.add_argument("--skip-metrics", action="store_true", help="Skip daily anrRate/crashRate metric queries.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.credentials:
        print("Error: --credentials or GOOGLE_APPLICATION_CREDENTIALS is required.", file=sys.stderr)
        return 2

    cred_path = Path(args.credentials).expanduser().resolve()
    if not cred_path.is_file():
        print(f"Error: credentials file not found: {cred_path}", file=sys.stderr)
        return 2

    error_types = [t.strip().upper() for t in args.types.split(",") if t.strip()]
    invalid = [t for t in error_types if t not in VALID_ERROR_TYPES]
    if not error_types or invalid:
        print(f"Error: invalid --types {invalid}; allowed: {sorted(VALID_ERROR_TYPES)}", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    headers = _get_headers(cred_path)
    interval_params = _utc_interval_params(args.days)

    issues_by_type: dict[str, list[dict[str, Any]]] = {}
    reports_by_type: dict[str, list[dict[str, Any]]] = {}

    for err_type in error_types:
        params = {**interval_params, "filter": f"errorIssueType = {err_type}"}
        issues = _search_paginated(
            args.package, "errorIssues:search", "errorIssues", headers, params, args.max_issues
        )
        reports = _search_paginated(
            args.package, "errorReports:search", "errorReports", headers, params, args.max_reports
        )
        issues_by_type[err_type] = issues
        reports_by_type[err_type] = reports
        _write_json(out_dir / f"issues_{err_type.lower()}.json", {"errorIssues": issues})
        _write_json(out_dir / f"reports_{err_type.lower()}.json", {"errorReports": reports})

    metrics_data: dict[str, Any] | None = None
    if not args.skip_metrics:
        metrics_data = {
            "anrRateMetricSet": _query_daily_metric_set(
                args.package, "anrRateMetricSet", ["anrRate", "distinctUsers"], headers, args.days
            ),
            "crashRateMetricSet": _query_daily_metric_set(
                args.package, "crashRateMetricSet", ["crashRate", "distinctUsers"], headers, args.days
            ),
        }
        _write_json(out_dir / "metrics_daily.json", metrics_data)

    summary = _build_summary_md(args.package, args.days, issues_by_type, reports_by_type, metrics_data)
    (out_dir / "vitals_summary.md").write_text(summary, encoding="utf-8")

    print(
        json.dumps(
            {
                "package": args.package,
                "out_dir": str(out_dir),
                "issues": {k: len(v) for k, v in issues_by_type.items()},
                "reports": {k: len(v) for k, v in reports_by_type.items()},
                "metrics_included": not args.skip_metrics,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

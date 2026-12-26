#!/usr/bin/env python3
"""Google Play category demand, newcomer velocity, and own-app SERP probe.

Read-only stdlib CLI reusing `data_collectors._fetch_serp_single`.
Estimates per-app daily install velocity from Play detail pages' embedded
install counters and release dates, flags relisted/date-reset legacy apps,
and optionally benchmarks an owned package across queried markets.
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from threading import Lock
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from data_collectors import SERP_HEADERS, _fetch_serp_single  # noqa: E402

DEFAULT_HL_BY_GL: dict[str, str] = {
    "US": "en_US",
    "GB": "en_GB",
    "CA": "en_CA",
    "AU": "en_AU",
    "IN": "en_IN",
    "BR": "pt_BR",
    "MX": "es_419",
    "ES": "es_ES",
    "DE": "de_DE",
    "FR": "fr_FR",
    "JP": "ja_JP",
    "KR": "ko_KR",
    "ID": "id_ID",
    "VN": "vi_VN",
    "TH": "th_TH",
    "TR": "tr_TR",
    "RU": "ru_RU",
}

_DATE_RE = re.compile(r'"([A-Z][a-z]{2} \d{1,2}, 20\d{2})"')
_TITLE_RE = re.compile(r"<h1[^>]*><span[^>]*>(.*?)</span></h1>")
_DL_LABEL_RE = re.compile(r"([0-9,.+KMB]+)\s*</div>\s*<div[^>]*>Downloads</div>")
_EXACT_DL_RE = re.compile(r'\["([0-9,]+\+)",(\d+),(\d+),"([^"]+)"\]')
_RATING_RE = re.compile(r'aria-label="Rated ([0-9.]+) stars')
_REVIEWS_RE = re.compile(r"([0-9,.+KMB]+)\s+reviews")
_UPDATED_RE = re.compile(r"Updated on</div><div[^>]*>([^<]+)</div>")
_RELEASED_RE = re.compile(r"Released on</div><div[^>]*>([^<]+)</div>")


def parse_us_date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return datetime.strptime(raw.strip(), "%b %d, %Y").date()
    except ValueError:
        return None


def _extract_release_date_str(body: str) -> str | None:
    m_rel = _RELEASED_RE.search(body)
    if m_rel:
        return m_rel.group(1).strip()
    ds5_idx = body.find("key: 'ds:5'")
    scope = body[ds5_idx:] if ds5_idx != -1 else body
    dates = _DATE_RE.findall(scope)
    if dates:
        return dates[0]
    fallback = _DATE_RE.findall(body)
    return fallback[0] if fallback else None


def parse_play_detail_html(
    body: str,
    pkg: str,
    *,
    as_of: date | None = None,
    newcomer_months: int = 24,
    fallback_title: str = "",
) -> dict[str, Any]:
    """Parse public Google Play app detail HTML (en_US) into normalized metrics."""
    today = as_of or date.today()
    title_m = _TITLE_RE.search(body)
    dl_m = _DL_LABEL_RE.search(body)
    exact_m = _EXACT_DL_RE.search(body)
    rat_m = _RATING_RE.search(body)
    rev_m = _REVIEWS_RE.search(body)
    upd_m = _UPDATED_RE.search(body)

    title = html_lib.unescape(title_m.group(1)).strip() if title_m else fallback_title
    downloads_label = dl_m.group(1) if dl_m else (exact_m.group(4) if exact_m else None)
    exact_installs = int(exact_m.group(3)) if exact_m else None
    rating = float(rat_m.group(1)) if rat_m else None
    reviews_label = rev_m.group(1) if rev_m else None

    rel_raw = _extract_release_date_str(body)
    upd_raw = upd_m.group(1).strip() if upd_m else None
    rel_date = parse_us_date(rel_raw)
    upd_date = parse_us_date(upd_raw)

    age_days: int | None = None
    anomaly_reason: str | None = None
    if rel_date is None:
        anomaly_reason = "missing_release_date"
    elif rel_date > today:
        anomaly_reason = "future_release_date"
    else:
        age_days = max(1, (today - rel_date).days)
        if exact_installs is not None:
            # Legacy apps re-listed on Play often show released_on == updated_on with millions of installs.
            if upd_date is not None and rel_date == upd_date and age_days <= 180 and exact_installs >= 100_000:
                anomaly_reason = "relist_or_date_reset"
            elif age_days <= 540 and exact_installs >= 1_000_000:
                anomaly_reason = "high_installs_short_age_verify_relist_or_ua"

    is_relist = anomaly_reason in {"missing_release_date", "future_release_date", "relist_or_date_reset"}
    daily_avg: float | None = None
    if exact_installs is not None and age_days is not None and not is_relist:
        daily_avg = round(exact_installs / age_days, 2)

    is_newcomer = (
        rel_date is not None
        and age_days is not None
        and age_days <= max(1, newcomer_months) * 30
        and not is_relist
    )

    return {
        "pkg": pkg,
        "title": title,
        "downloads_label": downloads_label,
        "exact_installs": exact_installs,
        "rating": rating,
        "reviews_label": reviews_label,
        "released_on": rel_date.isoformat() if rel_date else None,
        "updated_on": upd_date.isoformat() if upd_date else None,
        "age_days": age_days,
        "daily_avg": daily_avg,
        "is_newcomer": is_newcomer,
        "anomaly_reason": anomaly_reason,
        "error": None,
    }


def fetch_play_detail(
    pkg: str,
    *,
    timeout: int = 12,
    as_of: date | None = None,
    newcomer_months: int = 24,
    fallback_title: str = "",
) -> dict[str, Any]:
    url = f"https://play.google.com/store/apps/details?id={pkg}&hl=en_US&gl=US"
    req = urllib.request.Request(url, headers=SERP_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
    except Exception as exc:
        return {"pkg": pkg, "title": fallback_title, "error": str(exc)}
    return parse_play_detail_html(
        body, pkg, as_of=as_of, newcomer_months=newcomer_months, fallback_title=fallback_title
    )


def parse_query_specs(raw: str) -> list[tuple[str, str, str]]:
    """Parse comma-separated `keyword[:GL[:hl]]` query definitions."""
    specs: list[tuple[str, str, str]] = []
    for chunk in raw.split(","):
        item = chunk.strip()
        if not item:
            continue
        parts = [p.strip() for p in item.split(":")]
        kw = parts[0]
        if not kw:
            continue
        gl = parts[1].upper() if len(parts) >= 2 and parts[1] else "US"
        hl = parts[2] if len(parts) >= 3 and parts[2] else DEFAULT_HL_BY_GL.get(gl, "en_US")
        specs.append((kw, gl, hl))
    return specs


def run_probe(
    *,
    queries: list[tuple[str, str, str]],
    packages: list[str],
    top_n: int = 5,
    own_pkg: str = "",
    newcomer_months: int = 24,
    workers: int = 4,
    timeout: int = 12,
    as_of: date | None = None,
) -> dict[str, Any]:
    today = as_of or date.today()
    cache: dict[str, dict[str, Any]] = {}
    cache_lock = Lock()

    def get_detail(pkg: str, fallback_title: str = "") -> dict[str, Any]:
        with cache_lock:
            if pkg in cache:
                return cache[pkg]
        info = fetch_play_detail(
            pkg, timeout=timeout, as_of=today, newcomer_months=newcomer_months, fallback_title=fallback_title
        )
        with cache_lock:
            cache[pkg] = info
        return info

    def probe_query(spec: tuple[str, str, str]) -> dict[str, Any]:
        kw, gl, hl = spec
        raw_apps = _fetch_serp_single(kw, hl, gl, timeout=timeout)
        own_rank = None
        if own_pkg:
            own_rank = next((i for i, a in enumerate(raw_apps, 1) if a["pkg"] == own_pkg), None)
        top_entries = []
        for rank, app in enumerate(raw_apps[:top_n], 1):
            detail = get_detail(app["pkg"], fallback_title=app.get("title", ""))
            top_entries.append({"rank": rank, "serp_title": app.get("title", ""), **detail})
        return {
            "query": kw,
            "gl": gl,
            "hl": hl,
            "total_fetched": len(raw_apps),
            "own_rank": own_rank,
            "top": top_entries,
        }

    query_results: list[dict[str, Any]] = []
    if queries:
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            query_results = list(pool.map(probe_query, queries))

    extra_pkgs = list(dict.fromkeys([p for p in packages if p] + ([own_pkg] if own_pkg else [])))
    if extra_pkgs:
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            list(pool.map(get_detail, extra_pkgs))

    all_apps = sorted(
        cache.values(),
        key=lambda a: (a.get("daily_avg") is not None, a.get("daily_avg") or -1.0),
        reverse=True,
    )
    newcomers = [a for a in all_apps if a.get("is_newcomer")]
    anomalies = [a for a in all_apps if a.get("anomaly_reason")]

    return {
        "as_of": today.isoformat(),
        "newcomer_months": newcomer_months,
        "own_pkg": own_pkg or None,
        "own_detail": cache.get(own_pkg) if own_pkg else None,
        "queries": query_results,
        "newcomers": newcomers,
        "anomalies": anomalies,
        "all_apps": all_apps,
        "caveats": [
            "Play 详情页内嵌计数值非 Play Console 后台官方报表，仅用于横向比较量级。",
            "公开数据无法剥离自然 ASO、Google Ads / Meta 买量与矩阵导量成分。",
            "本脚本仅覆盖 Google Play；iOS 需独立验证。",
        ],
    }


def _fmt_num(val: int | None) -> str:
    if val is None:
        return "—"
    if val >= 1_000_000:
        return f"~{val / 1_000_000:.2f}M"
    if val >= 1_000:
        return f"~{val / 1_000:.1f}K"
    return f"~{val}"


def _fmt_daily(app: dict[str, Any]) -> str:
    if app.get("daily_avg") is None:
        return f"— ({app['anomaly_reason']})" if app.get("anomaly_reason") else "—"
    tag = " ⚠️" if app.get("anomaly_reason") else ""
    return f"~{app['daily_avg']:.1f}/天{tag}"


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Google Play 品类日均下载与新包增速实测（{report['as_of']}）",
        "",
    ]
    own = report.get("own_detail")
    if own:
        lines.extend([
            "## 自有应用基准",
            f"- `{own['pkg']}` | {own.get('title') or '—'} | 总下载 {_fmt_num(own.get('exact_installs'))} | "
            f"日均 {_fmt_daily(own)} | {own.get('rating') or '—'}★ ({own.get('reviews_label') or '—'}) | "
            f"上线 {own.get('released_on') or '—'}",
            "",
        ])

    if report["queries"]:
        lines.append("## 关键词 SERP Top 结果")
        for q in report["queries"]:
            own_txt = f" | 自有包排名: #{q['own_rank']}" if q.get("own_rank") else (
                " | 自有包排名: 未进榜" if report.get("own_pkg") else ""
            )
            lines.append(f"\n### `[{q['query']}]` ({q['gl']}/{q['hl']}, fetched={q['total_fetched']}{own_txt})")
            lines.append("| # | 应用 | 包名 | 估算总下载 | 折合日均 | 评分(评数) | 上线日 | 更新日 |")
            lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
            for item in q["top"]:
                rat = f"{item['rating']}★ ({item.get('reviews_label') or '—'})" if item.get("rating") is not None else "—"
                lines.append(
                    f"| #{item['rank']} | {item.get('title') or item.get('serp_title') or '—'} | `{item['pkg']}` | "
                    f"{_fmt_num(item.get('exact_installs'))} | {_fmt_daily(item)} | {rat} | "
                    f"{item.get('released_on') or '—'} | {item.get('updated_on') or '—'} |"
                )
        lines.append("")

    lines.append(f"## 近期新包增速汇总（近 {report['newcomer_months']} 个月上线，按日均降序）")
    if report["newcomers"]:
        lines.append("| 包名 | 应用名 | 上线日 | 估算总下载 | 折合日均 | 评分 | 备注 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for app in report["newcomers"]:
            rat = f"{app['rating']}★" if app.get("rating") is not None else "—"
            note = app.get("anomaly_reason") or ""
            lines.append(
                f"| `{app['pkg']}` | {app.get('title') or '—'} | {app.get('released_on') or '—'} | "
                f"{_fmt_num(app.get('exact_installs'))} | {_fmt_daily(app)} | {rat} | {note} |"
            )
    else:
        lines.append("- 未命中近期上线新包。")

    if report["anomalies"]:
        lines.append("\n## 日期/体量异常提示")
        for app in report["anomalies"]:
            lines.append(
                f"- `{app['pkg']}`: reason=`{app['anomaly_reason']}`, rel={app.get('released_on')}, "
                f"upd={app.get('updated_on')}, installs={_fmt_num(app.get('exact_installs'))}"
            )

    lines.append("\n## 证据边界（必读）")
    for c in report["caveats"]:
        lines.append(f"- {c}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Google Play category demand & newcomer velocity probe.")
    parser.add_argument("--queries", default="", help="Comma-separated `keyword[:GL[:hl]]` specs.")
    parser.add_argument("--packages", default="", help="Extra comma-separated package IDs to inspect.")
    parser.add_argument("--own-pkg", default="", help="Owned package ID to benchmark across queries.")
    parser.add_argument("--top", type=int, default=5, help="Top N SERP results per query (default: 5).")
    parser.add_argument("--newcomer-months", type=int, default=24, help="Newcomer window in months (default: 24).")
    parser.add_argument("--workers", type=int, default=4, help="Concurrent HTTP workers (default: 4).")
    parser.add_argument("--timeout", type=int, default=12, help="Per-request timeout seconds (default: 12).")
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of Markdown.")
    parser.add_argument("--out", default="", help="Optional output file path.")
    args = parser.parse_args(argv)

    queries = parse_query_specs(args.queries)
    packages = [p.strip() for p in args.packages.split(",") if p.strip()]
    if not queries and not packages and not args.own_pkg:
        parser.error("Provide at least one of --queries, --packages, or --own-pkg.")

    report = run_probe(
        queries=queries,
        packages=packages,
        top_n=max(1, args.top),
        own_pkg=args.own_pkg.strip(),
        newcomer_months=max(1, args.newcomer_months),
        workers=max(1, args.workers),
        timeout=max(1, args.timeout),
    )
    output = json.dumps(report, ensure_ascii=False, indent=2) if args.json else render_markdown(report)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
    else:
        print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

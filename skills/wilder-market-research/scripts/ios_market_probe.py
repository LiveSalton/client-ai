#!/usr/bin/env python3
"""App Store (iOS) market intelligence, newcomer, activity & RSS chart probe.

Zero-dependency stdlib CLI mirroring `category_demand_probe.py` for iOS.
Uses `curl` (with `urllib` fallback) to avoid chunked `IncompleteRead` issues
on Apple's iTunes Search/Lookup and Marketing Tools RSS JSON endpoints.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from threading import Lock
from typing import Any

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def parse_iso_date(raw: str | None) -> date | None:
    if not raw:
        return None
    val = raw.strip()[:10]
    try:
        return datetime.strptime(val, "%Y-%m-%d").date()
    except ValueError:
        return None


def fetch_json(url: str, *, timeout: int = 12) -> tuple[dict[str, Any] | None, str | None]:
    """Fetch JSON via curl first (resilient against Apple chunked reads), fallback to urllib."""
    if shutil.which("curl"):
        try:
            proc = subprocess.run(
                ["curl", "-sSL", "--max-time", str(timeout), "-A", USER_AGENT, url],
                capture_output=True,
                text=True,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return json.loads(proc.stdout), None
            err = proc.stderr.strip() or f"curl exit {proc.returncode}"
            return None, err
        except Exception as exc:
            return None, str(exc)

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="ignore")), None
    except Exception as exc:
        return None, str(exc)


def parse_query_specs(raw: str) -> list[tuple[str, str]]:
    """Parse comma-separated `keyword[:COUNTRY]` specs (default country US)."""
    specs: list[tuple[str, str]] = []
    for chunk in raw.split(","):
        item = chunk.strip()
        if not item:
            continue
        parts = [p.strip() for p in item.split(":")]
        kw = parts[0]
        if not kw:
            continue
        cc = parts[1].upper() if len(parts) >= 2 and parts[1] else "US"
        specs.append((kw, cc))
    return specs


def parse_rss_specs(raw: str) -> list[tuple[str, str, int]]:
    """Parse comma-separated `COUNTRY:CHART[:LIMIT]` specs (e.g. US:top-free:25)."""
    specs: list[tuple[str, str, int]] = []
    for chunk in raw.split(","):
        item = chunk.strip()
        if not item:
            continue
        parts = [p.strip() for p in item.split(":")]
        cc = parts[0].upper() if parts[0] else "US"
        chart = parts[1].lower() if len(parts) >= 2 and parts[1] else "top-free"
        limit = 25
        if len(parts) >= 3 and parts[2].isdigit():
            limit = max(1, min(100, int(parts[2])))
        specs.append((cc, chart, limit))
    return specs


def normalize_itunes_item(
    item: dict[str, Any],
    *,
    country: str = "US",
    as_of: date | None = None,
    newcomer_months: int = 24,
) -> dict[str, Any]:
    """Normalize a raw iTunes Search/Lookup result into comparable iOS proxy metrics."""
    today = as_of or date.today()
    app_id = str(item.get("trackId") or "")
    rel_date = parse_iso_date(item.get("releaseDate"))
    upd_date = parse_iso_date(item.get("currentVersionReleaseDate"))

    age_days: int | None = None
    if rel_date and rel_date <= today:
        age_days = max(1, (today - rel_date).days)

    days_since_update: int | None = None
    activity_status = "unknown"
    if upd_date and upd_date <= today:
        days_since_update = max(0, (today - upd_date).days)
        if days_since_update <= 90:
            activity_status = "active"
        elif days_since_update <= 365:
            activity_status = "slow"
        else:
            activity_status = "zombie"

    rating_count = int(item.get("userRatingCount") or 0)
    raw_rating = item.get("averageUserRating")
    rating = round(float(raw_rating), 2) if raw_rating is not None else None
    rating_per_day = round(rating_count / age_days, 2) if age_days else None

    is_newcomer = age_days is not None and age_days <= max(1, newcomer_months) * 30
    desc = str(item.get("description") or "")

    return {
        "app_id": app_id,
        "country": country.upper(),
        "name": str(item.get("trackName") or ""),
        "seller": str(item.get("sellerName") or item.get("artistName") or ""),
        "bundle_id": str(item.get("bundleId") or ""),
        "primary_genre": str(item.get("primaryGenreName") or ""),
        "genres": list(item.get("genres") or []),
        "age_rating": str(item.get("contentAdvisoryRating") or ""),
        "price": str(item.get("formattedPrice") or ""),
        "rating": rating,
        "rating_count": rating_count,
        "rating_per_day": rating_per_day,
        "released_on": rel_date.isoformat() if rel_date else None,
        "updated_on": upd_date.isoformat() if upd_date else None,
        "age_days": age_days,
        "days_since_update": days_since_update,
        "activity_status": activity_status,
        "version": str(item.get("version") or ""),
        "is_newcomer": is_newcomer,
        "description_head": desc[:400],
        "rss_hits": [],
    }


def matches_must_tokens(app: dict[str, Any], must_tokens: list[str]) -> bool:
    if not must_tokens:
        return True
    haystack = f"{app.get('name', '')} {app.get('description_head', '')}".lower()
    return any(tok in haystack for tok in must_tokens)


def fetch_itunes_search(
    query: str,
    country: str,
    *,
    limit: int = 15,
    timeout: int = 12,
) -> tuple[list[dict[str, Any]], str | None]:
    url = (
        f"https://itunes.apple.com/search?term={urllib.parse.quote(query)}"
        f"&country={country.lower()}&entity=software&limit={max(1, min(50, limit))}"
    )
    data, err = fetch_json(url, timeout=timeout)
    if err or not data:
        return [], err or "empty response"
    return list(data.get("results") or []), None


def fetch_itunes_lookup(
    app_id: str,
    country: str = "US",
    *,
    timeout: int = 12,
) -> tuple[dict[str, Any] | None, str | None]:
    url = f"https://itunes.apple.com/lookup?id={urllib.parse.quote(app_id)}&country={country.lower()}"
    data, err = fetch_json(url, timeout=timeout)
    if err or not data:
        return None, err or "empty response"
    results = data.get("results") or []
    return (results[0] if results else None), None


def fetch_apple_rss(
    country: str,
    chart: str,
    limit: int,
    *,
    timeout: int = 12,
) -> dict[str, Any]:
    url = f"https://rss.marketingtools.apple.com/api/v2/{country.lower()}/apps/{chart}/{limit}/apps.json"
    data, err = fetch_json(url, timeout=timeout)
    if err or not data:
        return {"country": country, "chart": chart, "limit": limit, "error": err or "empty", "entries": []}
    feed = data.get("feed") or {}
    entries = []
    for rank, row in enumerate(feed.get("results") or [], 1):
        entries.append({
            "rank": rank,
            "app_id": str(row.get("id") or ""),
            "name": str(row.get("name") or ""),
            "artist": str(row.get("artistName") or ""),
        })
    return {
        "country": country,
        "chart": chart,
        "limit": limit,
        "updated": feed.get("updated"),
        "error": None,
        "entries": entries,
    }


def run_probe(
    *,
    queries: list[tuple[str, str]],
    app_ids: list[str],
    rss_specs: list[tuple[str, str, int]],
    must_tokens: list[str],
    top_n: int = 10,
    own_app_id: str = "",
    country_default: str = "US",
    newcomer_months: int = 24,
    workers: int = 4,
    timeout: int = 12,
    as_of: date | None = None,
) -> dict[str, Any]:
    today = as_of or date.today()
    tokens = [t.strip().lower() for t in must_tokens if t.strip()]
    apps_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    filtered_out: list[dict[str, Any]] = []
    lock = Lock()

    def register_app(raw: dict[str, Any], country: str, *, bypass_filter: bool = False) -> tuple[dict[str, Any], bool]:
        norm = normalize_itunes_item(raw, country=country, as_of=today, newcomer_months=newcomer_months)
        kept = True if bypass_filter else matches_must_tokens(norm, tokens)
        key = (norm["country"], norm["app_id"])
        with lock:
            if kept:
                if key not in apps_by_key:
                    apps_by_key[key] = norm
            else:
                filtered_out.append({
                    "app_id": norm["app_id"],
                    "country": norm["country"],
                    "name": norm["name"],
                    "primary_genre": norm["primary_genre"],
                    "rating_count": norm["rating_count"],
                })
        return norm, kept

    def probe_query(spec: tuple[str, str]) -> dict[str, Any]:
        kw, cc = spec
        raw_items, err = fetch_itunes_search(kw, cc, limit=max(top_n * 2, 20), timeout=timeout)
        kept_entries: list[dict[str, Any]] = []
        own_rank: int | None = None
        dropped = 0
        for raw_rank, item in enumerate(raw_items, 1):
            tid = str(item.get("trackId") or "")
            if own_app_id and tid == own_app_id and own_rank is None:
                own_rank = raw_rank
            norm, kept = register_app(item, cc)
            if kept:
                if len(kept_entries) < top_n:
                    kept_entries.append({"search_rank": raw_rank, **norm})
            else:
                dropped += 1
        return {
            "query": kw,
            "country": cc,
            "error": err,
            "total_fetched": len(raw_items),
            "kept_count": len(raw_items) - dropped,
            "filtered_out_count": dropped,
            "own_rank": own_rank,
            "top": kept_entries,
        }

    query_results: list[dict[str, Any]] = []
    if queries:
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            query_results = list(pool.map(probe_query, queries))

    extra_ids = list(dict.fromkeys([a for a in app_ids if a] + ([own_app_id] if own_app_id else [])))
    lookup_errors: list[dict[str, str]] = []
    for aid in extra_ids:
        raw, err = fetch_itunes_lookup(aid, country=country_default, timeout=timeout)
        if err or not raw:
            lookup_errors.append({"app_id": aid, "error": err or "not found"})
        else:
            register_app(raw, country_default, bypass_filter=True)

    rss_results: list[dict[str, Any]] = []
    rss_index: dict[tuple[str, str], list[str]] = {}
    if rss_specs:
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            rss_results = list(pool.map(lambda s: fetch_apple_rss(s[0], s[1], s[2], timeout=timeout), rss_specs))
        for chart_res in rss_results:
            label = f"{chart_res['country']}:{chart_res['chart']}"
            for entry in chart_res.get("entries") or []:
                key = (chart_res["country"], entry["app_id"])
                rss_index.setdefault(key, []).append(f"{label} #{entry['rank']}")

    for key, app in apps_by_key.items():
        if key in rss_index:
            app["rss_hits"] = rss_index[key]

    all_apps = sorted(apps_by_key.values(), key=lambda a: a["rating_count"], reverse=True)
    newcomers = sorted(
        [a for a in all_apps if a["is_newcomer"]],
        key=lambda a: (a["rating_per_day"] is not None, a["rating_per_day"] or -1.0),
        reverse=True,
    )
    activity_summary = {
        "active": sum(1 for a in all_apps if a["activity_status"] == "active"),
        "slow": sum(1 for a in all_apps if a["activity_status"] == "slow"),
        "zombie": sum(1 for a in all_apps if a["activity_status"] == "zombie"),
    }

    return {
        "as_of": today.isoformat(),
        "newcomer_months": newcomer_months,
        "must_match": tokens,
        "own_app_id": own_app_id or None,
        "own_detail": apps_by_key.get((country_default.upper(), own_app_id)) if own_app_id else None,
        "queries": query_results,
        "rss_charts": rss_results,
        "activity_summary": activity_summary,
        "newcomers": newcomers,
        "all_apps": all_apps,
        "filtered_out_sample": filtered_out[:20],
        "lookup_errors": lookup_errors,
        "caveats": [
            "App Store 公开 API 不提供下载量或内购流水；rating_per_day 仅作评分增速代理指标，严禁等同于日下载量。",
            "公开搜索接口无法剥离 Apple Search Ads、Paid UA、病毒裂变或节日/硬件配套驱动成分。",
            "未覆盖 Google Play 与 Web-to-App 网页端订阅流水，必须与 Google Play 实测（category_demand_probe.py）交叉研判。",
        ],
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [f"# App Store (iOS) 市场情报公开代理实测（{report['as_of']}）", ""]
    act = report["activity_summary"]
    lines.append(
        f"- 去重保留应用：**{len(report['all_apps'])}** 款（活跃 `<=90d`: {act['active']} | "
        f"低频 `91-365d`: {act['slow']} | 僵尸 `>365d`: {act['zombie']}）"
    )
    if report["must_match"]:
        lines.append(f"- 意图过滤词：`{', '.join(report['must_match'])}`")
    lines.append("")

    if report.get("own_detail"):
        o = report["own_detail"]
        lines.extend([
            "## 自有应用基准",
            f"- `{o['app_id']}` | {o['name']} | {o['primary_genre']} ({o['age_rating']}) | "
            f"{o['rating']}★ ({o['rating_count']}) | 评分增速 {o['rating_per_day']}/天 | "
            f"状态 `{o['activity_status']}` | 上架 {o['released_on']} / 更新 {o['updated_on']}",
            "",
        ])

    if report["queries"]:
        lines.append("## 关键词搜索实测（按保留结果）")
        for q in report["queries"]:
            own_txt = f" | 自有排位: #{q['own_rank']}" if q.get("own_rank") else (
                " | 自有排位: 未命中" if report.get("own_app_id") else ""
            )
            lines.append(
                f"\n### `[{q['query']}]` ({q['country']}, fetched={q['total_fetched']}, "
                f"kept={q['kept_count']}, dropped={q['filtered_out_count']}{own_txt})"
            )
            if q.get("error"):
                lines.append(f"- ⚠️ 查询失败：`{q['error']}`")
                continue
            lines.append("| 搜排 | 应用名 | 开发者 | 主分类/年龄 | 评分(评数) | 评分增速 | 上架/更新 | 状态 | 定价 |")
            lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
            for a in q["top"]:
                rat = f"{a['rating']}★ ({a['rating_count']})" if a["rating"] is not None else f"— ({a['rating_count']})"
                vel = f"{a['rating_per_day']}/天" if a["rating_per_day"] is not None else "—"
                lines.append(
                    f"| #{a['search_rank']} | {a['name']} | {a['seller']} | {a['primary_genre']}/{a['age_rating']} | "
                    f"{rat} | {vel} | {a['released_on'] or '—'} / {a['updated_on'] or '—'} | "
                    f"`{a['activity_status']}` | {a['price']} |"
                )
        lines.append("")

    lines.append(f"## 近期新包汇总（近 {report['newcomer_months']} 个月上架，按评分增速降序）")
    if report["newcomers"]:
        lines.append("| App ID | 地区 | 应用名 | 主分类 | 上架日 | 更新日 | 状态 | 评分(评数) | 评分增速 | RSS 榜位 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for a in report["newcomers"][:15]:
            rat = f"{a['rating']}★ ({a['rating_count']})" if a["rating"] is not None else f"— ({a['rating_count']})"
            vel = f"{a['rating_per_day']}/天" if a["rating_per_day"] is not None else "—"
            rss_txt = ", ".join(a["rss_hits"]) if a["rss_hits"] else "—"
            lines.append(
                f"| `{a['app_id']}` | {a['country']} | {a['name']} | {a['primary_genre']} | "
                f"{a['released_on']} | {a['updated_on']} | `{a['activity_status']}` | {rat} | {vel} | {rss_txt} |"
            )
    else:
        lines.append("- 未命中近期上架新包。")

    lines.append("\n## 证据边界（必读）")
    for c in report["caveats"]:
        lines.append(f"- {c}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="App Store (iOS) market intelligence & proxy metrics probe.")
    parser.add_argument("--queries", default="", help="Comma-separated `keyword[:COUNTRY]` specs (e.g. 'sex dice:US,habit tracker:GB').")
    parser.add_argument("--app-ids", default="", help="Comma-separated Apple App IDs to inspect via Lookup API.")
    parser.add_argument("--rss", default="", help="Comma-separated `COUNTRY:CHART[:LIMIT]` specs (e.g. 'US:top-free:25,US:top-paid:25').")
    parser.add_argument("--must-match", default="", help="Comma-separated relevance filter tokens matched against title + description head.")
    parser.add_argument("--own-app-id", default="", help="Owned Apple App ID to benchmark.")
    parser.add_argument("--country", default="US", help="Default country for --app-ids / --own-app-id (default: US).")
    parser.add_argument("--top", type=int, default=10, help="Top N kept results per query (default: 10).")
    parser.add_argument("--newcomer-months", type=int, default=24, help="Newcomer window in months (default: 24).")
    parser.add_argument("--workers", type=int, default=4, help="Concurrent HTTP workers (default: 4).")
    parser.add_argument("--timeout", type=int, default=12, help="Per-request timeout seconds (default: 12).")
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of Markdown.")
    parser.add_argument("--out", default="", help="Optional output file path.")
    args = parser.parse_args(argv)

    queries = parse_query_specs(args.queries)
    app_ids = [a.strip() for a in args.app_ids.split(",") if a.strip()]
    rss_specs = parse_rss_specs(args.rss)
    must_tokens = [t.strip() for t in args.must_match.split(",") if t.strip()]
    if not queries and not app_ids and not rss_specs and not args.own_app_id:
        parser.error("Provide at least one of --queries, --app-ids, --rss, or --own-app-id.")

    report = run_probe(
        queries=queries,
        app_ids=app_ids,
        rss_specs=rss_specs,
        must_tokens=must_tokens,
        top_n=max(1, args.top),
        own_app_id=args.own_app_id.strip(),
        country_default=args.country.strip().upper() or "US",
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

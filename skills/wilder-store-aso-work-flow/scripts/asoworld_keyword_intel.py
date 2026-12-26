#!/usr/bin/env python3
"""
ASO World OpenAPI Keyword Intelligence CLI for `wilder-store-aso-work-flow`.

Project-agnostic read-only client covering three core organic ASO endpoints:
  - recommend : POST /Keyword/recommend (own app + Top-10 live Play SERP competitors + local copy gap diff)
  - rank      : POST /Keyword/rank      (multi-region real-time rank, hotness & 24h diff)
  - history   : POST /Keyword/rankHistory (30-day daily ranking trend for post-update attribution)

Zero single-project hardcoding; resolves token via env -> project config -> skill .asoworld.token -> ~/.config.
"""

from __future__ import annotations

import argparse
import html as html_lib
import importlib.util
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
ASOWORLD_BASE_URL = "https://asoworld.com/openApi"
SERP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )
}
SKILL_TOKEN_FILE = SKILL_ROOT / ".asoworld.token"
USER_TOKEN_FILE = Path.home() / ".config/wilder-aso/asoworld.token"


def _read_token_file(path: Path) -> str:
    if not path.is_file():
        return ""
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        val = line.strip()
        if val and not val.startswith("#"):
            return val
    return ""


def resolve_asoworld_token(
    env_var: str = "ASOWORLD_TOKEN",
    config_token: str = "",
    project_root: Path | None = None,
) -> str:
    """Resolve ASO World Bearer token safely without hardcoding secrets in source code."""
    for candidate in (
        os.environ.get(env_var, "").strip(),
        (config_token or "").strip(),
        _read_token_file(SKILL_TOKEN_FILE),
        _read_token_file(USER_TOKEN_FILE),
    ):
        if candidate:
            return candidate

    legacy_clients: list[Path] = []
    if project_root:
        legacy_clients.append(project_root / "tools/analytics/asoworld_client.py")
    for client_path in legacy_clients:
        if client_path.is_file():
            try:
                spec = importlib.util.spec_from_file_location("_legacy_asoworld", str(client_path))
                if spec and spec.loader:
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    tok = str(getattr(mod, "DEFAULT_TOKEN", "") or "").strip()
                    if tok:
                        return tok
            except Exception:
                pass
    return ""


def post_asoworld(
    endpoint: str,
    payload: dict[str, Any],
    token: str,
    timeout: int = 20,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    if not token:
        return {"status": "unconfigured", "message": "ASOWORLD_TOKEN not found"}
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "StoreDataAnalytics-Skill/2.1",
    }
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(
        f"{ASOWORLD_BASE_URL}{endpoint}",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {"status": "ok", "data": json.loads(resp.read().decode("utf-8"))}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def query_keyword_rank(
    token: str,
    app_id: str,
    region: str,
    words: list[str],
    platform: int = 1,
    lang: str | None = None,
) -> dict[str, Any]:
    clean_words = [w.strip() for w in words if w and w.strip()]
    if not clean_words:
        return {"status": "skipped", "keywords": {}}
    res = post_asoworld(
        "/Keyword/rank",
        {"region": region, "appId": app_id, "platform": platform, "lang": lang, "words": clean_words},
        token=token,
    )
    if res["status"] != "ok":
        return {"status": res["status"], "message": res.get("message", ""), "keywords": {}}
    return {"status": "ok", "region": region, "app_id": app_id, "keywords": res["data"].get("P", {})}


def query_keyword_history(
    token: str,
    app_id: str,
    region: str,
    keyword: str,
    platform: int = 1,
    lang: str | None = None,
    tz_offset: int = -480,
) -> dict[str, Any]:
    res = post_asoworld(
        "/Keyword/rankHistory",
        {"region": region, "appId": app_id, "platform": platform, "lang": lang, "keyword": keyword},
        token=token,
        extra_headers={"Timezone-Offset": str(tz_offset)},
    )
    if res["status"] != "ok":
        return {"status": res["status"], "keyword": keyword, "message": res.get("message", ""), "points": []}
    raw_points = res["data"].get("P") if isinstance(res["data"].get("P"), list) else []
    points = []
    for pt in raw_points:
        ts = pt.get("timestamp")
        iso = datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d") if isinstance(ts, (int, float)) else ""
        points.append({"date": iso, "timestamp": ts, "rank": pt.get("rank")})
    points.sort(key=lambda x: x["date"])
    return {"status": "ok", "region": region, "app_id": app_id, "keyword": keyword, "points": points}


def query_recommended_keywords(
    token: str,
    app_id: str,
    region: str,
    platform: int = 1,
    limit: int = 30,
) -> list[dict[str, Any]]:
    res = post_asoworld(
        "/Keyword/recommend",
        {"platform": platform, "appId": app_id, "region": region},
        token=token,
    )
    if res["status"] != "ok":
        return []
    items = res["data"].get("P") if isinstance(res["data"].get("P"), list) else []
    items.sort(key=lambda x: (x.get("hot") or 0, x.get("score") or 0), reverse=True)
    return items[:limit]


def fetch_play_top_competitors(
    query: str,
    gl: str,
    hl: str,
    top_n: int = 10,
    exclude_pkgs: set[str] | None = None,
    timeout: int = 15,
) -> list[dict[str, str]]:
    if not query:
        return []
    excluded = exclude_pkgs or set()
    url = f"https://play.google.com/store/search?q={urllib.parse.quote(query)}&c=apps&hl={hl}&gl={gl}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=SERP_HEADERS), timeout=timeout) as resp:
            content = resp.read().decode("utf-8", errors="ignore")
    except Exception:
        return []
    parts = content.split("/store/apps/details?id=")
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for part in parts[1:]:
        pkg = part.split('"')[0]
        if pkg in seen or "&" in pkg or pkg in excluded:
            continue
        seen.add(pkg)
        snippet = part[:4000]
        t = re.search(r'<span class="DdYX5">([^<]+)</span>', snippet)
        rt = re.search(r'<span class="w2kbF">([^<]+)</span>', snippet)
        out.append({
            "pkg": pkg,
            "title": html_lib.unescape(t.group(1)) if t else "",
            "rating": rt.group(1) if rt else "",
        })
        if len(out) >= top_n:
            break
    return out


def aggregate_competitor_gaps(
    competitor_recs: dict[str, list[dict[str, Any]]],
    copy_text: str = "",
    brand_blocklist: set[str] | None = None,
    max_rank: int = 20,
    top_k: int = 20,
) -> dict[str, list[dict[str, Any]]]:
    """Aggregate keywords across Top-N competitors, filter brand terms, and diff against listing copy."""
    blocked = {b.strip().lower() for b in (brand_blocklist or set()) if b.strip()}
    haystack = (copy_text or "").lower()
    stats: dict[str, dict[str, Any]] = defaultdict(lambda: {"pkgs": set(), "max_hot": -1, "best_rank": 999})

    for pkg, items in competitor_recs.items():
        for it in items:
            kw = (it.get("keyword") or "").strip().lower()
            if len(kw) < 2:
                continue
            if any(b in kw for b in blocked):
                continue
            st = stats[kw]
            st["pkgs"].add(pkg)
            hot = it.get("hot") if isinstance(it.get("hot"), (int, float)) else -1
            rk = it.get("rank") if isinstance(it.get("rank"), int) and it.get("rank") > 0 else 999
            if hot > st["max_hot"]:
                st["max_hot"] = hot
            if rk < st["best_rank"]:
                st["best_rank"] = rk

    ranked = sorted(
        stats.items(),
        key=lambda kv: (len(kv[1]["pkgs"]) >= 2, len(kv[1]["pkgs"]), kv[1]["max_hot"], -kv[1]["best_rank"]),
        reverse=True,
    )
    covered, missing = [], []
    for kw, st in ranked:
        if st["best_rank"] > max_rank and len(st["pkgs"]) < 2:
            continue
        entry = {
            "keyword": kw,
            "competitor_count": len(st["pkgs"]),
            "max_hot": st["max_hot"],
            "best_rank": st["best_rank"] if st["best_rank"] < 999 else None,
        }
        if haystack and kw in haystack:
            if len(covered) < top_k:
                covered.append(entry)
        else:
            if len(missing) < top_k:
                missing.append(entry)
    return {"covered": covered, "missing": missing}


def _read_locale_copy(metadata_dir: Path | None, locale: str) -> str:
    if not metadata_dir:
        return ""
    loc_dir = metadata_dir / locale
    if not loc_dir.is_dir():
        return ""
    chunks = []
    for fname in ("title.txt", "short_description.txt", "full_description.txt"):
        p = loc_dir / fname
        if p.is_file():
            chunks.append(p.read_text(encoding="utf-8", errors="ignore"))
    return " ".join(chunks)


def _cmd_recommend(args: argparse.Namespace, token: str) -> dict[str, Any]:
    exclude = {p.strip() for p in (args.exclude_pkgs or "").split(",") if p.strip()}
    if args.app_id:
        exclude.add(args.app_id)
    competitors = [p.strip() for p in (args.competitors or "").split(",") if p.strip()]
    serp_meta: list[dict[str, str]] = []
    if not competitors and args.query:
        serp_meta = fetch_play_top_competitors(
            query=args.query, gl=args.region, hl=args.hl or "en_US", top_n=args.top, exclude_pkgs=exclude
        )
        competitors = [c["pkg"] for c in serp_meta]

    comp_recs: dict[str, list[dict[str, Any]]] = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {
            ex.submit(query_recommended_keywords, token, pkg, args.region, args.platform, args.limit): pkg
            for pkg in competitors
        }
        for f in as_completed(futs):
            comp_recs[futs[f]] = f.result()

    own_recs = query_recommended_keywords(token, args.app_id, args.region, args.platform, args.limit) if args.app_id else []
    copy_txt = _read_locale_copy(Path(args.metadata_dir) if args.metadata_dir else None, args.locale or "")
    brands = {b.strip() for b in (args.brand_blocklist or "").split(",") if b.strip()}
    gaps = aggregate_competitor_gaps(comp_recs, copy_text=copy_txt, brand_blocklist=brands)
    return {
        "region": args.region,
        "locale": args.locale,
        "app_id": args.app_id,
        "query": args.query,
        "serp_competitors": serp_meta or [{"pkg": p} for p in competitors],
        "own_recommended": own_recs[:15],
        "competitor_gaps": gaps,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ASO World OpenAPI Keyword Intelligence CLI")
    parser.add_argument("--project-root", default="", help="Optional project root for legacy fallback")
    sub = parser.add_subparsers(dest="command", required=True)

    p_rec = sub.add_parser("recommend", help="Mine Top-N competitor & own recommended keywords (/Keyword/recommend)")
    p_rec.add_argument("--app-id", required=True)
    p_rec.add_argument("--region", required=True, help="ISO-2 region code, e.g. US, BR, DE")
    p_rec.add_argument("--query", default="", help="Live Play SERP seed query to discover Top-N competitors")
    p_rec.add_argument("--hl", default="en_US", help="Play Store hl language for SERP discovery")
    p_rec.add_argument("--top", type=int, default=10, help="Number of Top SERP competitors to mine")
    p_rec.add_argument("--competitors", default="", help="Optional comma-separated competitor package IDs")
    p_rec.add_argument("--exclude-pkgs", default="", help="Extra comma-separated own package IDs to exclude")
    p_rec.add_argument("--metadata-dir", default="", help="Fastlane metadata dir to diff missing keywords")
    p_rec.add_argument("--locale", default="", help="Locale subfolder under --metadata-dir")
    p_rec.add_argument("--brand-blocklist", default="", help="Comma-separated competitor brand terms to drop")
    p_rec.add_argument("--platform", type=int, default=1)
    p_rec.add_argument("--limit", type=int, default=25)
    p_rec.add_argument("--output", default="", help="Optional JSON output path")

    p_rank = sub.add_parser("rank", help="Query real-time rank and hotness (/Keyword/rank)")
    p_rank.add_argument("--app-id", required=True)
    p_rank.add_argument("--region", required=True)
    p_rank.add_argument("--words", required=True, help="Comma-separated keywords")
    p_rank.add_argument("--lang", default=None)
    p_rank.add_argument("--platform", type=int, default=1)
    p_rank.add_argument("--output", default="")

    p_hist = sub.add_parser("history", help="Query 30-day keyword ranking history (/Keyword/rankHistory)")
    p_hist.add_argument("--app-id", required=True)
    p_hist.add_argument("--region", required=True)
    p_hist.add_argument("--words", required=True, help="Comma-separated keywords")
    p_hist.add_argument("--lang", default=None)
    p_hist.add_argument("--platform", type=int, default=1)
    p_hist.add_argument("--output", default="")

    args = parser.parse_args(argv)
    proj = Path(args.project_root).resolve() if args.project_root else None
    token = resolve_asoworld_token(project_root=proj)
    if not token:
        print(json.dumps({"status": "unconfigured", "message": "Missing ASO World token"}))
        return 2

    if args.command == "recommend":
        result = _cmd_recommend(args, token)
    elif args.command == "rank":
        words = [w.strip() for w in args.words.split(",") if w.strip()]
        result = query_keyword_rank(token, args.app_id, args.region, words, platform=args.platform, lang=args.lang)
    else:
        words = [w.strip() for w in args.words.split(",") if w.strip()]
        result = {
            "region": args.region,
            "app_id": args.app_id,
            "histories": [query_keyword_history(token, args.app_id, args.region, w, platform=args.platform, lang=args.lang) for w in words],
        }

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

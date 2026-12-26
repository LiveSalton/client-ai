#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "google-api-python-client>=2.100.0",
#   "google-cloud-storage>=2.14.0",
#   "google-auth>=2.23.0",
# ]
# ///
"""
Project-agnostic store review collector, bilingual report renderer,
reply validator, gated publisher, and post-publish readback verifier
for `wilder-store-aso-work-flow`. Zero project hardcoding.
"""

from __future__ import annotations

import argparse
import base64
import csv
import io
import json
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from project_config import load_project_config, resolve_project_root  # noqa: E402

GOOGLE_PLAY_REPLY_LIMIT = 350


def _b64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _asc_jwt(cfg: dict, root: Path, cred_dir: Path) -> str:
    now = int(time.time())
    hdr = {"alg": "ES256", "kid": cfg["key_id"], "typ": "JWT"}
    pld = {"iss": cfg["issuer_id"], "iat": now - 30, "exp": now + 900, "aud": "appstoreconnect-v1"}
    msg = ".".join(_b64url(json.dumps(x, separators=(",", ":")).encode()) for x in (hdr, pld))
    key_raw = cfg.get("key_filepath") or ""
    candidates = []
    if key_raw:
        p = Path(key_raw).expanduser()
        candidates.append(p if p.is_absolute() else root / p)
        candidates.append(cred_dir / p.name)
    candidates.extend(sorted(cred_dir.glob("AuthKey_*.p8")))
    key_path = next((p for p in candidates if p.exists()), None)
    if not key_path:
        raise FileNotFoundError("App Store Connect .p8 private key not found")
    der = subprocess.run(
        ["openssl", "dgst", "-sha256", "-sign", str(key_path)],
        input=msg.encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
    ).stdout
    i = 2 if der[1] < 128 else 2 + (der[1] & 127)
    n = der[i + 1]
    r = der[i + 2:i + 2 + n].lstrip(b"\0")
    i += 2 + n
    n = der[i + 1]
    s = der[i + 2:i + 2 + n].lstrip(b"\0")
    return msg + "." + _b64url(r.rjust(32, b"\0") + s.rjust(32, b"\0"))


def _collect_gcs_reviews(pkg: str, bucket_name: str, key_path: Path, out: dict) -> int:
    from google.cloud import storage
    from google.oauth2 import service_account

    creds = service_account.Credentials.from_service_account_file(str(key_path))
    bucket = storage.Client(credentials=creds).bucket(bucket_name)
    blobs = sorted(b.name for b in bucket.list_blobs(prefix="reviews/") if pkg in b.name)
    rows = 0
    for name in blobs:
        data = bucket.blob(name).download_as_bytes()
        text = data.decode("utf-16") if data.startswith((b"\xff\xfe", b"\xfe\xff")) else data.decode("utf-8-sig")
        for idx, row in enumerate(csv.DictReader(io.StringIO(text))):
            rows += 1
            link = (row.get("Review Link") or "").strip()
            rid = link.split("reviewId=")[-1].split("&")[0] if "reviewId=" in link else ""
            created = (row.get("Review Submit Date and Time") or "").strip()
            updated = (row.get("Review Last Update Date and Time") or "").strip()
            key = rid or f"gcs:{name}:{idx}:{created}:{row.get('Device', '')}:{row.get('Star Rating', '')}"
            item = {
                "id": rid or key,
                "platform": "Android (Google Play)",
                "source": "GCS",
                "api_writable": False,
                "date": (created[:10] if created else (updated[:10] if updated else "unknown")),
                "created_at": created,
                "updated_at": updated,
                "rating": int(row.get("Star Rating") or 0),
                "language": (row.get("Reviewer Language") or "").strip(),
                "device": (row.get("Device") or "").strip(),
                "app_version": (row.get("App Version Name") or row.get("App Version Code") or "").strip(),
                "author": "",
                "title": (row.get("Review Title") or "").strip(),
                "text": (row.get("Review Text") or "").strip(),
                "existing_reply": (row.get("Developer Reply Text") or "").strip(),
                "existing_reply_at": (row.get("Developer Reply Date and Time") or "").strip(),
            }
            if key not in out or item["updated_at"] >= out[key]["updated_at"]:
                out[key] = item
    return rows


def _collect_play_api_reviews(pkg: str, key_path: Path, out: dict) -> int:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds = service_account.Credentials.from_service_account_file(
        str(key_path), scopes=["https://www.googleapis.com/auth/androidpublisher"]
    )
    svc = build("androidpublisher", "v3", credentials=creds)
    token, count = None, 0
    while True:
        req = svc.reviews().list(packageName=pkg, maxResults=100, token=token) if token else svc.reviews().list(packageName=pkg, maxResults=100)
        res = req.execute()
        for r in res.get("reviews", []):
            count += 1
            rid = r.get("reviewId", "")
            uc = next((c["userComment"] for c in r.get("comments", []) if "userComment" in c), {})
            dc = next((c["developerComment"] for c in r.get("comments", []) if "developerComment" in c), {})
            ts = int(uc.get("lastModified", {}).get("seconds", 0))
            iso = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ts else ""
            dts = int(dc.get("lastModified", {}).get("seconds", 0))
            diso = datetime.fromtimestamp(dts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if dts else ""
            prev = out.get(rid, {})
            out[rid] = {
                "id": rid,
                "platform": "Android (Google Play)",
                "source": "Play API + GCS" if rid in out else "Play API",
                "api_writable": True,
                "date": prev.get("date") or (iso[:10] if iso else "unknown"),
                "created_at": prev.get("created_at") or iso,
                "updated_at": iso or prev.get("updated_at", ""),
                "rating": int(uc.get("starRating") or prev.get("rating") or 0),
                "language": uc.get("reviewerLanguage") or prev.get("language", ""),
                "device": uc.get("device") or prev.get("device", ""),
                "app_version": uc.get("appVersionName") or prev.get("app_version", ""),
                "author": r.get("authorName") or prev.get("author", ""),
                "title": prev.get("title", ""),
                "text": (uc.get("text") or prev.get("text") or "").strip(),
                "existing_reply": (dc.get("text") or prev.get("existing_reply") or "").strip(),
                "existing_reply_at": diso or prev.get("existing_reply_at", ""),
            }
        token = res.get("tokenPagination", {}).get("nextPageToken")
        if not token:
            break
    return count


def _collect_asc_reviews(root: Path, asc_key_path: Path, bundle_prefix: str, app_id: str, out: dict) -> int:
    cfg = json.loads(asc_key_path.read_text(encoding="utf-8"))
    tok = _asc_jwt(cfg, root, asc_key_path.parent)
    headers = {"Authorization": f"Bearer {tok}"}
    apps = json.load(urlopen(Request("https://api.appstoreconnect.apple.com/v1/apps", headers=headers), timeout=20)).get("data", [])
    matched = [
        a for a in apps
        if (app_id and a["id"] == app_id)
        or (not app_id and bundle_prefix and a["attributes"]["bundleId"].startswith(bundle_prefix))
    ]
    if not matched and len(apps) == 1:
        matched = apps
    count = 0
    for app in matched:
        url = f"https://api.appstoreconnect.apple.com/v1/apps/{app['id']}/customerReviews?limit=200&include=response"
        while url:
            rres = json.load(urlopen(Request(url, headers=headers), timeout=20))
            rmap = {x["id"]: x["attributes"] for x in rres.get("included", []) if x.get("type") == "customerReviewResponses"}
            for rev in rres.get("data", []):
                count += 1
                attr = rev.get("attributes", {})
                rel = rev.get("relationships", {}).get("response", {}).get("data")
                rattr = rmap.get(rel["id"], {}) if rel else {}
                created = attr.get("createdDate", "")
                out[f"asc:{rev['id']}"] = {
                    "id": rev["id"],
                    "platform": "iOS/iPadOS (App Store)",
                    "source": "App Store Connect API",
                    "api_writable": True,
                    "asc_app_id": app["id"],
                    "date": created[:10] if created else "unknown",
                    "created_at": created,
                    "updated_at": created,
                    "rating": int(attr.get("rating") or 0),
                    "language": attr.get("territory") or "",
                    "device": "iOS/iPadOS",
                    "app_version": "",
                    "author": attr.get("reviewerNickname") or "",
                    "title": (attr.get("title") or "").strip(),
                    "text": (attr.get("body") or "").strip(),
                    "existing_reply": (rattr.get("responseBody") or "").strip(),
                    "existing_reply_at": rattr.get("lastModifiedDate") or "",
                }
            url = rres.get("links", {}).get("next")
    return count


def _normalize_replies(raw_map: dict) -> dict[str, dict[str, str]]:
    """Support both flat {id: str} and rich {id: {reply, reply_zh, user_text_zh}} JSON."""
    out: dict[str, dict[str, str]] = {}
    for rid, val in raw_map.items():
        if isinstance(val, str):
            out[rid] = {"reply": val.strip(), "reply_zh": "", "user_text_zh": ""}
        elif isinstance(val, dict):
            out[rid] = {
                "reply": str(val.get("reply") or "").strip(),
                "reply_zh": str(val.get("reply_zh") or "").strip(),
                "user_text_zh": str(val.get("user_text_zh") or "").strip(),
            }
    return out


def validate_replies(raw_items: list[dict], replies_map: dict[str, dict[str, str]]) -> list[str]:
    errors: list[str] = []
    for x in raw_items:
        if not (x.get("text") or x.get("title")):
            continue
        rid = x["id"]
        reply = (replies_map.get(rid, {}).get("reply") or "").strip()
        if not reply:
            errors.append(f"MISSING reply for {rid} ({x['platform']} {x['date']})")
            continue
        if "Android" in x["platform"] and len(reply) > GOOGLE_PLAY_REPLY_LIMIT:
            errors.append(f"OVER_LIMIT ({len(reply)}/{GOOGLE_PLAY_REPLY_LIMIT}) for {rid}")
    return errors


def render_comment_txt(project_name: str, items: list[dict], replies_map: dict[str, dict[str, str]], out_path: Path) -> None:
    text_items = [x for x in items if x.get("text") or x.get("title")]
    no_text = [x for x in items if not (x.get("text") or x.get("title"))]
    by_date: dict[str, list[dict]] = defaultdict(list)
    for x in items:
        by_date[x["date"]].append(x)
    sorted_dates = sorted(by_date.keys(), reverse=True)
    rc = Counter(x["rating"] for x in items)
    avg = sum(x["rating"] for x in items) / len(items) if items else 0.0
    writable_a = sum(1 for x in text_items if x["api_writable"] and "Android" in x["platform"])
    writable_i = sum(1 for x in text_items if x["api_writable"] and "iOS" in x["platform"])

    lines = [
        "=" * 78,
        f"{project_name} (Android Google Play + iOS/iPadOS App Store) 全量评价与 ASO 回复手册",
        "=" * 78,
        f"生成日期：{datetime.now().strftime('%Y-%m-%d')}",
        f"数据范围：{sorted_dates[-1] if sorted_dates else '-'} ~ {sorted_dates[0] if sorted_dates else '-'}（共 {len(sorted_dates)} 天）",
        f"总计记录：{len(items)} 条 | 带文字评论：{len(text_items)} 条 | 纯打星无文字：{len(no_text)} 条",
        f"星级分布：5★={rc[5]} | 4★={rc[4]} | 3★={rc[3]} | 2★={rc[2]} | 1★={rc[1]}（均分 {avg:.2f}★）",
        f"API 可直接推送更新：{writable_a + writable_i} 条（Google Play 近7天内 {writable_a} 条 + App Store {writable_i} 条）",
        "说明：非中文评论附【中文译文】与【重写回复（中文对照）】；Android 回复严格 <= 350 字符；纯打星无文字按天归档。",
        "",
    ]
    idx = 0
    for day in sorted_dates:
        day_items = sorted(by_date[day], key=lambda x: x["created_at"], reverse=True)
        day_text = [x for x in day_items if x.get("text") or x.get("title")]
        day_notext = [x for x in day_items if not (x.get("text") or x.get("title"))]
        day_avg = sum(x["rating"] for x in day_items) / len(day_items)
        dd = Counter(x["rating"] for x in day_items)
        dist_s = " ".join(f"{s}★×{dd[s]}" for s in (5, 4, 3, 2, 1) if dd[s])
        lines.extend([
            "=" * 78,
            f"📅 {day} | 共 {len(day_items)} 条（带文字 {len(day_text)} 条 / 纯打星 {len(day_notext)} 条）| 均分 {day_avg:.2f}★（{dist_s}）",
            "=" * 78,
        ])
        if day_text:
            lines.append("【带文字评论与重写回复】")
            for x in day_text:
                idx += 1
                entry = replies_map.get(x["id"], {})
                new_r = entry.get("reply", "")
                new_zh = entry.get("reply_zh", "")
                user_zh = entry.get("user_text_zh", "")
                lim = f"{len(new_r)}/{GOOGLE_PLAY_REPLY_LIMIT} 字符" if "Android" in x["platform"] else f"{len(new_r)} 字符"
                api_tag = "支持API推送" if x["api_writable"] else "超过7天/仅Play后台手动改"
                lines.append(
                    f"\n  [评论 #{idx}] {x['platform']} | {'★' * x['rating']}{'☆' * (5 - x['rating'])} ({x['rating']}★) "
                    f"| 语言={x['language'] or '-'} | 版本={x['app_version'] or '-'} | 设备={x['device'] or '-'} | {api_tag}"
                )
                lines.append(f"  - ID：{x['id']}")
                lines.append(f"  - 时间：{x['created_at']}")
                if x.get("title"):
                    lines.append(f"  - 标题：{x['title']}")
                lines.append(f"  - 用户评论（原文）：{x['text']}")
                if user_zh:
                    lines.append(f"  - 用户评论（中文）：{user_zh}")
                lines.append(f"  - 原始回复：{x['existing_reply'] if x['existing_reply'] else '（未回复）'}")
                lines.append(f"  - 重写回复（对应国家语言｜{lim}）：\n    {new_r}")
                if new_zh:
                    lines.append(f"  - 重写回复（中文对照）：\n    {new_zh}")
            lines.append("")
        if day_notext:
            lines.append(f"【纯打星无文字评分（{len(day_notext)} 条，Google Play 暂不支持开发者回复）】")
            for x in day_notext:
                t = x["created_at"][11:19] if len(x["created_at"]) >= 19 else x["created_at"]
                lines.append(
                    f"  - {t} UTC | {'★' * x['rating']}{'☆' * (5 - x['rating'])} ({x['rating']}★) "
                    f"| 语言={x['language'] or '-'} | 版本={x['app_version'] or '-'} | 设备={x['device'] or '-'}"
                )
            lines.append("")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Rendered {out_path} ({len(lines)} lines, {len(text_items)} text + {len(no_text)} star-only)")


def publish_replies(root: Path, pkg: str, play_key: Path | None, asc_key: Path | None, raw_items: list[dict], replies_map: dict[str, dict[str, str]]) -> tuple[int, int]:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    play_svc = None
    if play_key and play_key.exists():
        creds = service_account.Credentials.from_service_account_file(
            str(play_key), scopes=["https://www.googleapis.com/auth/androidpublisher"]
        )
        play_svc = build("androidpublisher", "v3", credentials=creds)

    asc_tok = ""
    if asc_key and asc_key.exists():
        asc_tok = _asc_jwt(json.loads(asc_key.read_text(encoding="utf-8")), root, asc_key.parent)

    ok, skipped = 0, 0
    for x in raw_items:
        if not (x.get("text") or x.get("title")) or not x.get("api_writable"):
            skipped += 1
            continue
        reply = (replies_map.get(x["id"], {}).get("reply") or "").strip()
        if not reply:
            skipped += 1
            continue
        if "Android" in x["platform"] and play_svc:
            play_svc.reviews().reply(packageName=pkg, reviewId=x["id"], body={"replyText": reply}).execute()
            ok += 1
        elif "iOS" in x["platform"] and asc_tok:
            # Apple POST /v1/customerReviewResponses acts as upsert (creates or replaces existing response)
            body = json.dumps({
                "data": {
                    "type": "customerReviewResponses",
                    "attributes": {"responseBody": reply},
                    "relationships": {"review": {"data": {"type": "customerReviews", "id": x["id"]}}},
                }
            }).encode("utf-8")
            req = Request(
                "https://api.appstoreconnect.apple.com/v1/customerReviewResponses",
                data=body,
                headers={"Authorization": f"Bearer {asc_tok}", "Content-Type": "application/json"},
                method="POST",
            )
            urlopen(req, timeout=20).read()
            ok += 1
        else:
            skipped += 1
    return ok, skipped


def verify_readback(root: Path, pkg: str, play_key: Path | None, asc_key: Path | None, asc_app_id: str, replies_map: dict[str, dict[str, str]]) -> int:
    live: dict[str, dict] = {}
    if play_key and play_key.exists():
        _collect_play_api_reviews(pkg, play_key, live)
    if asc_key and asc_key.exists():
        _collect_asc_reviews(root, asc_key, pkg, asc_app_id, live)
    writable = [x for x in live.values() if (x.get("text") or x.get("title")) and x.get("api_writable")]
    matched, diffs = 0, 0
    for x in sorted(writable, key=lambda i: (i["platform"], i["date"], i["id"])):
        exp = (replies_map.get(x["id"], {}).get("reply") or "").strip()
        if not exp:
            continue
        got = (x.get("existing_reply") or "").strip()
        if got == exp:
            matched += 1
            print(f"[OK] {x['platform']} | {x['date']} | {x['rating']}★ | {x['id']}")
        else:
            diffs += 1
            print(f"[DIFF] {x['platform']} | {x['date']} | {x['id']}", file=sys.stderr)
    print(f"Readback summary: {matched}/{matched + diffs} matched verbatim.")
    return 0 if diffs == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync, render, validate, publish, and readback-verify store reviews.")
    ap.add_argument("--project-root", default="")
    ap.add_argument("--config", default="")
    ap.add_argument("--target", default="")
    ap.add_argument("--asc-key", default="", help="Override App Store Connect API key JSON path")
    ap.add_argument("--asc-app-id", default="", help="Override App Store Connect app ID")
    ap.add_argument("--export-raw", default="", help="Write merged raw reviews JSON to this path")
    ap.add_argument("--raw-json", default="", help="Existing raw reviews JSON path")
    ap.add_argument("--replies-json", default="", help="Replies JSON ({id: str} or {id: {reply, reply_zh, user_text_zh}})")
    ap.add_argument("--render-txt", default="", help="Render bilingual daily report to this txt path (requires --replies-json)")
    ap.add_argument("--validate-replies", default="", help="Validate replies JSON (shorthand for --replies-json)")
    ap.add_argument("--publish", default="", help="Publish writable replies JSON (requires --confirm)")
    ap.add_argument("--verify-readback", default="", help="Independent read-only readback check against replies JSON")
    ap.add_argument("--no-readback", action="store_true", help="Skip automatic post-publish readback")
    ap.add_argument("--confirm", action="store_true", help="Explicit confirmation flag required for --publish")
    args = ap.parse_args()

    root = resolve_project_root(args.project_root)
    cfg = load_project_config(root, args.config or None)
    _, pkg = cfg.resolve_app_id(args.target)
    asc_key = Path(args.asc_key).expanduser() if args.asc_key else cfg.asc_key_path
    if asc_key and not asc_key.is_absolute():
        asc_key = root / asc_key
    asc_app_id = args.asc_app_id or cfg.asc_app_id

    if args.verify_readback and not (args.export_raw or args.render_txt or args.validate_replies or args.publish):
        rmap = _normalize_replies(json.loads(Path(args.verify_readback).read_text(encoding="utf-8")))
        return verify_readback(root, pkg, cfg.play_api_key_path, asc_key if (asc_key and asc_key.exists()) else None, asc_app_id, rmap)

    if args.raw_json and Path(args.raw_json).exists() and not args.export_raw:
        items = json.loads(Path(args.raw_json).read_text(encoding="utf-8"))
    else:
        merged: dict[str, dict] = {}
        gcs_n = _collect_gcs_reviews(pkg, cfg.gcs_bucket, cfg.analytics_key_path, merged) if (cfg.gcs_bucket and cfg.analytics_key_path and cfg.analytics_key_path.exists()) else 0
        play_n = _collect_play_api_reviews(pkg, cfg.play_api_key_path, merged) if (cfg.play_api_key_path and cfg.play_api_key_path.exists()) else 0
        asc_n = _collect_asc_reviews(root, asc_key, pkg, asc_app_id, merged) if (asc_key and asc_key.exists()) else 0
        items = sorted(merged.values(), key=lambda x: (x["date"], x["created_at"], x["id"]))
        text_n = sum(1 for x in items if x["text"] or x["title"])
        print(f"Synced {pkg}: gcs_rows={gcs_n}, play_api={play_n}, asc={asc_n} -> dedup_total={len(items)} (text={text_n}, star_only={len(items)-text_n})")
        if args.export_raw:
            out_p = Path(args.export_raw)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Exported raw reviews to {out_p}")

    reply_file = args.publish or args.validate_replies or args.replies_json
    rmap = _normalize_replies(json.loads(Path(reply_file).read_text(encoding="utf-8"))) if reply_file else {}
    if reply_file:
        errs = validate_replies(items, rmap)
        if errs:
            print("VALIDATION FAILED:", file=sys.stderr)
            for e in errs:
                print(f"  - {e}", file=sys.stderr)
            return 1
        print(f"Validation OK: all text reviews covered and Android replies <= {GOOGLE_PLAY_REPLY_LIMIT} chars.")

    if args.render_txt:
        if not rmap:
            print("--render-txt requires --replies-json or --validate-replies", file=sys.stderr)
            return 2
        render_comment_txt(cfg.project_name, items, rmap, Path(args.render_txt))

    if args.publish:
        if not args.confirm:
            print("Refusing to publish without --confirm (production store mutation safety gate).", file=sys.stderr)
            return 2
        ok, skipped = publish_replies(root, pkg, cfg.play_api_key_path, asc_key if (asc_key and asc_key.exists()) else None, items, rmap)
        print(f"Published {ok} replies (skipped {skipped} non-writable/empty).")
        if not args.no_readback:
            return verify_readback(root, pkg, cfg.play_api_key_path, asc_key if (asc_key and asc_key.exists()) else None, asc_app_id, rmap)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

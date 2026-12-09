#!/usr/bin/env python3
"""Query Google Play reviews (7-day API + optional GCS historical CSV) and reply safely."""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote as url_quote, urlparse

PUBLISHER_SCOPE = "https://www.googleapis.com/auth/androidpublisher"
STORAGE_RO_SCOPE = "https://www.googleapis.com/auth/devstorage.read_only"
PUBLISHER_BASE = "https://androidpublisher.googleapis.com/androidpublisher/v3"
STORAGE_BASE = "https://storage.googleapis.com"
MAX_REPLY_CHARS = 350
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)


def _require_deps() -> tuple[Any, Any, Any]:
    try:
        import requests
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account
    except ImportError as exc:
        raise SystemExit(
            "Missing dependency: install google-auth and requests (pip install google-auth requests)."
        ) from exc
    return requests, Request, service_account


def load_token(credentials_path: str | None, scopes: list[str]) -> str:
    _, Request, service_account = _require_deps()
    cred_file = credentials_path or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    if not cred_file:
        raise SystemExit("Provide --credentials or set GOOGLE_APPLICATION_CREDENTIALS.")
    path = Path(cred_file).expanduser().resolve()
    if not path.is_file():
        raise SystemExit(f"Credentials file not found: {path}")
    creds = service_account.Credentials.from_service_account_file(str(path), scopes=scopes)
    creds.refresh(Request())
    if not creds.token:
        raise SystemExit("Failed to obtain OAuth access token from service account.")
    return str(creds.token)


def request_with_retry(
    method: str,
    url: str,
    token: str,
    *,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    raw_bytes: bool = False,
) -> Any:
    requests, _, _ = _require_deps()
    headers = {"Authorization": f"Bearer {token}"}
    for attempt in range(5):
        try:
            resp = requests.request(
                method, url, headers=headers, params=params, json=json_body, timeout=30
            )
        except requests.RequestException as exc:
            if attempt == 4:
                raise SystemExit(f"Network error calling {url}: {exc}") from exc
            time.sleep(2**attempt)
            continue
        if resp.status_code in (429, 500, 502, 503, 504) and attempt < 4:
            time.sleep(2**attempt)
            continue
        if resp.status_code >= 400:
            raise SystemExit(f"HTTP {resp.status_code} from {url}: {resp.text[:500]}")
        return resp.content if raw_bytes else (resp.json() if resp.text else {})
    raise SystemExit(f"Exhausted retries calling {url}")


def fetch_api_reviews(package: str, token: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    page_token: str | None = None
    while True:
        params: dict[str, Any] = {"maxResults": 100}
        if page_token:
            params["token"] = page_token
        data = request_with_retry(
            "GET", f"{PUBLISHER_BASE}/applications/{package}/reviews", token, params=params
        )
        for item in data.get("reviews", []):
            comments = item.get("comments", [])
            user_c = next((c.get("userComment") for c in comments if "userComment" in c), {})
            dev_c = next((c.get("developerComment") for c in comments if "developerComment" in c), None)
            rows.append(
                {
                    "review_id": item.get("reviewId"),
                    "source": "api_7d",
                    "author": item.get("authorName"),
                    "language": user_c.get("reviewerLanguage"),
                    "star_rating": user_c.get("starRating"),
                    "text": user_c.get("text") or "",
                    "submitted_at": _epoch_from_ts(user_c.get("lastModified")),
                    "app_version": user_c.get("appVersionName"),
                    "replied": dev_c is not None,
                    "reply_text": dev_c.get("text") if dev_c else None,
                }
            )
        page_token = data.get("tokenPagination", {}).get("nextPageToken")
        if not page_token:
            break
    return rows


def _epoch_from_ts(ts: dict[str, Any] | None) -> str | None:
    if not ts or "seconds" not in ts:
        return None
    sec = int(ts["seconds"])
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(sec))


def decode_csv_bytes(raw: bytes) -> str:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")


def extract_review_id(link: str | None) -> str | None:
    if not link:
        return None
    qs = parse_qs(urlparse(link).query)
    ids = qs.get("reviewId")
    return ids[0] if ids else None


def fetch_gcs_reviews(package: str, bucket: str, token: str) -> tuple[list[dict[str, Any]], int]:
    prefix = f"reviews/reviews_{package}"
    listing = request_with_retry(
        "GET",
        f"{STORAGE_BASE}/storage/v1/b/{bucket}/o",
        token,
        params={"prefix": prefix},
    )
    items = sorted(listing.get("items", []), key=lambda x: x.get("name", ""))
    rows: list[dict[str, Any]] = []
    skipped_no_id = 0
    for obj in items:
        name = obj.get("name", "")
        if not name.endswith(".csv"):
            continue
        raw = request_with_retry(
            "GET",
            f"{STORAGE_BASE}/storage/v1/b/{bucket}/o/{url_quote(name, safe='')}",
            token,
            params={"alt": "media"},
            raw_bytes=True,
        )
        text = decode_csv_bytes(raw)
        reader = csv.DictReader(io.StringIO(text))
        for r in reader:
            rid = extract_review_id(r.get("Review Link"))
            if not rid:
                skipped_no_id += 1
                continue
            dev_reply = (r.get("Developer Reply Text") or "").strip()
            rating_raw = (r.get("Star Rating") or "").strip()
            rows.append(
                {
                    "review_id": rid,
                    "source": f"gcs:{Path(name).name}",
                    "author": None,
                    "language": r.get("Reviewer Language"),
                    "star_rating": int(rating_raw) if rating_raw.isdigit() else rating_raw,
                    "text": (r.get("Review Text") or "").strip(),
                    "submitted_at": r.get("Review Last Update Date and Time")
                    or r.get("Review Submit Date and Time"),
                    "app_version": r.get("App Version Name"),
                    "replied": bool(dev_reply),
                    "reply_text": dev_reply or None,
                }
            )
    return rows, skipped_no_id


def merge_reviews(api_rows: list[dict[str, Any]], gcs_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for row in gcs_rows:
        rid = row.get("review_id")
        if rid:
            merged[rid] = row
    for row in api_rows:
        rid = row.get("review_id")
        if rid:
            # 7-day API reflects freshest reply status (GCS CSV can lag behind same-day replies).
            merged[rid] = row
    return sorted(merged.values(), key=lambda r: str(r.get("submitted_at") or ""), reverse=True)


def cmd_list(args: argparse.Namespace) -> int:
    scopes = [PUBLISHER_SCOPE] + ([STORAGE_RO_SCOPE] if args.gcs_bucket else [])
    token = load_token(args.credentials, scopes)
    api_rows = fetch_api_reviews(args.package, token)
    gcs_rows, gcs_skipped_no_id = (
        fetch_gcs_reviews(args.package, args.gcs_bucket, token) if args.gcs_bucket else ([], 0)
    )
    reviews = merge_reviews(api_rows, gcs_rows)
    if args.unreplied_only:
        reviews = [r for r in reviews if not r.get("replied")]
    if args.max_stars is not None:
        reviews = [
            r for r in reviews if isinstance(r.get("star_rating"), int) and r["star_rating"] <= args.max_stars
        ]
    out = {
        "package": args.package,
        "api_7d_count": len(api_rows),
        "gcs_csv_count": len(gcs_rows),
        "gcs_star_only_skipped": gcs_skipped_no_id,
        "total_returned": len(reviews),
        "reviews": reviews,
    }
    rendered = json.dumps(out, ensure_ascii=False, indent=2)
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


def _validate_reply_text(raw_text: str, *, allow_email: bool, allow_link: bool) -> str:
    text = raw_text.strip()
    if not text:
        raise SystemExit("Reply text must not be empty.")
    if len(text) > MAX_REPLY_CHARS:
        raise SystemExit(
            f"Reply text exceeds Google Play {MAX_REPLY_CHARS}-char limit ({len(text)} chars)."
        )
    if not allow_email and EMAIL_RE.search(text):
        raise SystemExit(
            "Reply text contains an email address; remove it or pass --allow-email if explicitly authorized."
        )
    if not allow_link and URL_RE.search(text):
        raise SystemExit(
            "Reply text contains an external URL; remove it or pass --allow-link if explicitly authorized."
        )
    return text


def _load_reply_targets(args: argparse.Namespace) -> list[tuple[str, str]]:
    if args.batch_file:
        batch_path = Path(args.batch_file)
        if not batch_path.is_file():
            raise SystemExit(f"Batch file not found: {batch_path}")
        payload = json.loads(batch_path.read_text(encoding="utf-8"))
        if not isinstance(payload, list) or not payload:
            raise SystemExit("Batch file must contain a non-empty JSON array.")
        targets: list[tuple[str, str]] = []
        for idx, item in enumerate(payload, 1):
            if not isinstance(item, dict):
                raise SystemExit(f"Batch item #{idx} must be a JSON object.")
            rid = str(item.get("review_id") or item.get("reviewId") or "").strip()
            txt = str(item.get("reply") or item.get("text") or "")
            if not rid:
                raise SystemExit(f"Batch item #{idx} missing review_id.")
            targets.append(
                (rid, _validate_reply_text(txt, allow_email=args.allow_email, allow_link=args.allow_link))
            )
        return targets

    if not args.review_id or args.text is None:
        raise SystemExit("Provide (--review-id and --text) or --batch-file.")
    return [
        (
            args.review_id.strip(),
            _validate_reply_text(args.text, allow_email=args.allow_email, allow_link=args.allow_link),
        )
    ]


def _verify_single_review(package: str, review_id: str, expected_text: str, token: str) -> dict[str, Any]:
    """Use single-review GET because reviews.list has short-lived cache lag after :reply."""
    data = request_with_retry("GET", f"{PUBLISHER_BASE}/applications/{package}/reviews/{review_id}", token)
    dev_c = next((c.get("developerComment") for c in data.get("comments", []) if "developerComment" in c), None)
    actual_text = (dev_c.get("text") or "").strip() if dev_c else None
    return {
        "matched": actual_text == expected_text,
        "last_modified": _epoch_from_ts(dev_c.get("lastModified")) if dev_c else None,
        "text": actual_text,
    }


def cmd_reply(args: argparse.Namespace) -> int:
    targets = _load_reply_targets(args)
    items: list[dict[str, Any]] = [
        {
            "review_id": rid,
            "length": len(text),
            "limit": MAX_REPLY_CHARS,
            "reply_text": text,
        }
        for rid, text in targets
    ]
    if not args.confirm:
        out: dict[str, Any] = {
            "mode": "dry_run",
            "package": args.package,
            "count": len(items),
            **(items[0] if len(items) == 1 else {"items": items}),
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    token = load_token(args.credentials, [PUBLISHER_SCOPE])
    published: list[dict[str, Any]] = []
    for item in items:
        rid = item["review_id"]
        text = item["reply_text"]
        resp = request_with_retry(
            "POST",
            f"{PUBLISHER_BASE}/applications/{args.package}/reviews/{rid}:reply",
            token,
            json_body={"replyText": text},
        )
        entry = {**item, "result": resp}
        if not args.skip_verify:
            entry["verified_reply"] = _verify_single_review(args.package, rid, text, token)
        published.append(entry)

    out = {
        "mode": "publish",
        "package": args.package,
        "count": len(published),
        **(published[0] if len(published) == 1 else {"items": published}),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="List and reply to Google Play reviews safely.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List recent (7-day API) and optional GCS historical reviews.")
    p_list.add_argument("--package", required=True, help="Android applicationId.")
    p_list.add_argument("--credentials", help="Path to Google Play service-account JSON.")
    p_list.add_argument("--gcs-bucket", help="Optional Play GCS bucket (e.g. pubsite_prod_...).")
    p_list.add_argument("--unreplied-only", action="store_true", help="Filter to reviews without reply.")
    p_list.add_argument("--max-stars", type=int, help="Filter to star_rating <= N (e.g. 3).")
    p_list.add_argument("--output", help="Optional path to save JSON result.")
    p_list.set_defaults(func=cmd_list)

    p_reply = sub.add_parser("reply", help="Validate, dry-run, or publish review replies.")
    p_reply.add_argument("--package", required=True, help="Android applicationId.")
    p_reply.add_argument("--credentials", help="Path to Google Play service-account JSON.")
    p_reply.add_argument("--review-id", help="Target Google Play reviewId.")
    p_reply.add_argument("--text", help="Developer reply text (<= 350 chars).")
    p_reply.add_argument("--batch-file", help="JSON array file of {review_id, reply/text} entries.")
    p_reply.add_argument("--allow-email", action="store_true", help="Allow email address in reply text.")
    p_reply.add_argument("--allow-link", action="store_true", help="Allow external URL in reply text.")
    p_reply.add_argument("--skip-verify", action="store_true", help="Skip single-GET readback after publish.")
    p_reply.add_argument("--confirm", action="store_true", help="Actually POST :reply (default is dry-run).")
    p_reply.set_defaults(func=cmd_reply)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())

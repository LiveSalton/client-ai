#!/usr/bin/env python3
"""Read-only Apple App Store order and refund query utility.

Supports:
  - --mode sales         : App Store Connect API /v1/salesReports (SALES/SUMMARY & SUBSCRIPTION_EVENT)
  - --mode lookup        : App Store Server API (orderId lookup, refund/lookup, transaction history)
  - --mode notifications : App Store Server API /inApps/v1/notifications/history

Uses Python standard library + /usr/bin/openssl only. Never prints private key material.
"""

from __future__ import annotations

import argparse
import base64
import csv
import gzip
import io
import json
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ASC_BASE = "https://api.appstoreconnect.apple.com"
SERVER_PROD = "https://api.storekit.apple.com"
SERVER_SANDBOX = "https://api.storekit-sandbox.itunes.apple.com"

REVOCATION_REASON_LABELS = {
    0: "other_reason",
    1: "app_issue",
}


def b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64url_decode(segment: str) -> bytes:
    pad = "=" * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode(segment + pad)


def der_to_raw_ecdsa(der: bytes, coord_len: int = 32) -> bytes:
    if len(der) < 8 or der[0] != 0x30:
        raise ValueError("Invalid DER ECDSA signature header")
    idx = 2 if der[1] < 0x80 else 2 + (der[1] & 0x7F)
    if der[idx] != 0x02:
        raise ValueError("Invalid DER ECDSA r-integer marker")
    r_len = der[idx + 1]
    r_bytes = der[idx + 2 : idx + 2 + r_len].lstrip(b"\x00")
    idx = idx + 2 + r_len
    if der[idx] != 0x02:
        raise ValueError("Invalid DER ECDSA s-integer marker")
    s_len = der[idx + 1]
    s_bytes = der[idx + 2 : idx + 2 + s_len].lstrip(b"\x00")
    return r_bytes.rjust(coord_len, b"\x00") + s_bytes.rjust(coord_len, b"\x00")


def resolve_key_path(key_filepath: str, config_path: Path) -> Path:
    p = Path(key_filepath).expanduser()
    if p.is_absolute():
        return p
    by_cfg = (config_path.parent / p).resolve()
    if by_cfg.is_file():
        return by_cfg
    return p.resolve()


def make_es256_jwt(key_id: str, issuer_id: str, key_path: Path, bundle_id: str | None = None) -> str:
    if not key_path.is_file():
        raise FileNotFoundError(f"Key file not found: {key_path.name}")
    now = int(time.time())
    header = {"alg": "ES256", "kid": key_id, "typ": "JWT"}
    payload: dict[str, Any] = {
        "iss": issuer_id,
        "iat": now - 30,
        "exp": now + 900,
        "aud": "appstoreconnect-v1",
    }
    if bundle_id:
        payload["bid"] = bundle_id
    signing_input = (
        f"{b64url_encode(json.dumps(header, separators=(',', ':')).encode())}."
        f"{b64url_encode(json.dumps(payload, separators=(',', ':')).encode())}"
    )
    with tempfile.NamedTemporaryFile("wb", delete=True) as tmp:
        tmp.write(signing_input.encode("ascii"))
        tmp.flush()
        der_sig = subprocess.check_output(
            ["/usr/bin/openssl", "dgst", "-sha256", "-sign", str(key_path), tmp.name],
            stderr=subprocess.PIPE,
        )
    return f"{signing_input}.{b64url_encode(der_to_raw_ecdsa(der_sig))}"


def decode_jws_payload_unverified(jws: str) -> dict[str, Any]:
    """Decode middle payload segment of a JWS string for read-only inspection only."""
    parts = jws.split(".")
    if len(parts) != 3:
        return {"decode_error": "invalid_jws_format"}
    try:
        return json.loads(b64url_decode(parts[1]).decode("utf-8"))
    except Exception as exc:
        return {"decode_error": type(exc).__name__}


def ms_to_iso(ms: Any) -> str | None:
    if not isinstance(ms, (int, float)) or ms <= 0:
        return None
    return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).isoformat()


def summarize_transaction(jws: str) -> dict[str, Any]:
    p = decode_jws_payload_unverified(jws)
    if "decode_error" in p:
        return p
    rev_reason = p.get("revocationReason")
    return {
        "transactionId": p.get("transactionId"),
        "originalTransactionId": p.get("originalTransactionId"),
        "productId": p.get("productId"),
        "type": p.get("type"),
        "environment": p.get("environment"),
        "storefront": p.get("storefront"),
        "currency": p.get("currency"),
        "price_milliunits": p.get("price"),
        "purchaseDate": ms_to_iso(p.get("purchaseDate")),
        "expiresDate": ms_to_iso(p.get("expiresDate")),
        "revocationDate": ms_to_iso(p.get("revocationDate")),
        "revocationReason": rev_reason,
        "revocationReasonLabel": REVOCATION_REASON_LABELS.get(rev_reason) if rev_reason is not None else None,
        "jws_chain_verified": False,
    }


def load_json_config(path_str: str | None, required_keys: list[str]) -> tuple[dict[str, Any] | None, Path | None, str | None]:
    if not path_str:
        return None, None, "config path not provided"
    p = Path(path_str).expanduser()
    if not p.is_file():
        return None, p, f"config file not found: {p.name}"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        return None, p, f"invalid JSON config: {type(exc).__name__}"
    missing = [k for k in required_keys if not data.get(k)]
    if missing:
        return None, p, f"missing required keys: {missing}"
    return data, p, None


def http_request(
    url: str,
    token: str,
    method: str = "GET",
    body: dict[str, Any] | None = None,
    accept: str = "application/json",
) -> tuple[int, bytes]:
    raw_body = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=raw_body, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", accept)
    if raw_body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


def run_sales_mode(args: argparse.Namespace) -> int:
    cfg, cfg_path, err = load_json_config(args.asc_config, ["key_id", "issuer_id", "key_filepath"])
    if err or cfg is None or cfg_path is None:
        print(json.dumps({"status": "unconfigured", "mode": "sales", "error": err}, ensure_ascii=False, indent=2))
        return 2
    vendor = args.vendor_number or str(cfg.get("vendor_number") or "").strip()
    if not vendor:
        print(json.dumps({"status": "missing_input", "mode": "sales", "error": "vendor_number is required (--vendor-number or config.vendor_number)"}, ensure_ascii=False, indent=2))
        return 2

    start_d = date.fromisoformat(args.start_date) if args.start_date else (date.today() - timedelta(days=7))
    end_d = date.fromisoformat(args.end_date) if args.end_date else (date.today() - timedelta(days=1))
    if end_d < start_d:
        print(json.dumps({"status": "invalid_input", "mode": "sales", "error": "end-date must be >= start-date"}, ensure_ascii=False, indent=2))
        return 2

    key_path = resolve_key_path(cfg["key_filepath"], cfg_path)
    if args.dry_run:
        print(json.dumps({
            "status": "dry_run_ok",
            "mode": "sales",
            "vendor_number": vendor,
            "date_range": [start_d.isoformat(), end_d.isoformat()],
            "key_exists": key_path.is_file(),
            "sku_prefix": args.sku_prefix or "",
        }, ensure_ascii=False, indent=2))
        return 0

    token = make_es256_jwt(cfg["key_id"], cfg["issuer_id"], key_path, bundle_id=None)
    sales_rows: list[dict[str, Any]] = []
    refund_rows: list[dict[str, Any]] = []
    sub_events: list[dict[str, Any]] = []
    missing_dates: list[str] = []
    errors: list[dict[str, Any]] = []

    cur = start_d
    while cur <= end_d:
        ds = cur.isoformat()
        qs = urllib.parse.urlencode({
            "filter[vendorNumber]": vendor,
            "filter[reportType]": "SALES",
            "filter[reportSubType]": "SUMMARY",
            "filter[frequency]": "DAILY",
            "filter[reportDate]": ds,
            "filter[version]": "1_0",
        })
        code, raw = http_request(f"{ASC_BASE}/v1/salesReports?{qs}", token, accept="application/a-gzip")
        if code == 404:
            missing_dates.append(ds)
        elif code == 200:
            text = gzip.decompress(raw).decode("utf-8", errors="replace")
            for r in csv.DictReader(io.StringIO(text), delimiter="\t"):
                sku = (r.get("SKU") or "").strip()
                parent = (r.get("Parent Identifier") or "").strip()
                if args.sku_prefix and not (sku.startswith(args.sku_prefix) or parent.startswith(args.sku_prefix)):
                    continue
                pti = (r.get("Product Type Identifier") or "").strip()
                if pti in ("1", "1F", "1T", "1-B", "7", "7F", "7T"):
                    continue
                units = int(r.get("Units", "0") or 0)
                item = {
                    "date": ds,
                    "sku": sku,
                    "pti": pti,
                    "units": units,
                    "country": (r.get("Country Code") or "").strip(),
                    "version": (r.get("Version") or "").strip(),
                    "customerCurrency": (r.get("Customer Currency") or "").strip(),
                    "customerPrice": (r.get("Customer Price") or "").strip(),
                    "proceedsCurrency": (r.get("Currency of Proceeds") or "").strip(),
                    "developerProceeds": (r.get("Developer Proceeds") or "").strip(),
                    "device": (r.get("Device") or "").strip(),
                }
                if units < 0:
                    refund_rows.append(item)
                elif not args.refunds_only:
                    sales_rows.append(item)
        else:
            errors.append({"date": ds, "http_status": code, "detail": raw.decode("utf-8", errors="replace")[:300]})

        if args.include_subscription_events:
            sqs = urllib.parse.urlencode({
                "filter[vendorNumber]": vendor,
                "filter[reportType]": "SUBSCRIPTION_EVENT",
                "filter[reportSubType]": "SUMMARY",
                "filter[frequency]": "DAILY",
                "filter[reportDate]": ds,
                "filter[version]": "1_3",
            })
            scode, sraw = http_request(f"{ASC_BASE}/v1/salesReports?{sqs}", token, accept="application/a-gzip")
            if scode == 200:
                stext = gzip.decompress(sraw).decode("utf-8", errors="replace")
                for r in csv.DictReader(io.StringIO(stext), delimiter="\t"):
                    sub_events.append({"date": ds, **{k: v for k, v in r.items() if v and v.strip()}})
        cur += timedelta(days=1)

    output = {
        "status": "ok" if not errors else "partial_error",
        "mode": "sales",
        "date_range": [start_d.isoformat(), end_d.isoformat()],
        "missing_dates_404": missing_dates,
        "refund_count": len(refund_rows),
        "sale_count": len(sales_rows),
        "refunds": refund_rows,
        "sales": sales_rows,
        "subscription_events": sub_events,
        "errors": errors,
        "note": "SALES/SUMMARY does not include transactionId or orderId; HTTP 404 means report not published yet or no activity.",
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


def fetch_paginated_signed_tx(base_url: str, endpoint: str, tx_id: str, token: str) -> dict[str, Any]:
    revision = ""
    seen: set[str] = set()
    txs: list[dict[str, Any]] = []
    for _ in range(50):
        url = f"{base_url}/inApps/v2/{endpoint}/{urllib.parse.quote(tx_id, safe='')}"
        if revision:
            url += "?" + urllib.parse.urlencode({"revision": revision})
        code, raw = http_request(url, token)
        if code != 200:
            return {"status": "error", "http_status": code, "detail": raw.decode("utf-8", errors="replace")[:300]}
        data = json.loads(raw.decode("utf-8"))
        for jws in data.get("signedTransactions", []):
            txs.append(summarize_transaction(jws))
        if not data.get("hasMore"):
            return {"status": "ok", "count": len(txs), "transactions": txs}
        revision = data.get("revision", "")
        if not revision or revision in seen:
            return {"status": "error", "detail": "invalid_pagination_revision"}
        seen.add(revision)
    return {"status": "error", "detail": "pagination_limit_exceeded"}


def run_lookup_mode(args: argparse.Namespace) -> int:
    cfg, cfg_path, err = load_json_config(args.server_config, ["key_id", "issuer_id", "key_filepath", "app_identifier"])
    if err or cfg is None or cfg_path is None:
        print(json.dumps({"status": "unconfigured", "mode": "lookup", "error": err}, ensure_ascii=False, indent=2))
        return 2

    tx_ids: list[str] = list(args.transaction_id or [])
    if args.transactions_file:
        tf = Path(args.transactions_file).expanduser()
        if not tf.is_file():
            print(json.dumps({"status": "missing_input", "mode": "lookup", "error": f"transactions file not found: {tf.name}"}, ensure_ascii=False, indent=2))
            return 2
        loaded = json.loads(tf.read_text(encoding="utf-8"))
        if not isinstance(loaded, list) or not all(isinstance(x, str) and x.isdigit() for x in loaded):
            print(json.dumps({"status": "invalid_input", "mode": "lookup", "error": "transactions file must be a JSON list of digit strings"}, ensure_ascii=False, indent=2))
            return 2
        tx_ids.extend(loaded)

    order_ids: list[str] = list(args.order_id or [])
    if not tx_ids and not order_ids:
        print(json.dumps({
            "status": "missing_input",
            "mode": "lookup",
            "error": "Provide at least one --order-id, --transaction-id, or non-empty --transactions-file; Apple Server API cannot enumerate all transactions.",
        }, ensure_ascii=False, indent=2))
        return 2

    key_path = resolve_key_path(cfg["key_filepath"], cfg_path)
    base_url = SERVER_SANDBOX if args.sandbox else SERVER_PROD
    if args.dry_run:
        print(json.dumps({
            "status": "dry_run_ok",
            "mode": "lookup",
            "environment": "sandbox" if args.sandbox else "production",
            "bundle_id": cfg["app_identifier"],
            "key_exists": key_path.is_file(),
            "order_ids_count": len(order_ids),
            "transaction_ids_count": len(dict.fromkeys(tx_ids)),
        }, ensure_ascii=False, indent=2))
        return 0

    token = make_es256_jwt(cfg["key_id"], cfg["issuer_id"], key_path, bundle_id=cfg["app_identifier"])
    order_results = []
    for oid in dict.fromkeys(order_ids):
        url = f"{base_url}/inApps/v1/lookups/{urllib.parse.quote(oid, safe='')}"
        code, raw = http_request(url, token)
        if code == 200:
            data = json.loads(raw.decode("utf-8"))
            order_results.append({
                "orderId": oid,
                "lookupStatus": data.get("status"),
                "transactions": [summarize_transaction(jws) for jws in data.get("signedTransactions", [])],
            })
        else:
            order_results.append({"orderId": oid, "status": "error", "http_status": code, "detail": raw.decode("utf-8", errors="replace")[:300]})

    tx_results = []
    for tid in dict.fromkeys(tx_ids):
        tx_results.append({
            "transactionId": tid,
            "refunds": fetch_paginated_signed_tx(base_url, "refund/lookup", tid, token),
            "history": fetch_paginated_signed_tx(base_url, "history", tid, token),
        })

    print(json.dumps({
        "status": "ok",
        "mode": "lookup",
        "environment": "sandbox" if args.sandbox else "production",
        "order_lookups": order_results,
        "transaction_lookups": tx_results,
    }, ensure_ascii=False, indent=2))
    return 0


def run_notifications_mode(args: argparse.Namespace) -> int:
    cfg, cfg_path, err = load_json_config(args.server_config, ["key_id", "issuer_id", "key_filepath", "app_identifier"])
    if err or cfg is None or cfg_path is None:
        print(json.dumps({"status": "unconfigured", "mode": "notifications", "error": err}, ensure_ascii=False, indent=2))
        return 2
    key_path = resolve_key_path(cfg["key_filepath"], cfg_path)
    base_url = SERVER_SANDBOX if args.sandbox else SERVER_PROD
    end_ms = int(time.time() * 1000)
    start_ms = end_ms - max(1, min(args.days, 180)) * 86400 * 1000

    if args.dry_run:
        print(json.dumps({
            "status": "dry_run_ok",
            "mode": "notifications",
            "environment": "sandbox" if args.sandbox else "production",
            "bundle_id": cfg["app_identifier"],
            "key_exists": key_path.is_file(),
            "days": args.days,
        }, ensure_ascii=False, indent=2))
        return 0

    token = make_es256_jwt(cfg["key_id"], cfg["issuer_id"], key_path, bundle_id=cfg["app_identifier"])
    payload: dict[str, Any] = {"startDate": start_ms, "endDate": end_ms}
    if args.notification_type:
        payload["notificationType"] = args.notification_type
    code, raw = http_request(f"{base_url}/inApps/v1/notifications/history", token, method="POST", body=payload)
    if code != 200:
        print(json.dumps({"status": "error", "mode": "notifications", "http_status": code, "detail": raw.decode("utf-8", errors="replace")[:300]}, ensure_ascii=False, indent=2))
        return 1

    data = json.loads(raw.decode("utf-8"))
    items = []
    for entry in data.get("notificationHistory", []):
        decoded = decode_jws_payload_unverified(entry.get("signedPayload", "")) if entry.get("signedPayload") else {}
        items.append({
            "notificationType": decoded.get("notificationType"),
            "subtype": decoded.get("subtype"),
            "signedDate": ms_to_iso(decoded.get("signedDate")),
            "sendAttemptsCount": len(entry.get("sendAttempts", [])),
        })
    print(json.dumps({
        "status": "ok",
        "mode": "notifications",
        "environment": "sandbox" if args.sandbox else "production",
        "count": len(items),
        "hasMore": bool(data.get("hasMore")),
        "notifications": items,
    }, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["sales", "lookup", "notifications"], required=True)
    parser.add_argument("--asc-config", help="Path to App Store Connect API JSON config")
    parser.add_argument("--server-config", help="Path to App Store Server API JSON config")
    parser.add_argument("--vendor-number", help="Apple Vendor Number for salesReports")
    parser.add_argument("--start-date", help="YYYY-MM-DD (default: 7 days ago)")
    parser.add_argument("--end-date", help="YYYY-MM-DD (default: yesterday)")
    parser.add_argument("--sku-prefix", help="Filter sales rows by SKU or Parent Identifier prefix")
    parser.add_argument("--refunds-only", action="store_true", help="Only return Units < 0 rows in sales mode")
    parser.add_argument("--include-subscription-events", action="store_true", help="Also fetch SUBSCRIPTION_EVENT/SUMMARY")
    parser.add_argument("--order-id", action="append", help="Apple customer Order ID (repeatable)")
    parser.add_argument("--transaction-id", action="append", help="Apple Transaction ID (repeatable)")
    parser.add_argument("--transactions-file", help="Path to JSON list of numeric transactionId strings")
    parser.add_argument("--days", type=int, default=30, help="Lookback days for notifications mode (1..180)")
    parser.add_argument("--notification-type", help="Optional filter, e.g. REFUND")
    parser.add_argument("--sandbox", action="store_true", help="Use App Store Server API sandbox host")
    parser.add_argument("--dry-run", action="store_true", help="Validate config/inputs without network calls")
    args = parser.parse_args()

    if args.mode == "sales":
        return run_sales_mode(args)
    if args.mode == "lookup":
        return run_lookup_mode(args)
    return run_notifications_mode(args)


if __name__ == "__main__":
    sys.exit(main())

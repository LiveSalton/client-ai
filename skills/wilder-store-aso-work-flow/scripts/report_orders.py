"""Read Play sales reports without persisting customer identifiers."""
from __future__ import annotations
import csv
import hashlib
import io
import zipfile
from datetime import datetime


def collect_play_sales(cfg, app_id, start_date, end_date):
    if not cfg.gcs_bucket or not cfg.analytics_key_path or not cfg.analytics_key_path.is_file():
        return {"status": "unconfigured"}
    try:
        from google.cloud import storage
        from google.oauth2 import service_account
        credentials = service_account.Credentials.from_service_account_file(
            str(cfg.analytics_key_path), scopes=["https://www.googleapis.com/auth/devstorage.read_only"])
        client = storage.Client(credentials=credentials, project=credentials.project_id)
        bucket = client.bucket(cfg.gcs_bucket)
        start, end = datetime.fromisoformat(start_date).date(), datetime.fromisoformat(end_date).date()
        month = start.replace(day=1)
        blobs = []
        while month <= end:
            blobs.extend(bucket.list_blobs(prefix=f"sales/salesreport_{month:%Y%m}"))
            month = month.replace(year=month.year + (month.month == 12), month=month.month % 12 + 1)
        if not blobs:
            return {"status": "unavailable", "start_date": start_date, "end_date": end_date}
        rows = []
        charged_ids = set()
        missing_order_ids = 0
        invalid_dates = 0
        latest = ""
        for blob in blobs:
            latest = max(latest, blob.updated.isoformat() if blob.updated else "")
            with zipfile.ZipFile(io.BytesIO(blob.download_as_bytes(timeout=30))) as archive:
                for name in archive.namelist():
                    if not name.lower().endswith(".csv"):
                        continue
                    raw = archive.read(name)
                    text = raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
                    for row in csv.DictReader(io.StringIO(text)):
                        if row.get("Package ID") != app_id:
                            continue
                        try:
                            charged_at = datetime.fromtimestamp(int(row["Order Charged Timestamp"])).astimezone()
                        except (ValueError, KeyError, OverflowError):
                            invalid_dates += 1
                            continue
                        if not (start <= charged_at.date() <= end):
                            continue
                        order_id = row.get("Order Number", "").strip()
                        if row.get("Financial Status") == "Charged":
                            if not order_id:
                                missing_order_ids += 1
                                continue
                            if order_id in charged_ids:
                                continue
                            charged_ids.add(order_id)
                        rows.append({"date": charged_at.date().isoformat(), "status": row.get("Financial Status", ""),
                                     "country": row.get("Country of Buyer", ""), "product": row.get("SKU ID", ""),
                                     "currency": row.get("Currency of Sale", ""), "amount": row.get("Charged Amount", ""),
                                     "order_ref": hashlib.sha256(order_id.encode()).hexdigest()[:16] if order_id else ""})
        return {"status": "partial" if invalid_dates or missing_order_ids else "ok", "start_date": start_date, "end_date": end_date, "updated_at": latest,
                "rows": rows, "missing_order_ids": missing_order_ids,
                "scope": "扣款订单按订单号去重。按原扣款日期筛选所载交易，非到账金额，退款发生日期和报表覆盖须另核。"}
    except Exception as exc:
        return {"status": "error", "message": type(exc).__name__}

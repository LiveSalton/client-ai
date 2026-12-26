"""Paginated read-only Google Play voided purchase lookup."""
from datetime import datetime, timedelta
from urllib.parse import urlencode, quote
import json
import hashlib
import urllib.request


def collect_scoped_voids(cfg, app_id, start_date, end_date):
    if not app_id or not cfg.play_api_key_path or not cfg.play_api_key_path.is_file():
        return {"status": "unconfigured"}
    try:
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account
        cred = service_account.Credentials.from_service_account_file(
            str(cfg.play_api_key_path), scopes=["https://www.googleapis.com/auth/androidpublisher"])
        cred.refresh(Request())
        base = "https://androidpublisher.googleapis.com/androidpublisher/v3/applications/" + quote(app_id, safe="") + "/purchases/voidedpurchases"
        page = ""
        seen = set()
        records = []
        unknown_dates = 0
        for _ in range(100):
            params = {"type": "1", "includeQuantityBasedPartialRefund": "true", "maxResults": "1000"}
            if page:
                params["token"] = page
            request = urllib.request.Request(base + "?" + urlencode(params), headers={"Authorization": "Bearer " + cred.token})
            with urllib.request.urlopen(request, timeout=30) as response:
                result = json.load(response)
            for item in result.get("voidedPurchases", []):
                ms = int(item.get("voidedTimeMillis", 0))
                date = datetime.fromtimestamp(ms / 1000).astimezone().date().isoformat() if ms else ""
                if not date:
                    unknown_dates += 1
                    continue
                if start_date <= date <= end_date:
                    order_id = item.get("orderId", "")
                    records.append({"date": date, "reason": item.get("voidedReason"), "source": item.get("voidedSource"),
                                    "quantity": item.get("voidedQuantity"),
                                    "order_ref": hashlib.sha256(order_id.encode()).hexdigest()[:16] if order_id else ""})
            page = result.get("tokenPagination", {}).get("nextPageToken", "")
            if not page:
                break
            if page in seen:
                raise ValueError("duplicate pagination token")
            seen.add(page)
        else:
            raise ValueError("pagination limit exceeded")
        by_date = {}
        for item in records:
            by_date[item["date"]] = by_date.get(item["date"], 0) + 1
        limited = datetime.fromisoformat(start_date).date() < (datetime.now().astimezone().date() - timedelta(days=29))
        return {"status": "partial" if limited or unknown_dates else "ok", "start_date": start_date, "end_date": end_date,
                "window_voided": len(records), "total_voided": len(records), "by_date": by_date,
                "by_package": {app_id: len(records)}, "records": records, "unknown_dates": unknown_dates,
                "scope": "近30天且按 API 可见时间过滤。部分退款按记录计算，实际到账另核。"}
    except Exception as exc:
        return {"status": "error", "message": type(exc).__name__}

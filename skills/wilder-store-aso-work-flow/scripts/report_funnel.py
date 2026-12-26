"""Read GA4 ordered funnels without exposing user identifiers."""
from __future__ import annotations


def collect_trial_funnels(cfg, ga4, view_event, claim_event):
    if not (view_event or claim_event):
        return {"status": "unconfigured", "funnels": {}}
    if ga4.get("status") != "ok":
        return {"status": "unavailable", "funnels": {}}
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    creds = service_account.Credentials.from_service_account_file(
        str(cfg.analytics_key_path), scopes=["https://www.googleapis.com/auth/analytics.readonly"])
    session = AuthorizedSession(creds)

    def event(name):
        return {"funnelEventFilter": {"eventName": name}}

    mapping = cfg.event_mapping
    success = mapping.get("purchase_success", "")
    if not success:
        return {"status": "unconfigured", "funnels": {}}
    result_dim, result_value = mapping.get("purchase_success_dim", ""), mapping.get("purchase_success_val", "")
    success_filter = event(success)
    if result_dim and result_value:
        success_filter = {"andGroup": {"expressions": [success_filter, {"funnelFieldFilter": {
            "fieldName": result_dim, "stringFilter": {"matchType": "EXACT", "value": result_value}}}]}}
    scope = {"filter": {"fieldName": "streamId", "stringFilter": {"matchType": "EXACT", "value": cfg.ga4_stream_id}}} if cfg.ga4_stream_id else None
    out = {}
    for label, first in (("view_to_success", view_event), ("claim_to_success", claim_event)):
        if not first:
            out[label] = {"status": "unconfigured"}
            continue
        payload = {"dateRanges": [{"startDate": ga4["start_date"], "endDate": ga4["end_date"]}],
                   "funnel": {"isOpenFunnel": False, "steps": [
                       {"name": first, "filterExpression": event(first)},
                       {"name": success, "filterExpression": success_filter}]}}
        if scope:
            payload["dimensionFilter"] = scope
        try:
            response = session.post("https://analyticsdata.googleapis.com/v1alpha/" + cfg.ga4_property_id + ":runFunnelReport", json=payload, timeout=30)
            response.raise_for_status()
            table = response.json()["funnelTable"]
            meta = table.get("metadata", {})
            if meta.get("subjectToThresholding") or meta.get("dataLossFromOtherRow") or meta.get("samplingMetadatas"):
                out[label] = {"status": "limited"}
                continue
            rows = table.get("rows", [])
            if len(rows) != 2:
                out[label] = {"status": "incomplete"}
                continue
            out[label] = {"status": "ok", "first_users": int(rows[0]["metricValues"][0]["value"]),
                          "success_users": int(rows[1]["metricValues"][0]["value"]), "event": first}
        except Exception as exc:
            out[label] = {"status": "error", "message": type(exc).__name__}
    return {"status": "ok" if any(x["status"] == "ok" for x in out.values()) else "error",
            "start_date": ga4["start_date"], "end_date": ga4["end_date"], "funnels": out}

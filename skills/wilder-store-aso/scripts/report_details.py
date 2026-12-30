"""Optional GA4 detail queries with independent failure states."""
from __future__ import annotations


def _registered_dimensions(client, property_id):
    try:
        from google.analytics.data_v1beta.types import GetMetadataRequest

        meta = client.get_metadata(request=GetMetadataRequest(name=f"{property_id}/metadata"))
        return {d.api_name for d in getattr(meta, "dimensions", []) if getattr(d, "api_name", "")}
    except Exception:
        return None


def _unique_dims(*items):
    seen, out = set(), []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def collect_details(cfg, ga4):
    if ga4.get("status") != "ok":
        return {"status": ga4.get("status", "unconfigured"), "queries": {}}
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.analytics.data_v1beta.types import DateRange, Dimension, Metric, Filter, FilterExpression, FilterExpressionList, RunReportRequest
    from google.oauth2 import service_account

    client = BetaAnalyticsDataClient(credentials=service_account.Credentials.from_service_account_file(str(cfg.analytics_key_path)))
    period = [DateRange(start_date=ga4["start_date"], end_date=ga4["end_date"])]
    scope = FilterExpression(filter=Filter(field_name="streamId", string_filter=Filter.StringFilter(value=cfg.ga4_stream_id))) if cfg.ga4_stream_id else None
    registered_dims = _registered_dimensions(client, cfg.ga4_property_id)

    def is_usable(dim_name):
        return bool(dim_name) and (registered_dims is None or dim_name in registered_dims)

    optional_keys = ("purchase_error_dim", "billing_stage_dim", "billing_code_dim", "billing_subcode_dim")
    configured_optional = [cfg.event_mapping.get(k, "") for k in optional_keys if cfg.event_mapping.get(k, "")]
    unregistered = [d for d in configured_optional if registered_dims is not None and d not in registered_dims]
    diag_dims = [cfg.event_mapping.get(k, "") for k in ("billing_stage_dim", "billing_code_dim", "billing_subcode_dim")]
    usable_diag_dims = [d for d in diag_dims if is_usable(d)]

    queries = {
        "metadata_dims": {
            "status": "ok" if registered_dims is not None else "unavailable",
            "registered": [d for d in configured_optional if d not in unregistered],
            "unregistered": unregistered,
            "all_registered": sorted(d for d in (registered_dims or set()) if d.startswith("customEvent:")),
            "rows": [],
        }
    }
    specs = {
        "daily_engagement": (["date"], ["activeUsers", "newUsers", "userEngagementDuration"]),
        "daily_returning": (["date", "newVsReturning"], ["activeUsers"]),
        "stream_daily_core": (["streamId", "streamName", "date"], ["activeUsers", "newUsers", "userEngagementDuration", "eventCount"]),
        "hot_features": (["streamName", "contentType", "contentId"], ["activeUsers", "eventCount"]),
        "hot_screens": (["streamName", "unifiedScreenName"], ["activeUsers", "screenPageViews"]),
        "countries": (["countryId", "country"], ["activeUsers", "newUsers"]),
        "devices": (["deviceCategory"], ["activeUsers"]),
        "models": (["deviceModel"], ["activeUsers"]),
        "systems": (["operatingSystemVersion"], ["activeUsers"]),
        "versions": (["appVersion"], ["activeUsers"]),
        "country_events": (["country", "eventName"], ["eventCount", "totalUsers"]),
    }
    dimension = cfg.event_mapping.get("purchase_success_dim", "")
    error_dim = cfg.event_mapping.get("purchase_error_dim", "")
    dispatch_ev = cfg.event_mapping.get("purchase_dispatch_event", "")
    diag_ev = cfg.event_mapping.get("billing_diagnostic_event", "")
    if dimension:
        specs["purchase_results"] = (["date", "eventName", dimension, "country"], ["eventCount", "totalUsers"])
        if error_dim:
            if registered_dims is not None and error_dim not in registered_dims:
                queries["purchase_errors"] = {"status": "unregistered", "missing_dimension": error_dim, "rows": []}
            else:
                specs["purchase_errors"] = (_unique_dims("date", "eventName", dimension, error_dim, *usable_diag_dims, "country"), ["eventCount", "totalUsers"])
    if dispatch_ev:
        dispatch_dims = _unique_dims("date", "eventName", dimension if is_usable(dimension) else "", error_dim if is_usable(error_dim) else "", *usable_diag_dims, "country")
        specs["purchase_dispatch"] = (dispatch_dims, ["eventCount", "totalUsers"])
    if diag_ev:
        diag_query_dims = _unique_dims("date", "eventName", error_dim if is_usable(error_dim) else "", *usable_diag_dims, "country")
        specs["billing_diagnostics"] = (diag_query_dims, ["eventCount", "totalUsers"])

    event_filters = {
        "purchase_results": cfg.event_mapping.get("purchase_success", ""),
        "purchase_errors": cfg.event_mapping.get("purchase_success", ""),
        "purchase_dispatch": dispatch_ev,
        "billing_diagnostics": diag_ev,
    }
    for name, (dimensions, metrics) in specs.items():
        try:
            query_filter = scope
            if name in event_filters:
                ev_name = event_filters[name]
                event_filter = FilterExpression(filter=Filter(field_name="eventName", string_filter=Filter.StringFilter(value=ev_name)))
                query_filter = FilterExpression(and_group=FilterExpressionList(expressions=[scope, event_filter])) if scope else event_filter
            elif name == "hot_features":
                event_filter = FilterExpression(filter=Filter(field_name="eventName", string_filter=Filter.StringFilter(value="select_content")))
                query_filter = FilterExpression(and_group=FilterExpressionList(expressions=[scope, event_filter])) if scope else event_filter
            elif name == "country_events":
                events = list(dict.fromkeys(cfg.event_mapping.get(k, "") for k in ("core_action", "paywall_impression", "purchase_cta", "purchase_start") if cfg.event_mapping.get(k)))
                if not events:
                    queries[name] = {"status": "unconfigured", "rows": []}
                    continue
                event_filter = FilterExpression(filter=Filter(field_name="eventName", in_list_filter=Filter.InListFilter(values=events)))
                query_filter = FilterExpression(and_group=FilterExpressionList(expressions=[scope, event_filter])) if scope else event_filter
            response = client.run_report(RunReportRequest(property=cfg.ga4_property_id, dimensions=[Dimension(name=x) for x in dimensions], metrics=[Metric(name=x) for x in metrics], date_ranges=period, dimension_filter=query_filter, limit=10000))
            meta = response.metadata
            limited = bool(getattr(meta, "subject_to_thresholding", False) or getattr(meta, "data_loss_from_other_row", False)
                           or getattr(meta, "sampling_metadatas", []))
            rows = []
            for row in response.rows:
                vals = {d: v.value for d, v in zip(dimensions, row.dimension_values)}
                if name in event_filters and vals.get("eventName") != event_filters[name]:
                    continue
                vals.update({m: float(v.value) if m == "userEngagementDuration" else int(v.value) for m, v in zip(metrics, row.metric_values)})
                rows.append(vals)
            status = "limited" if limited else ("ok" if response.row_count <= 10000 else "truncated")
            queries[name] = {"status": status, "rows": rows}
        except Exception as exc:
            queries[name] = {"status": "error", "message": str(exc)[:300], "rows": []}
    return {"status": "ok", "queries": queries}

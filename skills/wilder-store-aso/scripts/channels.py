"""Mandatory channel coverage and bounded, read-only provider requests."""
import json
import math
import os
import time
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from evidence import normalized, redact_credentials, sha256, utc_now, validate_context

CHANNELS = {
    "appbrain": ("P0", "https://www.appbrain.com/docs/api/cli", "https://www.appbrain.com/"),
    "apptweak": ("P1", "https://developers.apptweak.com/llms.txt", "https://app.apptweak.com/"),
    "asomobile": ("P1", "https://api.asomobile.net/", "https://asomobile.net/en/free-tools/"),
    "asobest": ("P2", "https://aso.best/docs/api", "https://aso.best/tools/keywords"),
    "google_trends": ("P2", "https://support.google.com/trends/", "https://trends.google.com/trends/explore"),
    "play_console": ("P0", "https://support.google.com/googleplay/android-developer/", "https://play.google.com/console/"),
    "google_play_search": ("P0", "https://play.google.com/store/apps", "https://play.google.com/store/search"),
    "appure": ("P3", "https://appure.io/tools", "https://appure.io/tools/aso-keyword-research"),
    "play_developer_api": ("PUBLISH_ONLY", "https://developers.google.com/android-publisher", None),
}
STATES = {"PLANNED", "DOCUMENTATION_CHECKED", "QUERY_SUCCEEDED", "QUERY_EMPTY", "QUERY_FAILED",
          "PENDING", "BLOCKED_AUTH", "BLOCKED_BUDGET", "BLOCKED_ACCESS", "UNSUPPORTED", "NOT_APPLICABLE"}


def plan(context, keywords):
    target = validate_context(context)
    words = list(dict.fromkeys(normalized(word) for word in keywords if normalized(word)))
    country, language = target["country"], target["language"]
    channels = []
    for key, (priority, docs, entry) in CHANNELS.items():
        urls = []
        if key == "google_play_search":
            urls = [entry + "?" + urlencode({"q": word, "c": "apps", "gl": country, "hl": language}) for word in words]
        elif key == "google_trends" and words:
            urls = [entry + "?" + urlencode({"geo": country, "date": "today 3-m", "q": ",".join(words[i:i+5])}) for i in range(0, len(words), 5)]
        elif key == "appbrain":
            urls = ["https://www.appbrain.com/search?" + urlencode({"q": word}) for word in words]
        channels.append({"provider": key, "priority": priority, "docs_url": docs, "entry_url": entry,
                         "query_urls": urls, "requested_keywords": words, "queries": [],
                         "status": "NOT_APPLICABLE" if key == "play_developer_api" else "PLANNED",
                         "reason": "Publishing API supplies no keyword research metrics" if key == "play_developer_api" else None})
    return {"schema_version": 2, "target": target, "created_at": utc_now(), "network_executed": False,
            "baseline_url": "https://play.google.com/store/apps/details?" + urlencode({"id": target["package_name"], "gl": country, "hl": language}),
            "channels": channels, "status": "QUERY_PLAN_ONLY" if words else "BASELINE_REQUIRED"}


def audit(document):
    validate_context({"target": document.get("target", {})})
    rows = document.get("channels", [])
    ids = [row["provider"] for row in rows]
    if len(ids) != len(set(ids)) or set(ids) != set(CHANNELS):
        raise ValueError("Coverage requires every registered channel exactly once")
    success, gaps = [], []
    for row in rows:
        state = row.get("status")
        if state not in STATES:
            raise ValueError("Unknown channel state: " + str(state))
        provider = row["provider"]
        if state == "NOT_APPLICABLE" and provider != "play_developer_api":
            raise ValueError("Research channels cannot be silently marked NOT_APPLICABLE")
        if provider == "play_developer_api" and state != "NOT_APPLICABLE":
            raise ValueError("Publishing API is not a research channel")
        if state in {"QUERY_SUCCEEDED", "QUERY_EMPTY"}:
            queries = row.get("queries", [])
            if not queries:
                raise ValueError("Successful/empty queries require actual query records")
            has_data = False
            for query in queries:
                stamp = datetime.fromisoformat(query["collected_at"].replace("Z", "+00:00"))
                if stamp.tzinfo is None or query.get("network_executed") is not True:
                    raise ValueError("Query must have timezone and actual network execution")
                if query.get("requested_context") != document["target"] or not query.get("query_url"):
                    raise ValueError("Query target or URL missing/different")
                if query.get("kind") != "keyword_data":
                    raise ValueError("Documentation access cannot count as keyword query success")
                artifact = Path(query["raw_ref"])
                if not artifact.is_file() or sha256(artifact) != query.get("raw_sha256"):
                    raise ValueError("Raw query evidence is missing or changed")
                has_data |= bool(query.get("returned_keywords") or query.get("returned_metrics"))
            if state == "QUERY_SUCCEEDED" and not has_data:
                raise ValueError("Query success requires actual keyword/metric results")
            if state == "QUERY_EMPTY" and has_data:
                raise ValueError("Nonempty result cannot be marked QUERY_EMPTY")
        if state == "QUERY_SUCCEEDED":
            success.append(provider)
        elif state != "NOT_APPLICABLE":
            gaps.append({"provider": provider, "status": state, "reason": row.get("reason")})
        if state.startswith("BLOCKED_") or state in {"QUERY_FAILED", "UNSUPPORTED", "NOT_APPLICABLE"}:
            if not row.get("reason"):
                raise ValueError("Blocked/failed/excluded channel requires a concrete reason")
    return {"coverage_record_complete": True, "research_complete": not gaps,
            "status": "ALL_CHANNELS_QUERIED" if not gaps else "PARTIAL_RESEARCH",
            "queried_successfully": success, "gaps": gaps,
            "note": "Coverage validation does not validate metric definitions, locale or keyword intent"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_json(url, headers, method="GET", body=None, timeout=30):
    payload = json.dumps(body).encode() if body is not None else None
    try:
        with build_opener(NoRedirect).open(Request(url, data=payload, headers=headers, method=method), timeout=timeout) as response:
            raw = response.read(5_000_001)
            if len(raw) > 5_000_000:
                raise ValueError("Provider response exceeds 5 MB")
            return json.loads(raw)
    except HTTPError as error:
        state = "BLOCKED_AUTH" if error.code in (401, 403) else "BLOCKED_BUDGET" if error.code == 402 else "QUERY_FAILED"
        return {"_request_status": state, "http_status": error.code}
    except (URLError, TimeoutError, OSError, json.JSONDecodeError):
        return {"_request_status": "QUERY_FAILED", "reason": "Network, timeout or response format error; credentials omitted"}


def collect(provider, operation, context, keywords, api_language, allowed, estimated_cost, max_cost, timeout, ticket=None):
    target = validate_context(context)
    if not 1 <= timeout <= 55:
        raise ValueError("timeout must be 1-55 seconds")
    result = {"provider": provider, "requested_context": target, "requested_keywords": keywords,
              "operation": operation, "collected_at": utc_now(), "network_executed": False,
              "observed_language": None, "metric_definitions_verified": False}
    env = {"apptweak": "APPTWEAK_KEY", "asomobile": "ASOMOBILE_TOKEN", "asobest": "ASOBEST_TOKEN"}[provider]
    token = os.environ.get(env)
    if not token:
        return {**result, "status": "BLOCKED_AUTH", "reason": env + " unavailable; check authorized browser/MCP alternatives"}
    if not allowed or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in (estimated_cost, max_cost)) or estimated_cost > max_cost:
        return {**result, "status": "BLOCKED_BUDGET", "reason": "Explicit metered authorization and verified per-call cost within budget required"}
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    body, method = None, "GET"
    country = target["country"]
    docs = CHANNELS[provider][1]
    if provider == "apptweak":
        if not api_language or len(api_language) != 2 or not api_language.isalpha():
            raise ValueError("AppTweak requires an explicitly verified two-letter --api-language")
        headers["x-apptweak-key"] = token
        query = {"device": "android", "country": country.lower(), "language": api_language.lower()}
        if operation == "metrics":
            if not 1 <= len(keywords) <= 10 or any("," in word for word in keywords):
                raise ValueError("AppTweak metrics requires 1-10 keywords without commas")
            if estimated_cost < 20 * len(keywords):
                raise ValueError("volume+difficulty cost estimate must cover current documented credits")
            path = "keywords/metrics/current.json"
            query.update(keywords=",".join(keywords), metrics="volume,difficulty")
        elif operation == "suggestions":
            path = "keywords/suggestions/app.json"
            query.update(apps=target["package_name"], limit=10)
            if estimated_cost < 10:
                raise ValueError("Suggestion cost estimate must cover up to ten results")
        else:
            raise ValueError("AppTweak adapter supports metrics/suggestions; other operations use discovered schema")
        url = "https://public-api.apptweak.com/api/public/store/" + path + "?" + urlencode(query)
    elif provider == "asomobile":
        headers["Authorization"] = "Bearer " + token
        base = "https://app.asomobile.net/asomobile-public-api/"
        query = {"platform": "ANDROID", "country": country}
        if operation == "keyword-check":
            if len(keywords) != 1:
                raise ValueError("ASOMobile keyword-check requires one keyword")
            query["keyword"] = keywords[0]
            path = "keyword-check/"
        elif operation == "suggestions":
            if not keywords:
                raise ValueError("ASOMobile suggestions requires keywords")
            body, method, path = {**query, "keywords": keywords}, "POST", "keyword-suggest"
        elif operation == "app-keywords":
            query["app_id"] = target["package_name"]
            path = "app-keywords/"
        else:
            raise ValueError("ASOMobile supports keyword-check/suggestions/app-keywords")
        result_url = base + path.rstrip("/") + "/result"
        url = result_url + "?" + urlencode({"ticket_id": ticket}) if ticket else base + path + ("?" + urlencode(query) if method == "GET" else "")
        if ticket:
            body, method = None, "GET"
    else:
        if operation != "play-keyword" or len(keywords) != 1:
            raise ValueError("aso.best adapter supports Google Play play-keyword only")
        headers["Authorization"] = "Bearer " + token
        url, method = "https://aso.best/api/v1/tools/play_keyword", "POST"
        body = {"phrase": keywords[0], "country": country, "app": target["package_name"]}
    started = time.monotonic()
    raw = request_json(url, headers, method, body, timeout)
    if provider == "asomobile" and not ticket and isinstance(raw, dict):
        data = raw.get("data")
        ticket = data.get("ticket_id") if isinstance(data, dict) else None
        if ticket and time.monotonic() - started < timeout - 1:
            remaining = max(1, timeout - (time.monotonic() - started))
            followup = result_url + "?" + urlencode({"ticket_id": ticket})
            raw = {"initial_response": raw, "result_response": request_json(followup, headers, timeout=remaining)}
            result["result_url"] = followup
    last = raw.get("result_response", raw) if isinstance(raw, dict) else raw
    error = last.get("_request_status") if isinstance(last, dict) else None
    if isinstance(last, dict) and last.get("error"):
        error = "QUERY_FAILED"
    if provider == "asomobile" and isinstance(last, dict) and not error:
        data = last.get("data")
        if last.get("code") in (102, 201, 202) or (isinstance(data, dict) and data.get("ticket_id")):
            error = "PENDING"
        elif isinstance(last.get("code"), int) and last["code"] >= 400:
            error = "QUERY_FAILED"
    return {**result, "network_executed": True, "query_url": url, "docs_url": docs,
            "estimated_cost": estimated_cost, "max_cost": max_cost, "ticket_id": ticket,
            "status": error or "RAW_SCHEMA_REVIEW_REQUIRED", "raw_response": redact_credentials(raw, (token,)),
            "note": "Raw response is not verified keyword success; inspect payload, locale, pending status and definitions before normalization"}

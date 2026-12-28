"""Evidence-gated ASO heuristics. Scores are ordering aids, not rank predictions."""
import math
from collections import defaultdict
from datetime import date, datetime
from evidence import normalized, seed_rows, validate_context, validate_network_evidence

TYPES = {"FIRST_PARTY", "ESTIMATED", "LIVE_SERP", "EXTERNAL_TREND"}
DEMAND_UNITS = {"searches_per_month", "volume_index", "traffic_index"}


def numeric(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def bounded(value):
    return numeric(value) and 0 <= value <= 100


def cohort(obs):
    return tuple(obs.get(key) for key in ("provider", "country", "language", "metric_date",
                                        "metric", "unit", "model_version"))


def percentile(value, values):
    if len(values) < 5 or not numeric(value) or value < 0:
        return None
    if value == 0:
        return 0.0
    return round(100 * (sum(v < value for v in values) + .5 * sum(v == value for v in values)) / len(values), 2)


def usable(obs, target, as_of, days):
    if obs.get("source_type") not in TYPES or obs.get("definition_verified") is not True:
        return False
    if not all(obs.get(key) for key in ("provider", "source_ref", "collected_at", "metric_date", "unit")):
        return False
    if obs.get("country") != target["country"] or obs.get("language") != target["language"]:
        return False
    try:
        metric_day = date.fromisoformat(obs["metric_date"])
        collected = datetime.fromisoformat(obs["collected_at"].replace("Z", "+00:00"))
        return (collected.tzinfo is not None and metric_day <= collected.date() <= as_of
                and 0 <= (as_of - metric_day).days <= days)
    except (ValueError, TypeError):
        return False


def target_subject(obs, target):
    subject = obs.get("subject", {})
    return subject.get("role") == "target" and subject.get("package_name") == target["package_name"]


def latest(observations, metric, predicate=lambda _: True):
    found = [obs for obs in observations if obs.get("metric") == metric and predicate(obs)]
    return max(found, key=lambda obs: (obs["metric_date"], obs["collected_at"]), default=None)


def valid_serp(obs):
    if obs.get("source_type") != "LIVE_SERP" or obs.get("unit") != "play_top10":
        return False
    entries = obs.get("value")
    if not isinstance(entries, list) or len(entries) < 10:
        return False
    top = entries[:10]
    return (all(isinstance(entry, dict) for entry in top)
            and [entry.get("rank") for entry in top] == list(range(1, 11))
            and all(isinstance(entry.get("package_name"), str) and entry["package_name"]
                    and numeric(entry.get("rank")) and int(entry["rank"]) == entry["rank"]
                    and isinstance(entry.get("intent_match"), bool) for entry in top)
            and len({entry["package_name"] for entry in top}) == 10)


def conflicts(observations):
    buckets = defaultdict(list)
    for obs in observations:
        if numeric(obs.get("value")):
            key = (obs.get("comparison_group") or obs.get("provider"), obs.get("metric"),
                   obs.get("metric_date"), obs.get("unit"), obs.get("model_version"),
                   obs.get("subject", {}).get("role"), obs.get("subject", {}).get("package_name"))
            buckets[key].append(obs["value"])
    for key, values in buckets.items():
        tolerance = 0 if key[1] == "rank" else max(abs(max(values)) * .25, .01)
        if max(values) - min(values) > tolerance:
            return True
    return False


def evaluate(document, context, as_of_text):
    target = validate_context(context)
    validate_network_evidence(document)
    if document.get("schema_version") != 1 or document.get("target") != target:
        raise ValueError("Evidence schema or target context differs from context")
    as_of = date.fromisoformat(as_of_text)
    policies = context.get("policy", {})
    rank_days = policies.get("rank_max_age_days", 7)
    metric_days = policies.get("metric_max_age_days", 30)
    sample_floor = policies.get("conversion_min_visitors", 100)
    merged = {row["normalized"]: row for row in seed_rows(context)}
    for source_row in document.get("keywords", []):
        key = normalized(source_row["keyword"])
        row = merged.setdefault(key, {"keyword": source_row["keyword"], "normalized": key,
                                     "feature": source_row.get("feature"),
                                     "cluster": source_row.get("cluster"), "evidence": []})
        row["evidence"].extend(source_row.get("evidence", []))
        if source_row.get("data_conflict"):
            row["data_conflict"] = True
    usable_by_key, cohorts = {}, defaultdict(list)
    for key, row in merged.items():
        usable_obs = [obs for obs in row["evidence"] if usable(obs, target, as_of,
                      rank_days if obs.get("metric") in {"rank", "serp", "autocomplete"} else metric_days)]
        usable_by_key[key] = usable_obs
        for obs in usable_obs:
            if (obs.get("metric") == "demand" and obs["source_type"] in {"ESTIMATED", "FIRST_PARTY"}
                    and obs.get("unit") in DEMAND_UNITS and numeric(obs.get("value")) and obs["value"] >= 0):
                # One keyword contributes once per cohort; duplicate observations do not inflate N.
                cohorts[cohort(obs)].append((key, obs["value"]))
    cohort_values = {key: list(dict(values).values()) for key, values in cohorts.items()}
    aliases = context.get("provider_aliases", {})
    results = []
    for key, row in merged.items():
        obs = usable_by_key[key]
        missing = []
        feature = row.get("feature") or {}
        feature_r = feature.get("score") if feature.get("basis") and bounded(feature.get("score")) else None
        serp = latest(obs, "serp", valid_serp)
        matches = sum(entry["intent_match"] for entry in serp["value"][:10]) if serp else None
        intent = "STRONG" if matches is not None and matches >= 5 else "MEDIUM" if matches is not None and matches >= 3 else "WEAK" if matches is not None else "UNVERIFIED"
        r = min(feature_r, 100 if matches >= 5 else 79 if matches >= 3 else 60) if feature_r is not None and matches is not None else None
        demand = latest(obs, "demand", lambda e: e["source_type"] in {"ESTIMATED", "FIRST_PARTY"}
                        and e.get("unit") in DEMAND_UNITS and numeric(e.get("value")) and e["value"] >= 0)
        d = percentile(demand["value"], cohort_values.get(cohort(demand), [])) if demand else None
        difficulty = latest(obs, "difficulty", lambda e: e["source_type"] == "ESTIMATED"
                            and e.get("unit") == "score_0_100" and bounded(e.get("value")))
        c = 100 - difficulty["value"] if difficulty else None
        rank_obs = latest(obs, "rank", lambda e: target_subject(e, target) and e.get("unit") == "position"
                          and e["source_type"] in {"LIVE_SERP", "ESTIMATED", "FIRST_PARTY"}
                          and ((numeric(e.get("value")) and e["value"] >= 1 and int(e["value"]) == e["value"])
                          or (e.get("value") is None and e.get("checked_depth", 0) >= 100)))
        rank = rank_obs["value"] if rank_obs else None
        if rank is None and serp:
            rank = next((e["rank"] for e in serp["value"][:10] if e.get("package_name") == target["package_name"]), None)
        confirmed_unranked = bool(rank_obs and rank_obs["value"] is None and rank is None)
        k = (60 if rank <= 10 else 95 if rank <= 30 else 75 if rank <= 60 else 50 if rank <= 100 else 25) if rank is not None else 30 if confirmed_unranked and r is not None and r >= 80 and c is not None and c >= 50 else None
        strong_competitors = sum(e.get("strength") == "strong" for e in serp["value"][:10]) if serp else 0
        if k is not None and strong_competitors >= 7 and context.get("target_scale") == "small":
            k = max(0, k - 20)
        trends = [latest(obs, f"trend_{days}d", lambda e: e.get("unit") == "growth_ratio"
                         and numeric(e.get("value")) and e["value"] >= -1) for days in (7, 30, 90)]
        trend_consistent = all(trends) and len({(e["provider"], e["metric_date"], e.get("model_version")) for e in trends}) == 1
        t = round(max(0, min(100, 50 + 100 * (.2 * trends[0]["value"] + .4 * trends[1]["value"] + .4 * trends[2]["value"]))), 2) if trend_consistent else None
        trend = "UNVERIFIED"
        if t is not None:
            avg = (trends[1]["value"] + trends[2]["value"]) / 2
            trend = "STRONGLY_RISING" if avg >= .3 else "RISING" if avg > .05 else "STRONGLY_DECLINING" if avg <= -.3 else "DECLINING" if avg < -.05 else "STABLE"
        firstparty = lambda e: e["source_type"] == "FIRST_PARTY" and target_subject(e, target) and e.get("unit") == "organic_search_count" and numeric(e.get("value")) and e["value"] >= 0 and int(e["value"]) == e["value"]
        visitors, acquisitions = latest(obs, "visitors", firstparty), latest(obs, "acquisitions", firstparty)
        same_period = bool(visitors and acquisitions and all(visitors.get(f) == acquisitions.get(f) and visitors.get(f) is not None for f in ("provider", "period_start", "period_end", "model_version")))
        if same_period:
            try:
                same_period = date.fromisoformat(visitors["period_start"]) <= date.fromisoformat(visitors["period_end"]) <= as_of
            except ValueError:
                same_period = False
        v, cvr = None, None
        if same_period and 0 < visitors["value"] and acquisitions["value"] <= visitors["value"]:
            cvr = acquisitions["value"] / visitors["value"]
            if visitors["value"] >= sample_floor:
                # Explicit conservative heuristic; volume matters alongside CVR.
                v = round(.4 * min(100, visitors["value"] / 10) + .3 * min(100, acquisitions["value"] / 3) + .3 * min(100, cvr * 200), 2)
        fp = bool(same_period and visitors["value"] >= sample_floor and v is not None)
        providers = {aliases.get(e["provider"], e["provider"]) for e in obs if e["source_type"] == "ESTIMATED" and
                     ((e["metric"] == "demand" and e.get("unit") in DEMAND_UNITS and numeric(e.get("value")) and e["value"] >= 0)
                      or (e["metric"] == "difficulty" and e.get("unit") == "score_0_100" and bounded(e.get("value"))))}
        conflict = bool(row.get("data_conflict")) or conflicts(obs)
        confidence = "HIGH" if serp and (fp or len(providers) >= 2) else "MEDIUM" if serp and providers else "LOW"
        if conflict:
            confidence = "LOW"
        components = {"R": r, "D": d, "C": c, "K": k, "T": t, "V": v}
        weights = {"R": .25, "D": .15, "C": .15, "K": .15, "T": .10, "V": .20} if fp else {"R": .30, "D": .25, "C": .20, "K": .15, "T": .10}
        missing.extend("MISSING_" + name for name in weights if components[name] is None)
        if not serp:
            missing.append("LIVE_TOP10_SERP_REQUIRED")
        if conflict:
            missing.append("DATA_CONFLICT")
        score = round(sum(components[name] * weight for name, weight in weights.items()), 2) if not missing else None
        flags = [d is not None and d >= 75, c is not None and c >= 50,
                 rank is not None and 11 <= rank <= 60, trend in {"RISING", "STRONGLY_RISING"} and trends[1]["value"] > .05 and trends[2]["value"] >= -.05,
                 fp and visitors["value"] > 0, v is not None and v >= 70]
        priority, category, action = None, "IGNORE", "补充证据后评估"
        eligible = score is not None and r >= 70 and confidence != "LOW"
        if feature_r is not None and feature_r < 70 or r is not None and r < 70:
            action = "REMOVE"
        elif eligible:
            priority = "P0" if score >= 80 and r >= 80 and intent == "STRONG" and sum(flags) >= 2 else "P1" if score >= 70 else "P2" if score >= 60 else None
            reasonable = r >= 80 and d >= 50 and c >= 50
            if rank is not None and rank <= 10 and fp and acquisitions["value"] > 0:
                category, action = "DEFENSIVE", "保留现有覆盖并观察"
            elif rank is not None and 11 <= rank <= 30 and reasonable:
                category, action = "QUICK_WIN", "小范围文案实验候选"
            elif rank is not None and 31 <= rank <= 100 and reasonable:
                category, action = "GROWTH", "功能段落或本地化候选"
            elif confirmed_unranked and reasonable and latest(obs, "autocomplete", lambda e: e.get("value") is True) and any(e.get("metric") == "rank" and e.get("subject", {}).get("role") == "competitor" and numeric(e.get("value")) for e in obs):
                category, action = "DISCOVERY", "先验证竞争与搜索意图"
        if category == "IGNORE":
            priority = None
        competitor = next((e.get("value") for e in row["evidence"] if e.get("metric") == "rank" and e.get("subject", {}).get("role") == "competitor"), None)
        results.append({"keyword": row["keyword"], "country": target["country"], "language": target["language"],
                        "cluster": row.get("cluster"), "feature_relevance": feature_r,
                        "target_rank": rank, "target_unranked_verified": confirmed_unranked,
                        "competitor_rank": competitor, "serp_matches_top10": matches, "intent": intent,
                        "components": components, "aso_score": score, "priority": priority,
                        "type": category, "action": action, "confidence": confidence,
                        "trend": trend, "conversion_rate": cvr, "missing": missing,
                        "weights": weights, "evidence": row["evidence"]})
    results.sort(key=lambda row: (row["aso_score"] is not None, row["aso_score"] or -1,
                                 row["feature_relevance"] or -1), reverse=True)
    final = [row for row in results if row["priority"] and row["type"] != "IGNORE"]
    return {"schema_version": 1, "rule_version": "2026-09-30-v2", "as_of": as_of_text,
            "target": target, "status": "RESEARCH_ONLY", "sources": document.get("sources", []),
            "limitations": document.get("limitations", []), "keywords": results,
            "lists": {"top10": [row["keyword"] for row in final[:10]],
                      "quick_wins": [row["keyword"] for row in final if row["type"] == "QUICK_WIN"][:5],
                      "long_tail": [row["keyword"] for row in final if len(row["keyword"].split()) >= 3][:5],
                      "defensive": [row["keyword"] for row in final if row["type"] == "DEFENSIVE"][:5],
                      "tracking_candidates": [row["keyword"] for row in final[:20]]}}

#!/usr/bin/env python3
"""Deterministic helpers for the aso-agent skill (Python 3.9+, standard library)."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from evidence import normalized, read_json, redact_credentials, seed_rows, utc_now, validate_context, write_json
from scoring import evaluate, numeric
from channels import CHANNELS, audit, collect, plan


def report_markdown(result):
    candidates = [row for row in result["keywords"] if row["feature_relevance"] is not None and row["feature_relevance"] >= 70]
    scored = sum(row["aso_score"] is not None for row in result["keywords"])
    lines = ["# ASO agent 研究结果", "", f"目标：`{result['target']['package_name']}`；{result['target']['country']} / {result['target']['language']}；截至 {result['as_of']}。",
             "", f"评估 {len(result['keywords'])} 个去重候选，{len(candidates)} 个已核对功能词，{scored} 个具有完整评分。状态：RESEARCH_ONLY。",
             "", "功能相关性为产品初筛判断；R/D/C/K/T/V 为证据分项。null 代表未知，不能当成零、无排名或无需求。",
             "", "## 三项优先工作", "",
             "1. 为强相关候选补充本应用排名与同市场 Top 10 搜索意图。",
             "2. 取得同口径需求、难度及 7/30/90 天趋势，核实指标定义。",
             "3. 若可用，查询 Play Console 自然搜索访问/获取数据后再安排小范围实验。",
             "", "## 三项风险", "",
             "1. 竞品排名和未知包名不能作为本应用排名。",
             "2. 网页热度和供应商指数不能冒充第一方 Play 数据。",
             "3. 文案检查不代表审核、公开生效或下载增长；低置信度只保留候选。",
             "", "## 初筛词与证据缺口", "",
             "| 词 | 本应用排名 | 竞品快照排名 | 功能相关性 | ASO 分 | 类型 / 优先级 | 置信度 | 缺口 |",
             "|---|---:|---:|---:|---:|---|---|---|"]
    for row in candidates[:50]:
        values = [row["keyword"], row["target_rank"], row["competitor_rank"], row["feature_relevance"], row["aso_score"],
                  row["type"] + " / " + (row["priority"] or "null"), row["confidence"], ", ".join(row["missing"])]
        lines.append("| " + " | ".join("null" if v is None else str(v).replace("|", "\\|").replace("\n", " ") for v in values) + " |")
    lines += ["", "## 经验证的词池", ""]
    for name, words in result["lists"].items():
        lines.append(f"- {name}: " + (", ".join(words) if words else "空；证据未满足门槛，不凑数量。"))
    lines += ["", "## 来源与限制", ""]
    for source in result.get("sources", []):
        lines.append(f"- {source.get('path', source.get('provider', 'source'))}；SHA-256={source.get('sha256', 'null')}；语言={source.get('language') or 'null'}；归属={source.get('subject_role') or 'null'}。")
    lines.extend("- " + item for item in result.get("limitations", []))
    lines += ["", "详细分项、原始引用、日期和权重见同目录 evaluation.json。", ""]
    return "\n".join(lines)


def check_copy(document, context):
    variants = document.get("variants")
    if not isinstance(variants, list) or not variants:
        raise ValueError("Listing JSON requires nonempty variants array")
    rows, errors, warnings, locales = [], [], [], set()
    required = {"app_name": 30, "short_description": 80, "full_description": 4000}
    for item in variants:
        locale = item.get("name")
        if not isinstance(locale, str) or not locale or locale in locales:
            raise ValueError("Locale is missing or duplicated")
        locales.add(locale)
        brand = context.get("brands", {}).get(locale, context.get("default_brand"))
        title = item.get("app_name", "")
        if brand and isinstance(title, str) and not re.match(r"^" + re.escape(brand) + r"(?:$|[\s:：\-–—])", title):
            errors.append(f"{locale}/app_name: configured brand prefix missing")
        counts = {}
        for field, limit in required.items():
            value = item.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{locale}/{field}: empty or non-string")
                continue
            counts[field] = len(value)
            if len(value) > limit:
                errors.append(f"{locale}/{field}: {len(value)} > {limit}")
        title_short = item.get("app_name", "") + " " + item.get("short_description", "")
        if re.search(r"(?i)\b(free|discount|sale|promo|promotion|#1|best|no ads|ad-free)\b", title_short):
            warnings.append(f"{locale}: review promotional/ranking expressions")
        full = item.get("full_description", "")
        repeated = [text for text, count in Counter(line.strip() for line in full.splitlines() if len(line.strip()) >= 20).items() if count > 1]
        if repeated:
            warnings.append(f"{locale}: repeated paragraphs require review")
        if locale.startswith("en"):
            for pattern in context.get("copy_review_patterns", []):
                if re.search(pattern, full, re.I):
                    warnings.append(f"{locale}: review claim context matching {pattern}")
        rows.append({"locale": locale, "character_counts": counts})
    expected = context.get("listing_locales")
    if expected and set(expected) != locales:
        errors.append("Locale set differs from context")
    return {"passed": not errors, "fields_checked": len(rows) * 3, "locales": len(rows),
            "rows": rows, "errors": errors, "warnings": warnings,
            "semantic_review": "REQUIRED", "play_policy_acceptance": "NOT_VERIFIED",
            "scope": "length_and_heuristic_hints_only"}


def compare_snapshots(before, after):
    keys = ("target", "provider", "model_version", "window_days", "traffic_source")
    differences = [key for key in keys if before.get(key) != after.get(key) or before.get(key) is None]
    if differences:
        raise ValueError("Snapshot context missing/different: " + ", ".join(differences))
    if before["window_days"] not in (7, 14, 30) or before["traffic_source"] != "organic_search":
        raise ValueError("Snapshots require 7/14/30-day organic_search windows")
    validate_context({"target": before["target"]})
    for snapshot in (before, after):
        start, end = date.fromisoformat(snapshot["period_start"]), date.fromisoformat(snapshot["period_end"])
        if (end - start).days + 1 != snapshot["window_days"]:
            raise ValueError("Snapshot dates do not match window_days")
        words = [normalized(row["keyword"]) for row in snapshot["keywords"]]
        if len(words) != len(set(words)):
            raise ValueError("Duplicate normalized snapshot keywords")
        for row in snapshot["keywords"]:
            for metric in ("rank", "visitors", "acquisitions"):
                value = row.get(metric)
                if value is not None and (not numeric(value) or int(value) != value or value < (1 if metric == "rank" else 0)):
                    raise ValueError("Invalid snapshot metric: " + metric)
    if after["period_start"] <= before["period_end"]:
        raise ValueError("Observation windows overlap or are reversed")
    live = after.get("public_effective_date")
    if not live or before["period_end"] >= live or after["period_start"] < live:
        raise ValueError("Require verified public_effective_date between observation windows")
    baseline = {normalized(row["keyword"]): row for row in before["keywords"]}
    outcomes = []
    for row in after["keywords"]:
        old = baseline.get(normalized(row["keyword"]))
        if not old:
            continue
        delta = {"keyword": row["keyword"]}
        for metric in ("rank", "visitors", "acquisitions"):
            a, b = old.get(metric), row.get(metric)
            if a is not None and b is not None:
                if not isinstance(a, (int, float)) or not isinstance(b, (int, float)) or a < 0 or b < 0:
                    raise ValueError("Invalid snapshot numeric metric")
            delta[metric + "_delta"] = b - a if a is not None and b is not None else None
        for label, sample in (("before_cvr", old), ("after_cvr", row)):
            visitors, acquisitions = sample.get("visitors"), sample.get("acquisitions")
            if visitors is not None and acquisitions is not None and acquisitions > visitors:
                raise ValueError("Acquisitions exceed visitors")
            delta[label] = acquisitions / visitors if visitors and acquisitions is not None else None
        outcomes.append(delta)
    return {"comparison": outcomes, "rank_delta_meaning": "negative means improved position",
            "causal_growth_claim": False, "public_effective_date": live,
            "window_days": after["window_days"]}



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    query_plan = sub.add_parser("plan")
    query_plan.add_argument("--package", required=True)
    query_plan.add_argument("--country", required=True)
    query_plan.add_argument("--language", required=True)
    query_plan.add_argument("--keyword", action="append", default=[])
    query_plan.add_argument("--output", required=True)
    coverage = sub.add_parser("audit-channels")
    coverage.add_argument("--input", required=True)
    coverage.add_argument("--output", required=True)
    seed = sub.add_parser("seeds")
    seed.add_argument("--context", required=True)
    seed.add_argument("--output", required=True)
    ev = sub.add_parser("evaluate")
    ev.add_argument("--context", required=True)
    ev.add_argument("--input", required=True)
    ev.add_argument("--output-dir", required=True)
    ev.add_argument("--as-of", required=True)
    copy = sub.add_parser("check-copy")
    copy.add_argument("--context", required=True)
    copy.add_argument("--input", required=True)
    copy.add_argument("--output", required=True)
    copy.add_argument("--locale", help="Explicitly validate a single locale")
    compare = sub.add_parser("compare")
    compare.add_argument("--before", required=True)
    compare.add_argument("--after", required=True)
    compare.add_argument("--output", required=True)
    brain = sub.add_parser("collect-appbrain")
    brain.add_argument("--context", required=True)
    brain.add_argument("--keyword", required=True)
    brain.add_argument("--output", required=True)
    brain.add_argument("--timeout", type=int, default=45)
    api = sub.add_parser("collect-api")
    api.add_argument("--provider", choices=["apptweak", "asomobile", "asobest"], required=True)
    api.add_argument("--operation", required=True)
    api.add_argument("--context", required=True)
    api.add_argument("--keyword", action="append", default=[])
    api.add_argument("--api-language")
    api.add_argument("--ticket", help="ASOMobile existing ticket; avoid resubmitting a pending request")
    api.add_argument("--allow-metered", action="store_true")
    api.add_argument("--estimated-cost", type=float, default=None)
    api.add_argument("--max-cost", type=float, default=None)
    api.add_argument("--timeout", type=int, default=45)
    api.add_argument("--output", required=True)
    args = parser.parse_args()
    if args.command == "doctor":
        envs = {"appbrain": "APPBRAIN_API_TOKEN", "apptweak": "APPTWEAK_KEY", "asomobile": "ASOMOBILE_TOKEN", "asobest": "ASOBEST_TOKEN"}
        result = {"python": sys.version.split()[0], "stdlib_ready": True,
                  "appbrain_cli_present": bool(shutil.which("appbrain")),
                  "env_token_present": {key: bool(os.environ.get(env)) for key, env in envs.items()},
                  "required_channels": list(CHANNELS), "network_or_auth_checked": False,
                  "note": "No token value read into output; discover authorized MCP and browser sessions separately"}
    elif args.command == "plan":
        context = {"target": {"platform": "android", "store": "google_play", "package_name": args.package,
                              "country": args.country.upper(), "language": args.language}}
        result = plan(context, args.keyword)
        write_json(args.output, result)
    elif args.command == "audit-channels":
        result = audit(read_json(args.input))
        write_json(args.output, result)
    elif args.command == "seeds":
        context = read_json(args.context)
        result = {"schema_version": 1, "target": validate_context(context), "sources": [], "keywords": seed_rows(context)}
        write_json(args.output, result)
    elif args.command == "evaluate":
        result = evaluate(read_json(args.input), read_json(args.context), args.as_of)
        folder = Path(args.output_dir)
        folder.mkdir(parents=True, exist_ok=False)
        write_json(folder / "evaluation.json", result)
        (folder / "report.md").write_text(report_markdown(result), encoding="utf-8")
        result = {"keywords": len(result["keywords"]), "lists": result["lists"], "output_dir": str(folder)}
    elif args.command == "check-copy":
        context = read_json(args.context)
        validate_context(context)
        if args.locale:
            if args.locale not in context.get("listing_locales", [args.locale]):
                raise ValueError("Requested locale is outside the explicit listing set")
            context["listing_locales"] = [args.locale]
        result = check_copy(read_json(args.input), context)
        result["checked_locale"] = args.locale
        write_json(args.output, result)
        if not result["passed"]:
            print(json.dumps(result, ensure_ascii=False))
            return 2
    elif args.command == "compare":
        result = compare_snapshots(read_json(args.before), read_json(args.after))
        write_json(args.output, result)
    elif args.command == "collect-api":
        if Path(args.output).exists():
            raise ValueError("Output already exists")
        result = collect(args.provider, args.operation, read_json(args.context), args.keyword, args.api_language,
                         args.allow_metered, args.estimated_cost, args.max_cost, args.timeout, args.ticket)
        write_json(args.output, result)
        result = {"output": args.output, "status": result["status"], "network_executed": result["network_executed"]}
    else:
        target = validate_context(read_json(args.context))
        if Path(args.output).exists():
            raise ValueError("Output already exists")
        executable = shutil.which("appbrain")
        result = {"provider": "appbrain", "requested_context": target, "keyword": args.keyword,
                  "observed_language": None, "collected_at": utc_now(), "network_executed": False}
        if not executable:
            result.update(status="BLOCKED_ACCESS", reason="AppBrain CLI unavailable; check discovered MCP or official web search")
        else:
            if not 1 <= args.timeout <= 55:
                raise ValueError("timeout must be 1-55 seconds")
            response = subprocess.run([executable, "--json", "keyword", "rankings", args.keyword,
                                       "--country", target["country"].lower()], capture_output=True,
                                      text=True, timeout=args.timeout, check=False)
            result["network_executed"] = True
            if response.returncode:
                result.update(status="QUERY_FAILED", reason="CLI failed; credentials and stderr omitted")
            else:
                raw = json.loads(response.stdout)
                result.update(status="RAW_SCHEMA_REVIEW_REQUIRED", raw_response=redact_credentials(raw, (os.environ.get("APPBRAIN_API_TOKEN"),)),
                              note="Check explicit ranks and locale; this command does not select a language")
                if isinstance(raw, dict) and raw.get("error"):
                    result.update(status="QUERY_FAILED", raw_response=None)
        write_json(args.output, result)
        result = {"output": args.output, "status": result["status"], "network_executed": result["network_executed"]}
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(2)

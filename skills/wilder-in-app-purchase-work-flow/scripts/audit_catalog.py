#!/usr/bin/env python3
"""Read-only audit of sanitized, normalized price data; not store verification."""

import argparse
import json
import re
from pathlib import Path


class ContractError(ValueError):
    """Messages contain schema paths only, never input values."""


PERIOD = re.compile(r"P(?=\d)(?:[1-9]\d*Y)?(?:[1-9]\d*M)?(?:[1-9]\d*W)?(?:[1-9]\d*D)?\Z")
MAX_MICROS = (1 << 63) - 1


def obj(value, required, optional, path):
    if not isinstance(value, dict):
        raise ContractError(path + ": expected object")
    if set(value) - set(required) - set(optional):
        raise ContractError(path + ": unsupported fields; export only sanitized schema fields")
    if set(required) - set(value):
        raise ContractError(path + ": missing required fields")


def text_field(value, path):
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ContractError(path + ": expected nonempty text (max 500 characters)")


def enum(value, allowed, path):
    if not isinstance(value, str) or value not in allowed:
        raise ContractError(path + ": unsupported enum value")


def integer(value, path):
    if type(value) is not int or not 0 <= value <= MAX_MICROS:
        raise ContractError(path + ": expected nonnegative signed-64-bit integer")


def currency(value, path):
    if not isinstance(value, str) or re.fullmatch(r"[A-Z]{3}", value) is None:
        raise ContractError(path + ": expected uppercase three-letter currency code")


def period(value, path):
    if value is not None and (not isinstance(value, str) or PERIOD.fullmatch(value) is None):
        raise ContractError(path + ": expected null or date-only ISO period")
    if isinstance(value, str) and "W" in value and re.fullmatch(r"P[1-9]\d*W", value) is None:
        raise ContractError(path + ": week periods cannot mix date units")


def reference_discount(reference, quote, phase, path, warnings):
    """Return a numeric candidate only; source authenticity is not verifiable here."""
    def suppress(code):
        warnings.append({"path": path, "code": code})
        return None

    if reference is None:
        return suppress("no_reference_price")
    obj(reference, {"source", "evidence", "product_id", "currency", "period", "price_micros"}, set(), path)
    enum(reference["source"], {"store", "manual", "historical", "derived"}, path + ".source")
    text_field(reference["evidence"], path + ".evidence")
    text_field(reference["product_id"], path + ".product_id")
    currency(reference["currency"], path + ".currency")
    period(reference["period"], path + ".period")
    integer(reference["price_micros"], path + ".price_micros")
    if reference["source"] != "store":
        return suppress("reference_not_declared_store_derived")
    if reference["product_id"] != quote["product_id"]:
        return suppress("reference_product_mismatch")
    if reference["currency"] != quote["currency"]:
        return suppress("reference_currency_mismatch")
    if reference["period"] != phase["period"]:
        return suppress("reference_period_mismatch")
    if quote["eligibility"] != "eligible":
        return suppress("eligibility_not_confirmed")
    if phase["price_micros"] == 0:
        return suppress("zero_price_is_not_paid_discount")
    full = reference["price_micros"]
    saved = full - phase["price_micros"]
    if full == 0 or saved <= 0:
        return suppress("no_positive_saving")
    percent = (2 * saved * 100 + full) // (2 * full)
    if percent <= 0 or percent >= 100:
        return suppress("rounded_badge_not_meaningful")
    return {"savings_micros": saved, "percent_off_half_up": percent}


def audit(data):
    obj(data, {"schema_version", "source_kind", "platform", "quotes"}, set(), "catalog")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ContractError("catalog.schema_version: expected 1")
    enum(data["source_kind"], {"sdk", "fixture"}, "catalog.source_kind")
    enum(data["platform"], {"google_play", "app_store"}, "catalog.platform")
    if not isinstance(data["quotes"], list) or not data["quotes"]:
        raise ContractError("catalog.quotes: expected nonempty list; empty catalog is not purchasable")
    warnings = []
    if data["source_kind"] == "fixture":
        warnings.append({"path": "catalog", "code": "synthetic_preview_only"})
    results, identities = [], set()
    for i, quote in enumerate(data["quotes"]):
        path = "quotes[{}]".format(i)
        obj(quote, {"quote_id", "product_id", "product_type", "eligibility", "currency", "phases"},
            {"base_plan_id", "offer_id", "purchase_option_id"}, path)
        for key in ("quote_id", "product_id"):
            text_field(quote[key], path + "." + key)
        for key in ("base_plan_id", "offer_id", "purchase_option_id"):
            if key in quote and quote[key] is not None:
                text_field(quote[key], path + "." + key)
        if quote["quote_id"] in identities:
            raise ContractError(path + ".quote_id: duplicate quote identity")
        identities.add(quote["quote_id"])
        enum(quote["product_type"], {"subscription", "non_consumable", "consumable"}, path + ".product_type")
        enum(quote["eligibility"], {"eligible", "ineligible", "unknown"}, path + ".eligibility")
        currency(quote["currency"], path + ".currency")
        phases = quote["phases"]
        if not isinstance(phases, list) or not phases:
            raise ContractError(path + ".phases: expected nonempty list")
        subscription = quote["product_type"] == "subscription"
        if not subscription and len(phases) != 1:
            raise ContractError(path + ".phases: one-time products require exactly one phase")
        phase_results = []
        for j, phase in enumerate(phases):
            pp = path + ".phases[{}]".format(j)
            obj(phase, {"price_micros", "display_price", "period", "recurrence", "cycles"}, {"reference"}, pp)
            integer(phase["price_micros"], pp + ".price_micros")
            text_field(phase["display_price"], pp + ".display_price")
            period(phase["period"], pp + ".period")
            enum(phase["recurrence"], {"once", "finite", "infinite"}, pp + ".recurrence")
            integer(phase["cycles"], pp + ".cycles")
            recurrence = phase["recurrence"]
            if (recurrence == "infinite" and phase["cycles"] != 0 or
                    recurrence == "once" and phase["cycles"] != 1 or
                    recurrence == "finite" and phase["cycles"] < 1):
                raise ContractError(pp + ".cycles: inconsistent recurrence and cycle count")
            if subscription and phase["period"] is None:
                raise ContractError(pp + ".period: subscription requires billing period")
            if not subscription and (phase["period"] is not None or recurrence != "once"):
                raise ContractError(pp + ": one-time product cannot recur or have billing period")
            if recurrence == "infinite" and j != len(phases) - 1:
                raise ContractError(pp + ": an infinite phase must be last")
            if not subscription:
                kind = "one_time"
            elif phase["price_micros"] == 0 and recurrence == "finite":
                kind = "free_trial"
            elif recurrence == "infinite":
                kind = "recurring"
            elif j < len(phases) - 1:
                kind = "introductory"
            else:
                kind = "prepaid_or_expiring"
            discount = reference_discount(phase.get("reference"), quote, phase, pp + ".reference", warnings)
            phase_results.append({"index": j, "kind": kind, "discount_candidate": discount})
        results.append({"index": i, "phases": phase_results})
    return {"schema_version": 1, "not_live_proof": True, "quotes": results, "warnings": warnings}


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("catalog: duplicate JSON keys")
        result[key] = value
    return result


def reject_constant(_value):
    raise ContractError("catalog: nonfinite JSON numbers are unsupported")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path, help="Sanitized JSON only; never pass receipts or tokens")
    args = parser.parse_args()
    try:
        with args.catalog.open("rb") as handle:
            raw = handle.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise ContractError("catalog: input exceeds 2 MiB")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys, parse_constant=reject_constant)
        result = audit(data)
    except ContractError as error:
        result = {"error": str(error), "not_live_proof": True}
    except (OSError, ValueError, UnicodeError, RecursionError):
        result = {"error": "catalog: cannot read valid UTF-8 JSON", "not_live_proof": True}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2 if "error" in result else 0


if __name__ == "__main__":
    raise SystemExit(main())

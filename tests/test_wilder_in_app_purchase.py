"""Behavior checks for sanitized price auditing; no real store calls."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "wilder-in-app-purchase-work-flow"
SCRIPT = SKILL / "scripts" / "audit_catalog.py"
SPEC = importlib.util.spec_from_file_location("iap_audit", SCRIPT)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def catalog():
    return json.loads((SKILL / "assets" / "catalog.example.json").read_text())


def run_cli(raw):
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "catalog.json"
        source.write_text(raw)
        result = subprocess.run([sys.executable, str(SCRIPT), str(source)],
                                capture_output=True, text=True,
                                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        if source.read_text() != raw:
            raise AssertionError("Auditor mutated source")
        return result


class CatalogAuditTests(unittest.TestCase):
    def test_half_up_rounding_and_exact_savings(self):
        result = AUDIT.audit(catalog())
        discount = result["quotes"][0]["phases"][0]["discount_candidate"]
        self.assertEqual(discount, {"savings_micros": 25000000, "percent_off_half_up": 63})

    def test_missing_reference_never_back_computes_original_price(self):
        data = catalog()
        del data["quotes"][0]["phases"][0]["reference"]
        result = AUDIT.audit(data)
        self.assertIsNone(result["quotes"][0]["phases"][0]["discount_candidate"])
        self.assertTrue(any(w["code"] == "no_reference_price" for w in result["warnings"]))

    def test_reference_must_be_comparable_and_store_declared(self):
        for key, value, reason in [
            ("currency", "EUR", "reference_currency_mismatch"),
            ("period", "P1M", "reference_period_mismatch"),
            ("product_id", "different.product", "reference_product_mismatch"),
            ("source", "derived", "reference_not_declared_store_derived"),
            ("source", "historical", "reference_not_declared_store_derived"),
            ("source", "manual", "reference_not_declared_store_derived"),
        ]:
            with self.subTest(key=key, value=value):
                data = catalog()
                data["quotes"][0]["phases"][0]["reference"][key] = value
                result = AUDIT.audit(data)
                self.assertIsNone(result["quotes"][0]["phases"][0]["discount_candidate"])
                self.assertTrue(any(w["code"] == reason for w in result["warnings"]))

    def test_equal_higher_or_zero_reference_suppresses_savings(self):
        for full in (0, 14000000, 15000000):
            with self.subTest(full=full):
                data = catalog()
                data["quotes"][0]["phases"][0]["reference"]["price_micros"] = full
                result = AUDIT.audit(data)
                self.assertIsNone(result["quotes"][0]["phases"][0]["discount_candidate"])

    def test_trial_intro_and_renewal_are_distinct(self):
        result = AUDIT.audit(catalog())
        phases = result["quotes"][1]["phases"]
        self.assertEqual([p["kind"] for p in phases], ["free_trial", "introductory", "recurring"])
        self.assertIsNone(phases[0]["discount_candidate"])
        self.assertEqual(phases[1]["discount_candidate"]["percent_off_half_up"], 50)
        self.assertIsNone(phases[2]["discount_candidate"])

    def test_zero_price_never_becomes_paid_discount(self):
        data = catalog()
        data["quotes"][0]["phases"][0]["price_micros"] = 0
        result = AUDIT.audit(data)
        self.assertIsNone(result["quotes"][0]["phases"][0]["discount_candidate"])
        self.assertTrue(any(w["code"] == "zero_price_is_not_paid_discount" for w in result["warnings"]))

    def test_unconfirmed_or_ineligible_offer_suppresses_discount(self):
        for eligibility in ("unknown", "ineligible"):
            data = catalog()
            data["quotes"][0]["eligibility"] = eligibility
            result = AUDIT.audit(data)
            self.assertIsNone(result["quotes"][0]["phases"][0]["discount_candidate"])

    def test_near_zero_and_near_hundred_percent_badges_suppressed(self):
        for price in (1, 39999999):
            data = catalog()
            data["quotes"][0]["phases"][0]["price_micros"] = price
            result = AUDIT.audit(data)
            self.assertIsNone(result["quotes"][0]["phases"][0]["discount_candidate"])

    def test_money_must_be_exact_nonnegative_integer(self):
        for amount in (True, 2.99, -1, "2990000", 1 << 63):
            with self.subTest(amount=amount):
                data = catalog()
                data["quotes"][0]["phases"][0]["price_micros"] = amount
                with self.assertRaises(AUDIT.ContractError):
                    AUDIT.audit(data)

    def test_invalid_recurrence_and_unreachable_phases_rejected(self):
        for change in ("cycles", "infinite_first", "one_time_period"):
            data = catalog()
            if change == "cycles":
                data["quotes"][0]["phases"][0]["cycles"] = 0
            elif change == "infinite_first":
                data["quotes"][1]["phases"][0].update(recurrence="infinite", cycles=0)
            else:
                data["quotes"][0]["phases"][0]["period"] = "P1M"
            with self.subTest(change=change), self.assertRaises(AUDIT.ContractError):
                AUDIT.audit(data)

    def test_multiple_offers_same_product_allowed_but_quote_ids_unique(self):
        data = catalog()
        extra = copy.deepcopy(data["quotes"][0])
        extra["quote_id"] = "different.offer"
        data["quotes"].append(extra)
        self.assertEqual(len(AUDIT.audit(data)["quotes"]), 3)
        extra["quote_id"] = data["quotes"][0]["quote_id"]
        with self.assertRaises(AUDIT.ContractError):
            AUDIT.audit(data)

    def test_unknown_fields_rejected_without_echoing_secrets(self):
        for level in ("root", "quote", "phase", "reference"):
            data = catalog()
            node = {"root": data, "quote": data["quotes"][0],
                    "phase": data["quotes"][0]["phases"][0],
                    "reference": data["quotes"][0]["phases"][0]["reference"]}[level]
            node["purchaseToken"] = "secret-should-never-be-printed"
            result = run_cli(json.dumps(data))
            with self.subTest(level=level):
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("secret-should-never-be-printed", result.stdout + result.stderr)
                self.assertNotIn("purchaseToken", result.stdout + result.stderr)

    def test_output_does_not_echo_allowed_text_values(self):
        data = catalog()
        data["quotes"][0]["product_id"] = "sensitive-misplaced-text"
        data["quotes"][0]["phases"][0]["display_price"] = "sensitive-price-text"
        result = json.dumps(AUDIT.audit(data))
        self.assertNotIn("sensitive-misplaced-text", result)
        self.assertNotIn("sensitive-price-text", result)

    def test_cli_rejects_duplicates_nonfinite_and_malformed_without_payload(self):
        for raw in ('{"schema_version":1,"schema_version":1}',
                    '{"secret":"do-not-echo", "value":NaN}',
                    '{"secret":"do-not-echo"'):
            result = run_cli(raw)
            with self.subTest(raw=raw):
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("do-not-echo", result.stdout + result.stderr)

    def test_empty_catalog_is_not_accepted(self):
        data = catalog()
        data["quotes"] = []
        with self.assertRaises(AUDIT.ContractError):
            AUDIT.audit(data)

    def test_fixture_and_sdk_never_certify_real_payment(self):
        data = catalog()
        for source in ("fixture", "sdk"):
            data["source_kind"] = source
            result = AUDIT.audit(data)
            self.assertIs(result["not_live_proof"], True)
            self.assertNotIn("purchase_enabled", result)
            if source == "fixture":
                self.assertIn("synthetic_preview_only", [w["code"] for w in result["warnings"]])

    def test_cli_success_does_not_mutate_input(self):
        result = run_cli(json.dumps(catalog()))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(json.loads(result.stdout)["not_live_proof"])

    def test_apple_and_consumable_inputs_have_no_platform_magic(self):
        data = catalog()
        data["platform"] = "app_store"
        data["quotes"][0]["product_type"] = "consumable"
        self.assertEqual(AUDIT.audit(data)["quotes"][0]["phases"][0]["kind"], "one_time")


if __name__ == "__main__":
    unittest.main()

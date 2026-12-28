import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from report_standard import render_html_report, render_standard_report


class ReportTests(unittest.TestCase):
    def fixture(self):
        return {
            "meta": {"project_name": "Example", "app_id": "org.example", "generated_at": "2026-12-14T12:00:00+08:00",
                     "event_mapping": {"purchase_success": "result", "purchase_success_dim": "customEvent:result"}},
            "ga4": {"status": "ok", "start_date": "2026-12-13", "end_date": "2026-12-14", "stream_id": "1",
                    "success_query_status": "error", "daily_rows": [
                        {"date": "2026-12-14", "is_partial": True, "active_users": 4, "event_count": 12, "events": {"result": {"users": 2, "count": 3}}}],
                    "retention": {"cohorts": [{"date": "2026-12-12", "d0": 2, "d1": 1, "d1_pct": 50, "d2": 0, "d2_pct": 0, "d3": None, "d7": None}]}},
            "report_details": {"queries": {"purchase_results": {"status": "error", "rows": []}}},
            "voided_purchases": {"status": "unconfigured"}}

    def test_failed_success_filter_is_not_reported_as_zero(self):
        report = render_standard_report(self.fixture())
        self.assertIn("| 2026-12-14 | — | — | — | — | — | — | 待核 |", report)
        self.assertIn("0（0%） 未完结", report)
        self.assertIn("unconfigured", report)

    def test_missing_ga4_and_html_escape(self):
        b = self.fixture()
        b["meta"]["project_name"] = "<unsafe>"
        b["ga4"] = {"status": "error"}
        report = render_standard_report(b)
        self.assertIn("无可用完整日数据", report)
        self.assertNotIn("<unsafe>", render_html_report(report))
        self.assertIn("&lt;unsafe&gt;", render_html_report(report))

    def test_outcome_counts_are_not_orders(self):
        b = self.fixture()
        b["report_details"]["queries"]["purchase_results"] = {
            "status": "ok", "rows": [{"date": "20261214", "customEvent:result": "canceled", "country": "X", "eventCount": 3}]}
        report = render_standard_report(b)
        self.assertIn("| 2026-12-14 | — | — | — | — | 3 | 0 | 待核 |", report)
        self.assertIn("取消原因、失败底层原因和收入需独立数据", report)

    def test_analytics_runner_never_auto_opens_browser_or_defaults_html(self):
        runner_src = (Path(__file__).resolve().parents[1] / "scripts/analytics_runner.py").read_text(encoding="utf-8")
        self.assertNotIn("webbrowser", runner_src)
        self.assertNotIn("subprocess", runner_src)
        self.assertNotIn("_launch_browser", runner_src)
        self.assertNotIn("_open_store_hub_site", runner_src)
        self.assertIn('--export-formats", default="json,xlsx,svg"', runner_src)


if __name__ == "__main__":
    unittest.main()

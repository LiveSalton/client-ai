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
        self.assertIn('--export-formats", default="md,json,xlsx"', runner_src)

    def test_multi_stream_splits_tables_and_renders_hot_features(self):
        b = self.fixture()
        b["ga4"]["stream_id"] = ""
        b["report_details"]["queries"].update({
            "stream_daily_core": {"status": "ok", "rows": [
                {"streamId": "1", "streamName": "app-main", "date": "20261214", "activeUsers": 10, "newUsers": 8, "userEngagementDuration": 120.0, "eventCount": 50},
                {"streamId": "2", "streamName": "app-lite", "date": "20261214", "activeUsers": 5, "newUsers": 4, "userEngagementDuration": 60.0, "eventCount": 25},
            ]},
            "hot_features": {"status": "ok", "rows": [
                {"streamName": "app-main", "contentType": "feature_card", "contentId": "risk_scan", "activeUsers": 6, "eventCount": 14},
                {"streamName": "app-main", "contentType": "feature_card", "contentId": "(not set)", "activeUsers": 9, "eventCount": 20},
            ]},
        })
        report = render_standard_report(b)
        self.assertIn("### app-main（stream `1`）独立核心趋势", report)
        self.assertIn("### app-lite（stream `2`）独立核心趋势", report)
        self.assertIn("### 热点功能分布（按流拆分）", report)
        self.assertIn("`risk_scan`", report)
        self.assertNotIn("`(not set)`", report)


if __name__ == "__main__":
    unittest.main()

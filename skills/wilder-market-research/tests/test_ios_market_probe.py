import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ios_market_probe import (  # noqa: E402
    matches_must_tokens,
    normalize_itunes_item,
    parse_query_specs,
    parse_rss_specs,
    render_markdown,
)


def _sample_item(**overrides):
    base = {
        "trackId": 100001,
        "trackName": "Demo Habit Planner",
        "sellerName": "Example Studio LLC",
        "bundleId": "com.example.habit",
        "primaryGenreName": "Productivity",
        "genres": ["Productivity", "Lifestyle"],
        "contentAdvisoryRating": "4+",
        "formattedPrice": "Free",
        "averageUserRating": 4.72,
        "userRatingCount": 3650,
        "releaseDate": "2025-12-26T08:00:00Z",
        "currentVersionReleaseDate": "2026-12-01T08:00:00Z",
        "version": "2.1.0",
        "description": "Track your daily habits and streaks effortlessly.",
    }
    base.update(overrides)
    return base


class IosMarketProbeTests(unittest.TestCase):
    def test_normalize_active_newcomer_metrics(self):
        app = normalize_itunes_item(_sample_item(), country="US", as_of=date(2026, 12, 26))
        self.assertEqual(app["app_id"], "100001")
        self.assertEqual(app["age_days"], 365)
        self.assertAlmostEqual(app["rating_per_day"], 10.0)
        self.assertEqual(app["activity_status"], "active")
        self.assertTrue(app["is_newcomer"])

    def test_normalize_zombie_legacy_app(self):
        app = normalize_itunes_item(
            _sample_item(
                releaseDate="2018-01-01T00:00:00Z",
                currentVersionReleaseDate="2020-04-01T00:00:00Z",
                userRatingCount=5000,
            ),
            country="US",
            as_of=date(2026, 12, 26),
        )
        self.assertEqual(app["activity_status"], "zombie")
        self.assertFalse(app["is_newcomer"])

    def test_must_match_filters_irrelevant_noise(self):
        relevant = normalize_itunes_item(_sample_item(trackName="Habit Streak Pro"), as_of=date(2026, 12, 26))
        noise = normalize_itunes_item(
            _sample_item(trackName="Board Game Roll", description="Roll classic board dice with friends."),
            as_of=date(2026, 12, 26),
        )
        self.assertTrue(matches_must_tokens(relevant, ["habit", "routine"]))
        self.assertFalse(matches_must_tokens(noise, ["habit", "routine"]))

    def test_parse_query_and_rss_specs(self):
        self.assertEqual(
            parse_query_specs("pdf scanner,habit tracker:gb,scan docs:DE"),
            [("pdf scanner", "US"), ("habit tracker", "GB"), ("scan docs", "DE")],
        )
        self.assertEqual(
            parse_rss_specs("us:top-free:25,jp:top-paid:10"),
            [("US", "top-free", 25), ("JP", "top-paid", 10)],
        )

    def test_render_markdown_includes_caveats_and_activity_summary(self):
        app = normalize_itunes_item(_sample_item(), country="US", as_of=date(2026, 12, 26))
        report = {
            "as_of": "2026-12-26",
            "newcomer_months": 24,
            "must_match": ["habit"],
            "own_app_id": "100001",
            "own_detail": app,
            "queries": [
                {
                    "query": "habit planner",
                    "country": "US",
                    "error": None,
                    "total_fetched": 10,
                    "kept_count": 6,
                    "filtered_out_count": 4,
                    "own_rank": 2,
                    "top": [{"search_rank": 2, **app}],
                }
            ],
            "rss_charts": [],
            "activity_summary": {"active": 1, "slow": 0, "zombie": 0},
            "newcomers": [app],
            "all_apps": [app],
            "filtered_out_sample": [],
            "lookup_errors": [],
            "caveats": ["App Store 公开 API 不提供下载量或内购流水。"],
        }
        md = render_markdown(report)
        self.assertIn("自有排位: #2", md)
        self.assertIn("dropped=4", md)
        self.assertIn("App Store 公开 API 不提供下载量或内购流水。", md)


if __name__ == "__main__":
    unittest.main()

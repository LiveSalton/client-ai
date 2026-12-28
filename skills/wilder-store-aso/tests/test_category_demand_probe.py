import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from category_demand_probe import (  # noqa: E402
    parse_play_detail_html,
    parse_query_specs,
    render_markdown,
)


def _sample_html(
    *,
    title: str = "Demo Utility App",
    dl_label: str = "100K+",
    dl_bucket_label: str = "100,000+",
    exact_installs: int = 120000,
    rating: str = "4.6",
    reviews: str = "2.5K",
    released: str = "Jun 1, 2026",
    updated: str = "Dec 10, 2026",
) -> str:
    return (
        f'<html><head></head><body><h1><span>{title}</span></h1>'
        f'<div aria-label="Rated {rating} stars out of five stars"></div>'
        f'<div>{reviews} reviews</div>'
        f'<div>{dl_label}</div><div>Downloads</div>'
        f'<div>Updated on</div><div>{updated}</div>'
        f"<script>AF_initDataCallback({{key: 'ds:5', data: ["
        f'["{dl_bucket_label}",100000,{exact_installs},"{dl_label}"],"{released}","{updated}"'
        f"]}});</script></body></html>"
    )


class CategoryDemandProbeTests(unittest.TestCase):
    def test_parse_newcomer_velocity_and_fields(self):
        html = _sample_html(
            title="Alpha &amp; Beta",
            exact_installs=20100,
            released="Jun 1, 2026",
            updated="Dec 10, 2026",
        )
        res = parse_play_detail_html(html, "com.example.alpha", as_of=date(2026, 12, 19))
        self.assertEqual(res["title"], "Alpha & Beta")
        self.assertEqual(res["exact_installs"], 20100)
        self.assertEqual(res["age_days"], 201)
        self.assertAlmostEqual(res["daily_avg"], 100.0)
        self.assertTrue(res["is_newcomer"])
        self.assertIsNone(res["anomaly_reason"])

    def test_flags_relisted_legacy_app_date_reset(self):
        html = _sample_html(
            dl_label="10M+",
            exact_installs=10437065,
            released="Nov 9, 2026",
            updated="Nov 9, 2026",
        )
        res = parse_play_detail_html(html, "com.example.legacy", as_of=date(2026, 12, 19))
        self.assertEqual(res["anomaly_reason"], "relist_or_date_reset")
        self.assertIsNone(res["daily_avg"])
        self.assertFalse(res["is_newcomer"])

    def test_small_brand_new_app_same_day_is_not_flagged(self):
        html = _sample_html(
            dl_label="1K+",
            exact_installs=2350,
            released="Nov 2, 2026",
            updated="Nov 2, 2026",
        )
        res = parse_play_detail_html(html, "com.example.fresh", as_of=date(2026, 12, 19))
        self.assertIsNone(res["anomaly_reason"])
        self.assertTrue(res["is_newcomer"])
        self.assertEqual(res["age_days"], 47)
        self.assertAlmostEqual(res["daily_avg"], 50.0)

    def test_parse_query_specs_defaults_and_overrides(self):
        specs = parse_query_specs("pdf scanner,photo stamp:BR,file tool:MX:es_MX")
        self.assertEqual(
            specs,
            [
                ("pdf scanner", "US", "en_US"),
                ("photo stamp", "BR", "pt_BR"),
                ("file tool", "MX", "es_MX"),
            ],
        )

    def test_render_markdown_includes_caveats_and_own_rank(self):
        sample_app = parse_play_detail_html(
            _sample_html(exact_installs=5000, released="Oct 1, 2026", updated="Dec 1, 2026"),
            "com.example.own",
            as_of=date(2026, 12, 19),
        )
        report = {
            "as_of": "2026-12-19",
            "newcomer_months": 24,
            "own_pkg": "com.example.own",
            "own_detail": sample_app,
            "queries": [
                {
                    "query": "example tool",
                    "gl": "US",
                    "hl": "en_US",
                    "total_fetched": 20,
                    "own_rank": 7,
                    "top": [{"rank": 1, "serp_title": "Demo Utility App", **sample_app}],
                }
            ],
            "newcomers": [sample_app],
            "anomalies": [],
            "all_apps": [sample_app],
            "caveats": ["公开数据无法剥离买量成分。"],
        }
        md = render_markdown(report)
        self.assertIn("自有包排名: #7", md)
        self.assertIn("com.example.own", md)
        self.assertIn("公开数据无法剥离买量成分。", md)


if __name__ == "__main__":
    unittest.main()

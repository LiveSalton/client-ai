import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "skills/wilder-mode/scripts"
sys.path.insert(0, str(SCRIPTS))
import catalog  # noqa: E402


class WilderModeRouterTests(unittest.TestCase):
    def test_exhaustive_taxonomy_coverage(self):
        routing = json.loads((REPO / "skills/wilder-mode/routing.json").read_text(encoding="utf-8"))
        self.assertEqual(0, catalog.run_strict_check(routing))

    def test_golden_market_research_beats_generic_aso(self):
        res = catalog.search_skills(["赛道", "市场调研"], limit=5, cwd=Path("/tmp"))
        names = [r["name"] for r in res["results"]]
        self.assertEqual("wilder-market-research", names[0])
        self.assertNotIn("aso", names)

    def test_golden_daily_store_query(self):
        res = catalog.search_skills(["GA4", "退款", "评论"], limit=5, cwd=Path("/tmp"))
        self.assertEqual("wilder-store-aso", res["results"][0]["name"])

    def test_harmonyos_removed_from_routing_and_skills(self):
        routing = json.loads((REPO / "skills/wilder-mode/routing.json").read_text(encoding="utf-8"))
        self.assertNotIn("harmonyos", routing["domains"]["engineering"])
        for name in (
            "harmonyos-dev",
            "harmonyos-design",
            "harmonyos-review",
            "review-harmonyos-design",
            "deveco-cli",
        ):
            self.assertFalse((REPO / "skills" / name).exists(), name)

    def test_all_skills_auto_invocable_and_visible_by_default(self):
        idx = json.loads((REPO / "skills/wilder-mode/skills-index.json").read_text(encoding="utf-8"))
        self.assertEqual([], [e["name"] for e in idx if e.get("explicit_only")])
        res = catalog.search_skills(["reframe"], limit=5, cwd=Path("/tmp"))
        self.assertEqual("reframe", res["results"][0]["name"])
        res_kw = catalog.search_skills(["adversarial", "blind"], limit=10, cwd=Path("/tmp"))
        self.assertIn("interrogate", [r["name"] for r in res_kw["results"]])

    def test_unmounted_skill_returns_canonical_path(self):
        res = catalog.search_skills(["flutter-mobile-development"], limit=3, cwd=Path("/tmp"))
        self.assertTrue(res["results"])
        self.assertEqual(
            str(REPO / "skills/flutter-mobile-development/SKILL.md"),
            res["results"][0]["path"],
        )

    def test_no_appeeky_paid_mcp_lockin_in_skills(self):
        import re
        banned = re.compile(r"appeeky|aso_full_audit|get_downloads_to_top|get_market_movers|/v1/connect/metrics", re.I)
        leaks = []
        for md in sorted((REPO / "skills").glob("*/SKILL.md")):
            if banned.search(md.read_text(encoding="utf-8")):
                leaks.append(md.parent.name)
        self.assertEqual([], leaks, f"Paid Appeeky MCP/API lock-in remained in: {leaks}")

    def test_crash_and_rating_drop_routes_to_closed_loop_skills(self):
        res = catalog.search_skills(["掉分", "闪退"], limit=5, cwd=Path("/tmp"))
        names = [r["name"] for r in res["results"]]
        self.assertIn("crash-analytics", names)
        self.assertTrue({"wilder-android-perf", "wilder-store-aso"} & set(names), names)


if __name__ == "__main__":
    unittest.main()

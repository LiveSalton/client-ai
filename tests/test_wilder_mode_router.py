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
        self.assertEqual("wilder-store-aso-work-flow", res["results"][0]["name"])

    def test_harmonyos_hard_gate_blocks_flutter_and_android(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pubspec.yaml").write_text("name: demo\n")
            res = catalog.search_skills(["design", "review"], limit=20, cwd=root)
            for row in res["results"]:
                self.assertFalse(row["name"].startswith("harmonyos-"))
                self.assertNotEqual("deveco-cli", row["name"])

            res_android = catalog.search_skills(["design", "review"], platform="android", limit=20, cwd=Path("/tmp"))
            for row in res_android["results"]:
                self.assertFalse(row["name"].startswith("harmonyos-"))
                self.assertNotEqual("deveco-cli", row["name"])

    def test_harmonyos_allowed_when_marker_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "build-profile.json5").write_text("{}\n")
            res = catalog.search_skills(["ArkUI", "design"], limit=10, cwd=root)
            names = [r["name"] for r in res["results"]]
            self.assertIn("harmonyos-design", names)

    def test_explicit_only_hidden_by_default(self):
        res = catalog.search_skills(["principle"], limit=10, cwd=Path("/tmp"))
        self.assertTrue(all(not r["explicit_only"] for r in res["results"]))

    def test_unmounted_skill_returns_canonical_path(self):
        res = catalog.search_skills(["flutter-drift-persistence-engineering"], limit=3, cwd=Path("/tmp"))
        self.assertTrue(res["results"])
        self.assertEqual(
            str(REPO / "skills/flutter-drift-persistence-engineering/SKILL.md"),
            res["results"][0]["path"],
        )


if __name__ == "__main__":
    unittest.main()

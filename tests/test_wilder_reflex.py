import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "skills/wilder-mode/scripts"
sys.path.insert(0, str(SCRIPTS))
import reflex  # noqa: E402


class WilderReflexTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.queue = self.root / "queue.jsonl"
        self.ledger = self.root / "ledger.json"
        self.habits = self.root / "operator-habits.json"
        self.telemetry = self.root / "events.jsonl"
        self.routing = REPO / "skills/wilder-mode/routing.json"

    def test_sanitizes_paths_tokens_and_project_ids(self):
        proj = self.root / "app"
        (proj / "android/app").mkdir(parents=True)
        (proj / "android/app/build.gradle.kts").write_text('applicationId = "com.secret.demoapp"\n')
        res = reflex.add_item(
            kind="routing_miss",
            target="skills/wilder-mode/routing.json#synonyms",
            evidence="Failed in /Users/alice/work with com.secret.demoapp and Bearer abc.def.ghi",
            project_root=proj,
            queue_path=self.queue,
            ledger_path=self.ledger,
            routing_path=self.routing,
        )
        ev = res["item"]["evidence"]
        self.assertNotIn("/Users/alice", ev)
        self.assertNotIn("com.secret.demoapp", ev)
        self.assertNotIn("abc.def.ghi", ev)

    def test_dedup_and_rejected_fingerprint_suppression(self):
        r1 = reflex.add_item(
            kind="routing_miss",
            target="routing.json#synonyms",
            evidence="Query missed target skill",
            queue_path=self.queue,
            ledger_path=self.ledger,
            routing_path=self.routing,
        )
        r2 = reflex.add_item(
            kind="routing_miss",
            target="routing.json#synonyms",
            evidence="Query missed target skill",
            queue_path=self.queue,
            ledger_path=self.ledger,
            routing_path=self.routing,
        )
        self.assertEqual("added", r1["status"])
        self.assertEqual("deduped", r2["status"])
        self.assertEqual(2, r2["item"]["seen_count"])

        reflex.decide_item(r1["item"]["id"], "rejected", queue_path=self.queue, ledger_path=self.ledger)
        r3 = reflex.add_item(
            kind="routing_miss",
            target="routing.json#synonyms",
            evidence="Query missed target skill",
            queue_path=self.queue,
            ledger_path=self.ledger,
            routing_path=self.routing,
        )
        self.assertEqual("suppressed_rejected", r3["status"])

    def test_read_only_upstream_reroutes_to_routing_json(self):
        custom_routing = self.root / "routing.json"
        custom_routing.write_text(json.dumps({"read_only_upstream": ["upstream-demo"]}), encoding="utf-8")
        res = reflex.add_item(
            kind="skill_gap",
            target="skills/upstream-demo/SKILL.md",
            evidence="Keep upstream scoped",
            queue_path=self.queue,
            ledger_path=self.ledger,
            routing_path=custom_routing,
        )
        self.assertEqual("skills/wilder-mode/routing.json#conflicts", res["item"]["target"])
        self.assertIn("read_only_upstream", res["item"]["note"])

    def test_g1_g5_and_60_day_decay_and_habit_cap(self):
        with self.assertRaises(ValueError):
            reflex.add_item(kind="habit", target="x", evidence="", queue_path=self.queue, ledger_path=self.ledger, routing_path=self.routing)

        old = datetime.now(timezone.utc) - timedelta(days=65)
        r = reflex.add_item(
            kind="routing_miss",
            target="routing.json#synonyms",
            evidence="Stale single hit",
            queue_path=self.queue,
            ledger_path=self.ledger,
            routing_path=self.routing,
            now=old,
        )
        with self.assertRaises(ValueError):
            reflex.decide_item(r["item"]["id"], "accepted", g5_passed=False, queue_path=self.queue, ledger_path=self.ledger)

        self.telemetry.write_text(
            json.dumps({"event": "route_zero_hit", "query": ["foo", "bar"]}) + "\n"
            + json.dumps({"event": "route_zero_hit", "query": ["foo", "bar"]}) + "\n"
        )
        sw = reflex.sweep(queue_path=self.queue, ledger_path=self.ledger, habits_path=self.habits, telemetry_path=self.telemetry)
        self.assertEqual([r["item"]["id"]], sw["stale_archived"])
        self.assertEqual({"foo bar": 2}, sw["repeated_zero_hits"])

        for i in range(reflex.MAX_HABITS):
            reflex.add_habit(habit_id=f"h-{i}", scope="global", rule=f"rule {i}", source="test", habits_path=self.habits)
        with self.assertRaises(ValueError):
            reflex.add_habit(habit_id="h-over", scope="global", rule="overflow", source="test", habits_path=self.habits)


if __name__ == "__main__":
    unittest.main()

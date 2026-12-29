import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "skills/wilder-mode/scripts"
sys.path.insert(0, str(SCRIPTS))
import tree_audit  # noqa: E402


class TreeAuditTests(unittest.TestCase):
    def test_codex_ignores_world_state_and_developer_dumps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cx = root / "codex"
            cx.mkdir()
            now_iso = datetime.now(timezone.utc).isoformat()
            lines = [
                # MUST BE IGNORED (system prompt catalog dumps)
                {"type": "world_state", "timestamp": now_iso, "payload": {"skills": "skills/ua-campaign/SKILL.md skills/monetization-strategy/SKILL.md"}},
                {"type": "response_item", "timestamp": now_iso, "payload": {"type": "message", "role": "developer", "content": "skills/ab-test-store-listing/SKILL.md"}},
                # MUST BE COUNTED (tool read + user $invocation, deduped per session)
                {"type": "response_item", "timestamp": now_iso, "payload": {"type": "custom_tool_call", "name": "exec", "input": "cat skills/wilder-market-research/SKILL.md"}},
                {"type": "response_item", "timestamp": now_iso, "payload": {"type": "function_call", "name": "read", "arguments": "skills/wilder-market-research/scripts/ios_market_probe.py"}},
                {"type": "response_item", "timestamp": now_iso, "payload": {"type": "message", "role": "user", "content": "use $tdd here"}},
                {"type": "response_item", "timestamp": now_iso, "payload": {"type": "message", "role": "user", "content": "<skill>\n<name>poteto-help</name>\n| Row | `/bro` `/monetization-strategy` |\n</skill>"}},
            ]
            (cx / "s1.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n")
            rep = tree_audit.build_report(ag_dir=None, codex_dir=cx, telemetry_file=None)
            by_name = {s["name"]: s for s in rep["skills"]}
            self.assertEqual(0, by_name["ua-campaign"]["codex_sessions"])
            self.assertEqual(0, by_name["monetization-strategy"]["codex_sessions"])
            self.assertEqual(0, by_name["ab-test-store-listing"]["codex_sessions"])
            self.assertEqual(1, by_name["poteto-help"]["codex_sessions"])
            self.assertEqual(0, by_name["bro"]["codex_sessions"])
            self.assertEqual(1, by_name["wilder-market-research"]["codex_sessions"])
            self.assertEqual(1, by_name["tdd"]["codex_sessions"])

    def test_antigravity_counts_user_skill_and_planner_tool_calls_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / "ag/c1/.system_generated/logs/transcript.jsonl"
            log.parent.mkdir(parents=True)
            now = datetime.now(timezone.utc)
            old = now - timedelta(days=120)
            lines = [
                {"type": "USER_INPUT", "created_at": now.isoformat(), "content": "<SKILL> /Users/x/skills/reframe/SKILL.md </SKILL>"},
                {"type": "PLANNER_RESPONSE", "created_at": old.isoformat(), "tool_calls": [{"Path": "/Users/x/skills/seasonal-aso/SKILL.md"}]},
                {"type": "GENERIC", "created_at": now.isoformat(), "content": "skills/tdd/SKILL.md"},
            ]
            log.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
            rep = tree_audit.build_report(ag_dir=root / "ag", codex_dir=None, telemetry_file=None, now=now)
            by_name = {s["name"]: s for s in rep["skills"]}
            self.assertEqual(1, by_name["reframe"]["antigravity_sessions"])
            self.assertEqual("active", by_name["reframe"]["status"])
            self.assertFalse(by_name["reframe"]["prune_candidate"])
            self.assertEqual("dormant", by_name["seasonal-aso"]["status"])
            self.assertTrue(by_name["seasonal-aso"]["prune_candidate"])
            self.assertEqual(0, by_name["tdd"]["antigravity_sessions"])

    def test_pinned_and_agent_bound_never_prune_candidates(self):
        rep = tree_audit.build_report(ag_dir=None, codex_dir=None, telemetry_file=None)
        for sk in rep["skills"]:
            if sk["pinned"] or sk["agent_roles"] or sk["name"].startswith("wilder-"):
                self.assertFalse(sk["prune_candidate"], f"{sk['name']} should not be flagged")

    def test_render_html_self_contained_no_transcript_leak(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cx = root / "codex"
            cx.mkdir()
            secret = "SUPER_SECRET_CONVERSATION_PHRASE_XYZ"
            (cx / "s1.jsonl").write_text(
                json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user", "content": f"{secret} $tdd"}}) + "\n"
            )
            rep = tree_audit.build_report(ag_dir=None, codex_dir=cx, telemetry_file=None)
            out = tree_audit.render_html(rep, root / "dash.html")
            html = out.read_text(encoding="utf-8")
            self.assertIn("client-ai 技能树与使用热度看板", html)
            self.assertIn("wilder-market-research", html)
            self.assertNotIn(secret, html)

    def test_chinese_summaries_cover_all_indexed_skills(self):
        import re
        idx = json.loads((REPO / "skills/wilder-mode/skills-index.json").read_text(encoding="utf-8"))
        zh = json.loads((REPO / "skills/wilder-mode/skill-summaries-zh.json").read_text(encoding="utf-8"))
        missing = [e["name"] for e in idx if not zh.get(e["name"], "").strip()]
        no_cjk = [k for k, v in zh.items() if not re.search(r"[\u4e00-\u9fff]", str(v))]
        self.assertEqual([], missing, f"Missing Chinese summaries: {missing}")
        self.assertEqual([], no_cjk, f"Summaries missing Chinese text: {no_cjk}")
        rep = tree_audit.build_report(ag_dir=None, codex_dir=None, telemetry_file=None)
        self.assertTrue(all(sk["summary_zh"] for sk in rep["skills"]))

    def test_lru_capacity_evaluation_orders_mru_to_lru_and_exempts_protected_or_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cx = root / "codex"
            cx.mkdir()
            now = datetime(2026, 12, 28, 8, 0, tzinfo=timezone.utc)
            older = (now - timedelta(days=10)).isoformat()
            newest = (now - timedelta(hours=1)).isoformat()
            (cx / "s1.jsonl").write_text(
                json.dumps({"type": "response_item", "timestamp": older, "payload": {"type": "message", "role": "user", "content": "run $aso-audit"}}) + "\n"
                + json.dumps({"type": "response_item", "timestamp": newest, "payload": {"type": "message", "role": "user", "content": "run $reframe"}}) + "\n"
            )
            rep = tree_audit.build_report(ag_dir=None, codex_dir=cx, telemetry_file=None, lru_capacity=100, now=now)
            lru = rep["lru"]
            by_name = {s["name"]: s for s in rep["skills"]}
            self.assertEqual(100, lru["capacity"])
            self.assertEqual(max(0, lru["total"] - 100), lru["evict_count"])
            self.assertEqual(1, by_name["reframe"]["lru_rank"])
            self.assertEqual(2, by_name["aso-audit"]["lru_rank"])
            self.assertEqual(10, by_name["aso-audit"]["lru_idle_days"])
            for s in rep["skills"]:
                if s["lru_evict"]:
                    self.assertFalse(s["lru_exempt"], f"exempt skill {s['name']} must never be auto-evicted")
                    self.assertFalse(s["name"].startswith("wilder-"))
                    self.assertEqual([], s["agent_roles"])


if __name__ == "__main__":
    unittest.main()

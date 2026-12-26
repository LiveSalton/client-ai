import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "skills/wilder-mode/scripts"
sys.path.insert(0, str(SCRIPTS))
import prune_skills  # noqa: E402
import tree_audit  # noqa: E402


def _make_fixture_repo(root: Path) -> None:
    (root / "skills/wilder-mode").mkdir(parents=True)
    (root / "skills/wilder-mode/SKILL.md").write_text("---\nname: wilder-mode\ndescription: root\n---\n")
    (root / "skills/demo-unused").mkdir(parents=True)
    (root / "skills/demo-unused/SKILL.md").write_text("---\nname: demo-unused\ndescription: unused\n---\n")
    (root / "skills/demo-bound").mkdir(parents=True)
    (root / "skills/demo-bound/SKILL.md").write_text("---\nname: demo-bound\ndescription: bound\n---\n")
    (root / "skills/wilder-mode/routing.json").write_text(
        json.dumps(
            {
                "pinned_global": ["wilder-mode", "demo-unused"],
                "compat_extra": [],
                "read_only_upstream": [],
                "domains": {"growth": {"acquisition-seo-content": {"skills": ["demo-unused", "demo-bound"]}}},
                "conflicts": [{"id": "c1", "skills": ["demo-unused"], "prefer": "demo-unused"}],
                "agents": {"product": {"include_skills": ["demo-bound"], "exclude_skills": [], "conditional_platform_domains": []}},
            },
            indent=2,
        )
    )
    (root / "skills/wilder-mode/skill-summaries-zh.json").write_text(
        json.dumps({"wilder-mode": "总管家", "demo-unused": "未用演示", "demo-bound": "绑定演示"}, ensure_ascii=False)
    )
    (root / "evolution").mkdir(parents=True)
    (root / "evolution/deleted-skills-log.json").write_text(json.dumps({"schema_version": 1, "records": []}))


class PruneSkillsTests(unittest.TestCase):
    def test_recommendation_levels(self):
        base = {"sessions": 0, "status": "never", "pinned": False, "agent_roles": [], "project_scoped": False, "last_used": None}
        self.assertEqual("protected", tree_audit.classify_recommendation({**base, "name": "wilder-mode", "domain": "core/orchestration"})[0])
        self.assertEqual("keep", tree_audit.classify_recommendation({**base, "name": "tdd", "domain": "engineering/code-quality-review", "sessions": 3, "status": "active", "last_used": "2026-12-26"})[0])
        self.assertEqual("recommended_remove", tree_audit.classify_recommendation({**base, "name": "cold-email", "domain": "growth/acquisition-seo-content"})[0])
        self.assertEqual("review", tree_audit.classify_recommendation({**base, "name": "statechart", "domain": "engineering/architecture-design"})[0])

    def test_delete_cleans_dir_routing_zh_and_logs_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_fixture_repo(root)
            res = prune_skills.delete_skills(["demo-unused"], repo_root=root, skip_relink=True)
            self.assertEqual(["demo-unused"], res["deleted"])
            self.assertFalse((root / "skills/demo-unused").exists())
            routing = json.loads((root / "skills/wilder-mode/routing.json").read_text())
            self.assertNotIn("demo-unused", routing["pinned_global"])
            self.assertNotIn("demo-unused", routing["domains"]["growth"]["acquisition-seo-content"]["skills"])
            self.assertNotIn("prefer", routing["conflicts"][0])
            zh = json.loads((root / "skills/wilder-mode/skill-summaries-zh.json").read_text())
            self.assertNotIn("demo-unused", zh)
            log = json.loads((root / "evolution/deleted-skills-log.json").read_text())
            self.assertEqual(1, len(log["records"]))
            self.assertIn("checkout", log["records"][0]["restore_cmd"])

    def test_blocks_protected_agent_bound_and_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_fixture_repo(root)
            with self.assertRaises(ValueError):
                prune_skills.delete_skills(["wilder-mode"], repo_root=root, skip_relink=True)
            with self.assertRaises(ValueError):
                prune_skills.delete_skills(["demo-bound"], repo_root=root, skip_relink=True)
            with self.assertRaises(ValueError):
                prune_skills.delete_skills(["../outside"], repo_root=root, skip_relink=True)

    def test_http_server_rejects_invalid_csrf_token(self):
        import threading
        import urllib.error
        import urllib.request
        from http.server import ThreadingHTTPServer

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_fixture_repo(root)
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), prune_skills._make_handler("good-token", root))
            port = httpd.server_address[1]
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            try:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/delete",
                    data=json.dumps({"skills": ["demo-unused"]}).encode("utf-8"),
                    headers={"Content-Type": "application/json", "X-Prune-Token": "wrong"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req, timeout=5)
                self.assertEqual(403, ctx.exception.code)
                self.assertTrue((root / "skills/demo-unused").exists())
            finally:
                httpd.shutdown()
                httpd.server_close()


if __name__ == "__main__":
    unittest.main()

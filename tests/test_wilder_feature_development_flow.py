"""Behavior checks in disposable projects; no real app builds or approval claims."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / "skills/wilder-app-develop-work-flow"
SCRIPT = SKILL / "scripts/feature_flow.py"
spec = importlib.util.spec_from_file_location("feature_flow", SCRIPT)
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


class FeatureFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.doc = json.loads((SKILL / "assets/feature-flow.template.json").read_text())
        self.doc["feature_id"] = "camera-settings"
        self.doc["scope"].update(requirements_file="requirements.md", acceptance_ids=["AC1", "AC2"])
        for path in ("requirements.md", "web/index.html", "web/theme.css", "browser-check.md"):
            self.file(path, "fixture: " + path)
        self.doc["design"].update(
            entry="web/index.html", preview_url="http://localhost:4173/",
            files=["web/theme.css"], contract="contract.json", preview_evidence=["browser-check.md"],
            checks=[self.check(i) for i in ("interactions", "states", "responsive")])
        bindings = {"web": "web/theme.css::surface"}
        for platform, suffix in (("android", "kt"), ("ios", "swift"), ("flutter", "dart")):
            self.file(platform + "/theme." + suffix, "theme fixture")
            bindings[platform] = platform + "/theme." + suffix + "::surface"
        self.contract = {
            "components": [{"id": "settings", "reuse": "existing panel", "states": ["default", "error"], "bindings": bindings}],
            "tokens": [{"id": "surface", "kind": "color", "canonical": "#123456FF", "bindings": bindings}],
            "icons": [],
            "validation_matrix": {"viewports": [{"width": 320, "height": 568}, {"width": 430, "height": 932}],
                                  "font_scales": [1, 1.6], "themes": ["light"], "locales": ["zh", "en"]}}
        self.save_contract()

    def file(self, path, content):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        return p

    @staticmethod
    def check(ident):
        return {"id": ident, "status": "pass", "evidence": "fixture evidence only"}

    def save_contract(self):
        self.file("contract.json", json.dumps(self.contract))

    def errors(self, stage, doc=None):
        gate = flow.Gate(self.root)
        gate.check(self.doc if doc is None else doc, stage)
        return gate.errors

    def approve(self):
        gate = flow.Gate(self.root)
        targets, contract = gate.web(self.doc)
        self.assertEqual([], gate.errors)
        snap = gate.snapshot(self.doc, targets, contract)
        self.doc["design"]["snapshot"] = snap
        self.doc["design"]["approval"] = {"by": "user", "quote": "SIMULATED user approval for this fixture",
                                           "evidence": "fixture conversation reference", "design_digest": snap["digest"]}

    def implement(self):
        for target in flow.PLATFORMS:
            path = self.file(target + "/feature.txt", "client fixture")
            files = [str(path.relative_to(self.root))]
            gate = flow.Gate(self.root)
            digest = gate.digest(gate.file_hashes(gate.source_paths(self.doc, target, files)))
            self.doc["implementation"][target].update(
                files=files, design_digest=self.doc["design"]["snapshot"]["digest"], source_digest=digest,
                checks=[self.check("AC1")], parity={k: {"status": "pass", "evidence": "fixture parity"} for k in flow.PARITY})

    def test_web_can_be_checked_before_approval_but_client_cannot(self):
        self.assertEqual([], self.errors("web"))
        self.assertTrue(self.errors("design"))
        self.assertTrue(self.errors("implementation"))

    def test_empty_template_is_blocked(self):
        blank = json.loads((SKILL / "assets/feature-flow.template.json").read_text())
        self.assertTrue(self.errors("web", blank))

    def test_current_user_approval_allows_design_not_missing_clients(self):
        self.approve()
        self.assertEqual([], self.errors("design"))
        self.assertTrue(self.errors("implementation"))

    def test_design_or_scope_change_invalidates_approval(self):
        self.approve()
        self.file("web/theme.css", "changed theme")
        self.assertTrue(any("stale" in e for e in self.errors("design")))
        self.approve()
        self.doc["scope"]["acceptance_ids"].append("AC3")
        self.assertTrue(any("stale" in e for e in self.errors("design")))

    def test_preview_server_restart_does_not_repeat_design_approval(self):
        self.approve()
        self.doc["design"]["preview_url"] = "http://localhost:4174/"
        self.file("browser-check.md", "refreshed check for unchanged design")
        self.assertEqual([], self.errors("design"))

    def test_web_bindings_are_frozen_even_if_omitted_from_design_files(self):
        for group, path in (("components", "web/action.js"), ("tokens", "web/colors.css")):
            with self.subTest(group=group):
                self.file(path, "initial content")
                self.contract[group][0]["bindings"]["web"] = path + "::symbol"
                self.save_contract()
                self.approve()
                self.assertEqual([], self.errors("design"))
                self.file(path, "changed content after review")
                self.assertTrue(any("stale" in error for error in self.errors("design")))

    def test_implicit_platform_exclusion_is_blocked(self):
        self.doc["scope"]["platforms"]["ios"] = {"required": False}
        self.assertTrue(any("exclusion" in e for e in self.errors("web")))
        self.doc["scope"]["platforms"]["ios"].update(reason="user requested Android and Flutter", user_evidence="fixture scope")
        self.assertEqual([], self.errors("web"))

    def test_ai_cannot_be_recorded_as_user(self):
        self.approve()
        self.doc["design"]["approval"]["by"] = "agent"
        self.assertTrue(self.errors("design"))

    def test_real_client_bindings_required_after_design(self):
        self.approve()
        self.implement()
        self.assertEqual([], self.errors("implementation"))
        (self.root / "ios/theme.swift").unlink()
        self.assertTrue(self.errors("implementation"))

    def test_implementation_and_acceptance_are_separate(self):
        self.approve()
        self.implement()
        self.assertEqual([], self.errors("implementation"))
        self.assertTrue(self.errors("acceptance"))
        for target, item in self.doc["implementation"].items():
            self.file(target + "/runtime.md", "simulated runtime record, not actual device evidence")
            item.update(runtime_evidence=[target + "/runtime.md"], runtime_source_digest=item["source_digest"],
                        runtime_checks=[self.check("AC1"), self.check("AC2")])
        self.assertEqual([], self.errors("acceptance"))
        self.file("android/theme.kt", "theme changed after acceptance")
        self.assertTrue(any("stale" in e for e in self.errors("acceptance")))

    def test_missing_mapping_and_invalid_color_block_web(self):
        self.contract["tokens"][0]["bindings"] = {"web": "web/theme.css::surface"}
        self.contract["tokens"][0]["canonical"] = "blue"
        self.save_contract()
        self.assertTrue(self.errors("web"))

    def test_icon_change_invalidates_snapshot(self):
        icon = {"id": "camera", "source": "fixture original source with license"}
        for target in ("web", *flow.PLATFORMS):
            self.file(target + "/icon.svg", "fixture vector")
            icon[target] = {"path": target + "/icon.svg", "variant": "template"}
        self.contract["icons"] = [icon]
        self.save_contract()
        self.approve()
        self.file("ios/icon.svg", "changed icon")
        self.assertTrue(any("stale" in e for e in self.errors("design")))

    def test_external_symlink_is_blocked(self):
        with tempfile.TemporaryDirectory() as external:
            p = Path(external) / "outside.md"
            p.write_text("external")
            (self.root / "linked.md").symlink_to(p)
            self.doc["scope"]["requirements_file"] = "linked.md"
            self.assertTrue(any("escapes" in e for e in self.errors("web")))

    def test_theme_map_covers_all_supported_themes(self):
        self.contract["tokens"][0]["canonical"] = {"light": "#FFFFFFFF"}
        self.contract["validation_matrix"]["themes"] = ["light", "dark"]
        self.save_contract()
        self.assertTrue(any("theme" in e for e in self.errors("web")))

    def test_existing_linker_discovers_and_distributes_skill_and_roles(self):
        result = subprocess.run([sys.executable, str(REPO / "skills/link-client-skills"),
                                 "--project-root", str(self.root),
                                 "--skills", "wilder-app-develop-work-flow", "--codex-agents", "all"],
                                capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        target = self.root / ".agents/skills/wilder-app-develop-work-flow"
        self.assertTrue(target.is_symlink())
        self.assertEqual(SKILL, target.resolve())
        for role in ("product", "designer", "coder", "reviewer"):
            target = self.root / ".codex/agents" / (role + ".toml")
            self.assertEqual(REPO / "agents/codex" / (role + ".toml"), target.resolve())

    def test_cli_init_snapshot_revoke_and_digests(self):
        def cli(*args):
            return subprocess.run([sys.executable, str(SCRIPT), *args, "--root", str(self.root), "--manifest", "flow.json"],
                                  capture_output=True, text=True)
        self.assertEqual(0, cli("init").returncode)
        self.assertEqual(2, cli("init").returncode)
        self.assertEqual(1, cli("check", "--stage", "web").returncode)
        self.approve()
        self.implement()
        self.file("flow.json", json.dumps(self.doc))
        self.assertEqual(0, cli("check", "--stage", "implementation").returncode)
        current = cli("implementation-digest", "--platform", "android")
        self.assertEqual(0, current.returncode)
        self.assertEqual(self.doc["implementation"]["android"]["source_digest"], json.loads(current.stdout)["source_digest"])
        self.assertEqual(0, cli("snapshot").returncode)
        self.assertIsNone(json.loads((self.root / "flow.json").read_text())["design"]["approval"])
        self.assertEqual(1, cli("check", "--stage", "design").returncode)


if __name__ == "__main__":
    unittest.main()

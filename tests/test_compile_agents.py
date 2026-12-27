import copy
import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "skills/wilder-mode/scripts"
sys.path.insert(0, str(SCRIPTS))
import compile_agents  # noqa: E402


class CompileAgentsTests(unittest.TestCase):
    def test_compiled_tomls_are_current_and_valid(self):
        ok, errors, changed = compile_agents.compile_all(write=False)
        self.assertTrue(ok, errors)
        self.assertEqual([], changed)

    def test_idempotent_render(self):
        routing = json.loads((REPO / "skills/wilder-mode/routing.json").read_text(encoding="utf-8"))
        for role, cfg in routing["agents"].items():
            a, errs_a = compile_agents.render_role(role, cfg, routing, REPO)
            b, errs_b = compile_agents.render_role(role, cfg, routing, REPO)
            self.assertEqual([], errs_a)
            self.assertEqual([], errs_b)
            self.assertEqual(a, b)

    def test_guarded_platform_skill_rejected_in_include_skills(self):
        routing = json.loads((REPO / "skills/wilder-mode/routing.json").read_text(encoding="utf-8"))
        test_routing = copy.deepcopy(routing)
        test_routing["domains"]["engineering"]["customos"] = {
            "requires_platform": ["customos"],
            "skills": ["customos-dev"],
        }
        bad_cfg = copy.deepcopy(test_routing["agents"]["coder"])
        bad_cfg["include_skills"].append("customos-dev")
        _, errors = compile_agents.render_role("coder", bad_cfg, test_routing, REPO)
        self.assertTrue(any("guarded platform skill" in e for e in errors))

    def test_unallowlisted_external_plugin_rejected(self):
        routing = json.loads((REPO / "skills/wilder-mode/routing.json").read_text(encoding="utf-8"))
        bad_cfg = copy.deepcopy(routing["agents"]["product"])
        bad_cfg["plugin_skills"].append("unknown-plugin:fake-skill")
        _, errors = compile_agents.render_role("product", bad_cfg, routing, REPO)
        self.assertTrue(any("not in routing.external_plugins" in e for e in errors))


if __name__ == "__main__":
    unittest.main()

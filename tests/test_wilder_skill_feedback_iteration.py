"""Audit regressions in disposable projects; never execute audited Python code."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(os.environ.get("SKILL_AUDIT_SCRIPT", str(
    Path(__file__).resolve().parents[1] /
    "skills/wilder-skill-iteration-work-flow/scripts/audit_skill.py")))
spec = importlib.util.spec_from_file_location("skill_audit", SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class SkillAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.skill = self.root / ".agents/skills/sample"
        self.skill.mkdir(parents=True)
        (self.skill / "SKILL.md").write_text(
            "---\nname: sample\ndescription: A sample skill\n---\n", encoding="utf-8")

    def test_project_local_skill_cannot_bypass_identifier_scan(self):
        gradle = self.root / "android/app/build.gradle"
        gradle.parent.mkdir(parents=True)
        gradle.write_text('applicationId "org.fixture.privateapp"')
        (self.skill / "reference.md").write_text("Use org.fixture.privateapp")
        tokens = audit.collect_project_identifiers(self.root, self.skill)
        errors, _, _ = audit.audit_skill(self.skill, tokens)
        self.assertTrue(any("Project-specific leak" in error for error in errors))

    def test_nonexistent_project_root_is_input_error(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "--skill", str(self.skill),
                                 "--project-root", str(self.root / "missing")],
                                capture_output=True, text=True)
        self.assertEqual(2, result.returncode)
        self.assertNotIn('"status": "PASS"', result.stdout)

    def test_syntax_check_neither_executes_nor_writes_cache(self):
        script = self.skill / "example.py"
        script.write_text("raise RuntimeError('must not execute')\n")
        before = set(self.skill.rglob("*"))
        self.assertEqual([], audit.audit_skill(self.skill, {})[0])
        self.assertEqual(before, set(self.skill.rglob("*")))
        script.write_text("def broken(:\n")
        self.assertTrue(any("Python syntax error" in error
                            for error in audit.audit_skill(self.skill, {})[0]))

    def test_project_link_resolves_to_canonical_source(self):
        source = self.root / "shared/sample"
        source.parent.mkdir()
        self.skill.rename(source)
        self.skill.symlink_to(source, target_is_directory=True)
        _, canonical = audit.resolve_skill_dir("sample", self.root)
        self.assertEqual(source.resolve(), canonical)


if __name__ == "__main__":
    unittest.main()

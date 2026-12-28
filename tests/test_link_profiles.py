import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LINKER = REPO / "skills/link-client-skills"


class LinkProfilesTests(unittest.TestCase):
    def _run_linker(self, home: Path, *args: str) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env["HOME"] = str(home)
        return subprocess.run(
            [sys.executable, str(LINKER), *args],
            env=env,
            capture_output=True,
            text=True,
        )

    def test_pinned_and_prune_preserve_external_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            codex_dir = home / ".agents/skills"
            ag_dir = home / ".gemini/config/skills"
            ext_dir = Path(tmp) / "external-skill"
            ext_dir.mkdir(parents=True)
            (ext_dir / "SKILL.md").write_text("---\nname: ext\ndescription: ext\n---\n")
            codex_dir.mkdir(parents=True)
            ag_dir.mkdir(parents=True)

            # Create an external symlink, a stale managed symlink, and an unselected managed symlink
            (codex_dir / "external-skill").symlink_to(ext_dir)
            (ag_dir / "wilder-old-deleted").symlink_to(REPO / "skills/wilder-old-deleted")
            (codex_dir / "flutter-caching").symlink_to(REPO / "skills/flutter-caching")

            proc = self._run_linker(home, "--scope", "global", "--profile", "pinned", "--prune")
            self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)

            self.assertTrue((codex_dir / "external-skill").is_symlink())
            self.assertFalse((ag_dir / "wilder-old-deleted").is_symlink())
            self.assertFalse((codex_dir / "flutter-caching").is_symlink())
            self.assertTrue((codex_dir / "wilder-market-research").is_symlink())
            self.assertTrue((home / ".gemini/config/rules/ponytail.md").is_symlink())

    def test_minimal_profile_keeps_ponytail_rule_linked(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            proc = self._run_linker(home, "--scope", "global", "--profile", "minimal", "--prune")
            self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
            codex_links = [p.name for p in (home / ".agents/skills").iterdir()]
            self.assertEqual(["wilder-mode"], codex_links)
            self.assertTrue((home / ".gemini/config/rules/ponytail.md").is_symlink())

    def test_compat_profile_adds_ui_ux_and_impeccable(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            proc = self._run_linker(home, "--scope", "global", "--profile", "compat")
            self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
            self.assertTrue((home / ".agents/skills/ui-ux-pro-max").is_symlink())
            self.assertTrue((home / ".agents/skills/impeccable").is_symlink())

    def test_default_global_profile_mounts_all_skills(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            proc = self._run_linker(home, "--scope", "global")
            self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
            expected = [p.name for p in (REPO / "skills").iterdir() if p.is_dir() and (p / "SKILL.md").is_file()]
            codex_links = [p.name for p in (home / ".agents/skills").iterdir() if p.is_symlink()]
            ag_links = [p.name for p in (home / ".gemini/config/skills").iterdir() if p.is_symlink()]
            self.assertEqual(sorted(expected), sorted(codex_links))
            self.assertEqual(sorted(expected), sorted(ag_links))


if __name__ == "__main__":
    unittest.main()

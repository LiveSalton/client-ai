import json
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SKILLS = REPO / "skills"
SCRIPTS = SKILLS / "wilder-mode/scripts"
sys.path.insert(0, str(SCRIPTS))
import catalog  # noqa: E402
import compile_agents  # noqa: E402


def _strip_fenced_code(md_text: str) -> str:
    return re.sub(r"```.*?```", "", md_text, flags=re.DOTALL)


class ArchitectureContractTests(unittest.TestCase):
    def test_lifecycle_stages_schema_and_strict_check(self):
        routing = json.loads((SKILLS / "wilder-mode/routing.json").read_text(encoding="utf-8"))
        stages = routing.get("lifecycle_stages")
        self.assertIsInstance(stages, list, "routing.json must define machine-readable lifecycle_stages")
        self.assertEqual([1, 2, 3, 4, 5, 6], [s.get("stage") for s in stages])
        installed = {p.name for p in SKILLS.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()}
        for st in stages:
            self.assertTrue(st.get("id") and st.get("title_zh"), st)
            owners = st.get("owners") or []
            companions = st.get("companions") or []
            self.assertTrue(owners, f"stage {st.get('stage')} must have at least one L1 owner")
            for sk in owners + companions:
                self.assertIn(sk, installed, f"lifecycle_stages references missing skill: {sk}")
        # strict-check must also reject a broken lifecycle reference
        broken = json.loads(json.dumps(routing))
        broken["lifecycle_stages"][0]["companions"].append("non-existent-skill-xyz")
        self.assertNotEqual(0, catalog.run_strict_check(broken))

    def test_catalog_chinese_lifecycle_golden_queries(self):
        cases = [
            (["出海", "本地化"], {"localization"}, None),
            (["订阅", "流失"], {"subscription-lifecycle", "retention-optimization"}, None),
            (["开发", "功能", "UI"], {"wilder-app-dev"}, None),
            (["商店", "截图", "图标"], {"screenshot-optimization", "app-icon-optimization"}, None),
            (["提审", "合规"], {"app-store-compliance"}, None),
            (["ASO", "优化", "关键词"], {"wilder-store-aso", "keyword-research"}, None),
            (["差评", "回复"], {"wilder-store-aso", "review-management"}, None),
            (["掉分", "闪退", "1星"], {"crash-analytics", "wilder-android-perf"}, None),
            (["内购", "定价"], {"wilder-iap"}, "wilder-iap"),
            (["被拒", "4.3"], {"app-rejection-recovery", "app-store-compliance"}, None),
        ]
        for query, must_contain, must_be_first in cases:
            with self.subTest(query=query):
                res = catalog.search_skills(query, limit=6, cwd=Path("/tmp"))
                names = [r["name"] for r in res["results"]]
                for expected in must_contain:
                    self.assertIn(expected, names, f"query={query} returned {names}")
                if must_be_first:
                    self.assertEqual(must_be_first, names[0], f"query={query} returned {names}")

    def test_zero_broken_markdown_links_outside_code_fences(self):
        broken = []
        link_re = re.compile(r"\[[^\]]+\]\(([^)#\s]+)")
        for md in sorted(SKILLS.glob("*/SKILL.md")):
            body = _strip_fenced_code(md.read_text(encoding="utf-8", errors="ignore"))
            for m in link_re.finditer(body):
                target = m.group(1).strip()
                if target.startswith(("http://", "https://", "mailto:", "file://", "#")):
                    continue
                if not (md.parent / target).resolve().exists():
                    broken.append(f"{md.parent.name}/SKILL.md -> {target}")
        self.assertEqual([], broken, f"Broken relative markdown links: {broken}")

    def test_retired_router_removed_and_zero_single_project_leaks(self):
        self.assertFalse((SKILLS / "google-play-aso-stack").exists(), "google-play-aso-stack should be retired")
        leak_re = re.compile(r"\b(hiya|wefun)\b", re.I)
        leaks = []
        for fp in sorted((SKILLS / "app-store-review-compliance").rglob("*.md")):
            if leak_re.search(fp.read_text(encoding="utf-8", errors="ignore")):
                leaks.append(str(fp.relative_to(REPO)))
        self.assertEqual([], leaks, f"Single-project brand leak in app-store-review-compliance: {leaks}")
        stale_router = [
            md.parent.name
            for md in sorted(SKILLS.glob("*/SKILL.md"))
            if "aso-router" in md.read_text(encoding="utf-8", errors="ignore")
        ]
        self.assertEqual([], stale_router, f"Stale aso-router references: {stale_router}")

    def test_agent_roles_aligned_with_app_lifecycle(self):
        routing = json.loads((SKILLS / "wilder-mode/routing.json").read_text(encoding="utf-8"))
        agents = routing["agents"]
        for role, cfg in agents.items():
            self.assertNotIn("google-play-aso-stack", cfg["include_skills"], role)
        self.assertTrue({"aso-audit", "category-positioning", "monetization-strategy", "app-store-compliance"}.issubset(set(agents["product"]["include_skills"])))
        self.assertTrue({"screenshot-optimization", "app-icon-optimization", "paywall-optimization"}.issubset(set(agents["designer"]["include_skills"])))
        self.assertIn("wilder-android-perf", agents["coder"]["include_skills"])
        self.assertTrue({"app-store-compliance", "app-store-review-compliance", "crash-analytics", "wilder-android-perf"}.issubset(set(agents["reviewer"]["include_skills"])))
        ok, errors, changed = compile_agents.compile_all(write=False)
        self.assertTrue(ok, errors)
        self.assertEqual([], changed)

    def test_four_pillar_lifecycle_coverage_and_playbook_sync(self):
        routing = json.loads((SKILLS / "wilder-mode/routing.json").read_text(encoding="utf-8"))
        stages = routing.get("lifecycle_stages") or []
        valid_subtrees = {
            f"{d}/{s}"
            for d, subs in (routing.get("domains") or {}).items()
            for s in subs.keys()
        }
        stage_skills = set()
        stage_subtrees = set()
        for st in stages:
            stage_skills.update(st.get("owners") or [])
            stage_skills.update(st.get("companions") or [])
            for sub in st.get("subtrees") or []:
                self.assertIn(sub, valid_subtrees, f"Unknown subtree in stage {st['id']}: {sub}")
                stage_subtrees.add(sub)
        # Design & engineering pillars must be structurally wired via lifecycle_stages
        for req_sub in (
            "design/systems-tokens",
            "engineering/architecture-design",
            "engineering/code-quality-review",
            "engineering/android",
            "engineering/ios",
            "engineering/flutter-dart",
        ):
            self.assertIn(req_sub, stage_subtrees, f"Missing R&D/Design subtree in lifecycle_stages: {req_sub}")
        # Every design/systems-tokens skill and every App growth skill (except generic writing meta-skills) must be covered
        meta_writing = {"technical-writing", "writing-for-agents"}
        for dom in ("design", "growth"):
            for sub, cfg in routing["domains"][dom].items():
                for sk in cfg.get("skills") or []:
                    if sk in meta_writing:
                        continue
                    self.assertIn(sk, stage_skills, f"App {dom}/{sub} skill not mapped in lifecycle_stages: {sk}")
        # Playbook markdown must stay in sync with routing.json#lifecycle_stages
        playbook = (SKILLS / "wilder-mode/references/app-lifecycle-playbook.md").read_text(encoding="utf-8")
        pb_tokens = set(re.findall(r"`([a-z][a-z0-9_/-]+)`", playbook))
        missing_in_playbook = sorted(stage_skills - pb_tokens)
        self.assertEqual([], missing_in_playbook, f"Skills in routing.json missing from playbook: {missing_in_playbook}")
        # strict-check must also reject an unknown subtree in lifecycle_stages
        broken = json.loads(json.dumps(routing))
        broken["lifecycle_stages"][1].setdefault("subtrees", []).append("engineering/nonexistent")
        self.assertNotEqual(0, catalog.run_strict_check(broken))

    def test_zero_broken_cross_skill_script_or_ref_paths(self):
        path_re = re.compile(
            r"(?:~/\.agents/skills|~/\.gemini/config/skills|\.\.)/([a-z0-9_-]+)/(scripts|references|reference|assets|templates)/([a-zA-Z0-9_./-]+)"
        )
        missing = []
        for md in sorted(SKILLS.glob("*/SKILL.md")):
            body = md.read_text(encoding="utf-8", errors="ignore")
            for m in path_re.finditer(body):
                target_sk, sub, rel = m.group(1), m.group(2), m.group(3).rstrip(".,);:`'\"")
                if any(ch in rel for ch in ("<", "{", "*")):
                    continue
                if not (SKILLS / target_sk / sub / rel).exists():
                    missing.append(f"{md.parent.name}/SKILL.md -> {target_sk}/{sub}/{rel}")
        self.assertEqual([], missing, f"Broken cross-skill script/ref paths: {missing}")

    def test_four_pillar_adversarial_routing_regression(self):
        cases = [
            (["Flutter", "液态玻璃", "动效"], "flutter", {"wilder-app-dev"}),
            (["App Store Connect", "下载量", "订阅数", "收入"], "", {"asc-metrics"}),
            (["首屏", "视觉", "质感", "审美", "设计评审"], "", {"taste-quality-gate", "ui-ux-pro-max", "frontend-design"}),
            (["架构", "模块", "拆分"], "", {"architect", "arena"}),
            (["商店", "截图", "预览视频"], "", {"screenshot-optimization", "app-preview-video"}),
            (["Web to App", "Stripe", "网页先付"], "", {"web-to-app-funnel"}),
            (["Apple", "订单", "退款原因"], "", {"wilder-iap"}),
            (["新App", "首发", "上线清单"], "", {"app-launch"}),
        ]
        for q, plat, expected_any in cases:
            with self.subTest(query=q, platform=plat):
                res = catalog.search_skills(q, platform=plat, limit=6, cwd=Path("/tmp"))
                got = [r["name"] for r in res["results"]]
                self.assertTrue(expected_any & set(got), f"query={q} plat={plat} expected_any={expected_any} got={got}")


if __name__ == "__main__":
    unittest.main()

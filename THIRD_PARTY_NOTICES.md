# Third-party notices

`client-ai` redistributes pinned upstream Skill snapshots. The five HarmonyOS
documentation snapshots are listed in `docs/harmonyos-skills-provenance.md`;
the other snapshots are listed below.

| Upstream | Imported Skills | Distributed License Files |
|---|---|---|
| [openai/plugins – test-android-apps](https://github.com/openai/plugins/tree/7c2121373f1000ac735b246de91e5301d6f8a565/plugins/test-android-apps) (version `0.1.2`, commit `7c2121373f1000ac735b246de91e5301d6f8a565`) | `android-performance`, `android-emulator-qa` | [Plugin manifest](https://github.com/openai/plugins/blob/7c2121373f1000ac735b246de91e5301d6f8a565/plugins/test-android-apps/.codex-plugin/plugin.json) declares MIT. The QA skill includes `skills/android-emulator-qa/LICENSE.txt` (Apache-2.0). |
| cursor/plugins pstack (version `0.15.51`, commit `c6a1d764ee9eb0308ee099e17c04e566c76128b9`) | 60 pstack Skills | `skills/pstack/LICENSE` (MIT) |
| unclebob/ub-mode (commit `3da62bf3fcfd2034de41f30d920d2739e566171f`) | `ub-mode` | `skills/ub-mode/LICENSE` (MIT) |
| EL4CTEO/fast-anything (version `1.8.1`, commit `7e3b8dbd59e942e8e3ce79c1bed0d88848896647`) | `fast-anything` | `skills/fast-anything/LICENSE-MIT`, `skills/fast-anything/LICENSE-APACHE` (MIT OR Apache-2.0) |
| mjmirza/app-store-compliance (version `2.5.7`, commit `ad37ccff08d6aeb3d0eb7eeb8ab4e8145412eade`) | `app-store-compliance` and playbook | `skills/app-store-compliance/LICENSE`, `skills/app-store-compliance/NOTICE` (OpenRoots Agent License 2.3) |
| AmolPardeshi99/android-performance-skills (commit `57617b6b1d5a706144cf1f6c8aba6409b22e97c6`) | 2 Android performance Skills | `skills/android-performance-anr-and-jank-prevention/LICENSE` (Apache-2.0) |
| ariaramin/flutter-skills (commit `17d516b0c3a035a37f188f5abf79d0a477715110`) | 72 Flutter and Dart Skills | `skills/flutter-production-engineering/LICENSE` (MIT) |
| Google Stitch CLI (`@google/stitch` version `0.13.0`) | `stitch` (bundled design skill) | `skills/stitch/LICENSE` (Apache-2.0) |
| CoreyLyn/harmonyos-skills | `harmonyos-dev`, `harmonyos-review` | each Skill directory `LICENSE` |
| dososo/HarmonyOS-Design | `harmonyos-design`, `review-harmonyos-design` | each Skill directory `LICENSE`, `NOTICE` |
| OpenHarmony-SIG/deveco-cli | `deveco-cli` | Skill directory `LICENSE` |
| nextlevelbuilder/ui-ux-pro-max-skill | `ui-ux-pro-max` | Skill directory `LICENSE` |
| [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills/tree/913b9028f33948979784d5fe012f604d42eb9b7c/skills) | 53 marketing Skills | `skills/marketingskills/LICENSE` |
| simonwong/skills | `code-simplifier` | Skill frontmatter and upstream README declare MIT |
| anthropics/skills | `frontend-design` | `skills/frontend-design/LICENSE.txt` (Apache 2.0) |
| vercel-labs/skills (commit `13e4063a1cf913f5606d57d42ab83a86f5001e04`) | `find-skills` | `skills/find-skills/LICENSE` (MIT) |
| madteacher/mad-agents-skills (commit `2fb67e384c6d91f32025bd96400d33b73f21bdc7`) | `flutter-animations` | `skills/flutter-animations/LICENSE` (MIT) |
| DietrichGebert/ponytail (version `5.3.3`, commit `ebd8654c2c627f721eb8f9c0d1bd4090a29f9e10`) | `ponytail` and five companion Skills, adapted Antigravity rule | `skills/ponytail/LICENSE` (MIT) |
| pbakaus/impeccable (version `4.6.0`, commit `5bf0a069dc857e1b5f4b090e004d9d5b231416ca`) | `impeccable` | `skills/impeccable/LICENSE` (Apache-2.0), `skills/impeccable/NOTICE.md` (includes platform reference attribution) |
| mattpocock/skills (commit `5863806dd4e15c63174bee4e7515a4256792ecfa`) | 38 engineering and productivity Skills | `skills/mattpocock-skills/LICENSE` (MIT) |
| mattpocock/skills (commit `bbadaa631c37af594e5a05c9cefacd9956136b18`) | `software-factory` | `skills/mattpocock-skills/LICENSE` (MIT) |

These notices cover the redistributed upstream Skill snapshots only. Local
role routing, repository documentation, and installation behavior are
`client-ai` project content rather than upstream material.

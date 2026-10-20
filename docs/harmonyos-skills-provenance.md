# HarmonyOS Skill Provenance

| Upstream | Commit | Imported Skills | License |
|---|---|---|---|
| `https://github.com/CoreyLyn/harmonyos-skills.git` | `cd2be39e242aac053dcefc8517ae9564c6faffcb` | `harmonyos-dev`, `harmonyos-review` | MIT |
| `https://github.com/dososo/HarmonyOS-Design.git` | `205afcbf1d8170239477a98a8472089d4ab7b86c` | `harmonyos-design`, `review-harmonyos-design` | Apache-2.0 |
| `https://gitcode.com/openharmony-sig/deveco-cli.git` | `c1faea78ecd414800cf097a820fe482122212347` | `deveco-cli` root `SKILL.md` | MIT |

## CoreyLyn/harmonyos-skills

- Root tree: `69bbe610266fe57af64a6333a1f0e3f215721503`
- `skills/harmonyos-dev` tree: `1cf53e9f2c3edb49b8003274e5708954fbfc2dd9`
- `skills/harmonyos-review` tree: `254765ab37dbfe2bd398ff73b810c40a115542d4`
- Root `LICENSE` blob: `74f24b412d9b381b4a94ba1229e558f34c3e2a39`
- License: MIT, Copyright (c) 2026 corey

Imported byte-for-byte: both `SKILL.md` files and every Markdown file under
their `references/` directories. Excluded: `evals/`.

## dososo/HarmonyOS-Design

- Root tree: `d85a8e28dd7a15fd003ef05e0af3e8c4b31aceb7`
- `skills/harmonyos-design` tree: `70c185848923c74d8de2d2c067dc2618399bbb42`
- `skills/review-harmonyos-design` tree: `2e728cd3bf5fd6b2ade2fad275be0e08b8e0d37b`
- Root `LICENSE` blob: `60ac6193dcbeb314b0ab8d9f6e62a014a48bc197`
- License: Apache-2.0

Imported byte-for-byte: both selected `SKILL.md` files, every Markdown file
under their `references/` directories, root `LICENSE`, and root `NOTICE`.
Excluded: `harmonyos-motion-vocabulary`, examples, evals, pilots, tests,
scripts, assets, generated reports, and unrelated repository files.

## OpenHarmony-SIG/deveco-cli

- Branch whose pinned HEAD was requested: `develop`
- Root tree: `b58b36bffbd941f93be849f8967ada892fcca370`
- Root `SKILL.md` blob: `ac1c8322f1439aa7d53f986adc0fb3fe021f87c0`
- Root `LICENSE` blob: `cf861abf2c04b3ff04c6783ea190efc73a7a9055`
- License: MIT, Copyright (c) 2026 Huawei Device Co., Ltd.

The focused root `SKILL.md` and root `LICENSE` are imported byte-for-byte. No
source, package metadata, generated bundle, scripts, templates, tests, assets,
MCP configuration, dependencies, executable, or global installation is
imported.

## Trust and precedence

These are pinned external snapshots, not automatic authority for a consuming
project. Resolve conflicts in this order:

1. Current user instructions and granted scope.
2. Consuming project `AGENTS.md`, active project specifications, and workflow
   documents.
3. Current project code/configuration and approved runtime, device, or PoC
   evidence.
4. Installed SDK behavior and current official documentation.
5. Imported Skill snapshots and their examples.

Version-sensitive claims must be rechecked. An upstream command or example
never authorizes a build, dependency, global write, device action, release,
API-level change, or architecture rewrite.

## Integrity and update procedure

The imported Skill, reference, LICENSE, and NOTICE files must remain
byte-identical to their pinned upstream paths. Validate them against Git blob
identity or direct file comparison with a clean checkout of the exact commit.

An update requires an explicit write gate, a review of source and license
changes, new commit/tree/blob records, a narrow re-import, and the repository
static checks. Never follow a moving branch implicitly.

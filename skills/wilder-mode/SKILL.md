---
name: wilder-mode
description: 使用 Wilder 模式、wilder-mode、按目标托管、自动选择和组合 client-ai 技能，或从用户纠正、任务验收与跨项目失败中反哺升级现有 Skill 时使用。作为逻辑树根节点，负责意图与技术栈路由、热度盘点与安全清理，以及阶段边界自我进化与 G1-G5 技能审计。
---

# Wilder Mode (L0 Tree Router, Audit & Skill Evolution)

在用户当前项目工作。先确认交付物、可验证的完成条件和操作边界。`client-ai` 默认采用「物理扁平 + `routing.json` 逻辑树 + **全量全局可见软链（`--profile all`）且全部允许 AI 自动调用与手动 `/技能名` 调用**」，不隐藏任何收录技能。

## 1. 树状技能检索（L0 → 子树 → 叶子）

按独立目标拆分任务，调用 `catalog.py`（Codex 入口 `~/.agents/skills`，Antigravity 入口 `~/.gemini/config/skills`）：

```bash
python3 ~/.agents/skills/wilder-mode/scripts/catalog.py 赛道 市场调研
python3 ~/.agents/skills/wilder-mode/scripts/catalog.py --stage all
python3 ~/.agents/skills/wilder-mode/scripts/catalog.py --domain engineering/flutter-dart jank 掉帧
python3 ~/.agents/skills/wilder-mode/scripts/catalog.py --role reviewer --platform android review
```

- `catalog.py` 自动探测当前目录技术栈（Flutter / Android / iOS），原生融合 `skill-summaries-zh.json` 中文摘要与 `routing.json` `lifecycle_stages` 机读真相源执行检索、平台门禁与冲突消解（全部收录技能默认可见可检索，无 `explicit_only` 隐藏过滤）。
- 默认返回真源绝对路径（含 `scripts_dir`），**即使目标技能未软链到全局目录也能直接 `read_file` 并执行脚本**。
- 仅选择完成任务所需的最少技能；读取选中技能的实际 `SKILL.md` 后执行，并用一句话说明采用哪些技能、各解决什么问题。
- 若存在 `evolution/operator-habits.json`，按当前域加载相关习惯偏好（上限 25 条，零项目机密）。

## 1.5 App 研发与营收 6 阶段闭环编排（L0 → L1 主干 → L2 移动专精）

`client-ai` 以移动 App 为核心，按「**L1 实证主干引擎**（负责真实脚本、状态门禁与回读；`wilder-*` 系列豁免“一件事一种做法”，可并行编排多个 L2 独立视角交叉审计）引用 **L2 移动专精战术卡**」串起研发到商业化全链路（单一机读真相源位于 `routing.json#lifecycle_stages`，完整矩阵与复合编排链见 [App 研发与营收全生命周期闭环手册](references/app-lifecycle-playbook.md)）：

1. **立项调研与定位**：`wilder-market-research` → `before-you-build`、`app-marketing-context`、`category-positioning`、`competitor-analysis`/`tracking`、`market-movers`/`pulse`
2. **设计先行与多端研发**：`wilder-app-dev` / `wilder-replication` → 设计（`design-system-patterns`、`design-md`、`frontend-design`、`taste-quality-gate`、`ui-ux-pro-max`、`impeccable`、`apple-design`、`onboarding-optimization`、`app-icon-optimization`、`app-clips`）+ 研发子树（`engineering/{architecture-design,code-quality-review,android,ios,flutter-dart}`）
3. **内购定价与订阅漏斗**：`wilder-iap` → `monetization-strategy`、`paywall-optimization`、`subscription-lifecycle`、`web-to-app-funnel`、`asc-metrics`
4. **合规提审与新包首发**：`app-store-compliance` / `project-release` → `app-launch`、`app-rejection-recovery`
5. **ASO、买量与全球化增长**：`wilder-store-aso` → `aso`、`aso-audit`、`app-store-optimization`、`keyword-research`、`metadata-optimization`、`android-aso`、`localization`、`seasonal-aso`、`screenshot-optimization`、`app-preview-video`、`ab-test-store-listing`、`custom-product-pages`、`in-app-events`、`app-store-featured`、`image`、`apple-search-ads`、`ua-campaign`、`creator-ugc-marketing`、`attribution-setup`、`app-analytics`、`referral-program`、`press-and-pr`
6. **线上稳定性 × 商店评分联动与留存**：`wilder-android-perf` ↔ `crash-analytics` ↔ `wilder-store-aso`（版本崩溃/ANR 与 1★ 差评交叉归因 → `>0.2%` 灰度熔断 → 真机修复 → `review-management` 定点回复 → 稳定 48–72h 后 `rating-prompt-strategy` 评分回血）+ `retention-optimization` → 阶段结束回流第 3/4 节沉淀进化。

## 2. 执行、盘点与安全退役

- 逐项遵循选中技能的方法与项目规则；写入、发布、提审前须获用户确认。修改前建立基线，完成后用真实命令/画面/数据验收，区分已验证结果、证据位置与待验证项。数据分析与查数类脚本默认静默落盘并在对话中汇报，未经明确要求严禁自动启动本地网页或调用 `open` 弹浏览器。
- 角色权限变更统一改 `routing.json` 后运行 `scripts/compile_agents.py --write`（`--check` 防漂移）。
- **技能热度盘点、LRU 容量评估与看板**：运行 `python3 ~/.agents/skills/wilder-mode/scripts/tree_audit.py --summary --lru --lru-capacity 100` 或 `--html`（及 `prune_skills.py --serve --port 18765`），按 **LRU（最近最少使用）算法**融合 Antigravity、Codex 与路由遥测最后访问时间戳排出 `Rank 1(MRU)..N(LRU)`，对核心/角色绑定技能免自动淘汰并顺延标出超出容量上限（默认 `100`）的队尾淘汰候选；批量清理前先做本地 git checkpoint（不自动 push），删除后自动以 `--profile all` 同步全端软链保持剩余技能 100% 可见。
- **退役已绑定角色或耦合配置的技能**：按 `routing.json` → `agents/templates` → `compile_agents.py --write` → 刷新索引与全端软链（含 `~/.claude/skills`、`~/.codex/skills`）→ 跑单测与 `audit_skill.py` 闭环执行。

## 3. 阶段边界自我进化反射（Phase-Boundary Reflex）

任务或阶段结束时，**仅在出现以下 5 类信号之一**时记录一条脱敏候选（普通一次性结果跳过，**绝不静默改写** `SKILL.md` / `routing.json` / TOML）：

1. **路由失配**（`routing_miss`） 2. **用户明确纠正**（`user_correction`） 3. **重复习惯**（`habit`） 4. **脚本/路径坑点**（`script_failure`） 5. **技能缺口/漂移**（`skill_gap` / `agent_drift`）

```bash
python3 ~/.agents/skills/wilder-mode/scripts/reflex.py add \
  --kind routing_miss --target "skills/wilder-mode/routing.json#synonyms" \
  --evidence "<脱敏证据>" --diff "<最小拟议改动>" --project-root "$PWD"
```

- `reflex.py` 自动复用 `audit_skill.collect_project_identifiers()` 脱敏、计算指纹去重、保护 `read_only_upstream`（外部只读上游/插件）、抑制已拒绝指纹并做 60 天衰减。

## 4. G1–G5 共享技能迭代与审计（Skill Iteration Loop）

真正修改共享技能（反哺/合并/升级）必须通过以下五条硬门禁并获人类确认，执行细节与回放规范见 [经验提炼与回放](references/feedback-and-replay.md)：

- **G1 实证准入**：每项变更对应可追溯故障、用户纠正、已确认长期规则或重复执行缺口。
- **G2 最小改动**：主文件保留关键决策与入口，执行细节放入 `references/`、模板或脚本（脚本 `< 500` 行，`description <= 1024` 字符）。
- **G3 清理冗余**：同步清理无用的重复说明、死配置、悬空软链或废弃依赖。
- **G4 跨项目兼容**：使用中性示例，零单项目包名/桶名/属性 ID 硬编码泄漏；旧配置保持向后兼容默认。
- **G5 独立验证**：修改前后均运行静态审计与独立场景/单测回归，通过后再用 `reflex.py decide <id> --accept --g5-passed` 归档，并输出标准化《反哺改动清单》（清理冗余、改动与证据表、兼容性验证结果）：

```bash
python3 ~/.agents/skills/wilder-mode/scripts/audit_skill.py --skill <目标 Skill 目录或名称> --project-root "$PWD"
```

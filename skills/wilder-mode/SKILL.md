---
name: wilder-mode
description: 使用 Wilder 模式、wilder-mode、按目标托管或要求自动选择和组合 client-ai 技能时使用。作为逻辑树根节点，根据当前会话意图、项目技术栈与操作者习惯检索并按需加载对应领域技能，并在阶段边界感知沉淀可复用经验。
---

# Wilder Mode (L0 Tree Router & Evolution Reflex)

在用户当前项目工作。先确认交付物、可验证的完成条件和操作边界。`client-ai` 默认采用「物理扁平 + `routing.json` 逻辑树 + `pinned_global` 全局常驻入口」，所有收录技能均可通过本节点按真源绝对路径直达。

## 1. 树状技能检索（L0 → 子树 → 叶子）

按独立目标拆分任务，调用 `catalog.py`（Codex 入口 `~/.agents/skills`，Antigravity 入口 `~/.gemini/config/skills`）：

```bash
python3 ~/.agents/skills/wilder-mode/scripts/catalog.py 赛道 市场调研
python3 ~/.agents/skills/wilder-mode/scripts/catalog.py --domain engineering/flutter-dart jank 掉帧
python3 ~/.agents/skills/wilder-mode/scripts/catalog.py --role reviewer --platform android review
```

- `catalog.py` 自动探测当前目录技术栈（Flutter / Android / iOS），执行平台门禁与 **`explicit_only` 门禁**，并应用同义词展开与冲突消解规则。
- 默认返回真源绝对路径（含 `scripts_dir`），**即使目标技能未软链到全局目录也能直接 `read_file` 并执行脚本**。
- 仅选择完成任务所需的最少技能；读取选中技能的实际 `SKILL.md` 后执行，并用一句话说明采用哪些技能、各解决什么问题。
- 若存在 `evolution/operator-habits.json`，按当前域加载相关习惯偏好（上限 25 条，零项目机密）。

## 2. 执行与验收

- 逐项遵循选中技能的方法与项目规则；写入、发布、提审前须获用户确认。
- 修改前建立基线，完成后用真实命令/画面/数据验收，区分已验证结果、证据位置与待验证项。
- 角色权限变更统一改 `routing.json` 后运行 `scripts/compile_agents.py --write`（`--check` 防漂移）。

## 3. 阶段边界自我进化反射（Phase-Boundary Reflex）

任务或阶段结束时，**仅在出现以下 5 类信号之一**时记录一条脱敏候选（普通一次性结果跳过，**绝不静默改写** `SKILL.md` / `routing.json` / TOML）：

1. **路由失配**（`routing_miss`） 2. **用户明确纠正**（`user_correction`） 3. **重复习惯**（`habit`） 4. **脚本/路径坑点**（`script_failure`） 5. **技能缺口/漂移**（`skill_gap` / `agent_drift`）

```bash
python3 ~/.agents/skills/wilder-mode/scripts/reflex.py add \
  --kind routing_miss --target "skills/wilder-mode/routing.json#synonyms" \
  --evidence "<脱敏证据>" --diff "<最小拟议改动>" --project-root "$PWD"
```

- `reflex.py` 自动复用 `audit_skill.collect_project_identifiers()` 脱敏、计算指纹去重、保护 `read_only_upstream`（外部只读上游/插件）、抑制已拒绝指纹并做 60 天衰减。
- 真正修改共享技能必须走 `wilder-skill-iteration-work-flow`（G1–G5 门禁 + 人类确认），再用 `reflex.py decide <id> --accept --g5-passed` 归档。
- 技能使用热度统计与树状可视化盘点：运行 `python3 ~/.agents/skills/wilder-mode/scripts/tree_audit.py --summary --tree` 或 `--html` 生成离线交互树看板，面向操作者默认提供中文用途说明与明确去留建议；批量清理前先做本地 git checkpoint（不自动 push），未绑定技能优先通过 `prune_skills.py`（留痕可恢复）清理。
- 退役已绑定角色或耦合配置的技能时，按 `routing.json` → `agents/templates` → `compile_agents.py --write` → 刷新索引与全端软链（含 `~/.claude/skills`、`~/.codex/skills`）→ 跑单测与 `audit_skill.py` 闭环执行。

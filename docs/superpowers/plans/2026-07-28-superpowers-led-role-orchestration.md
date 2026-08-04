# Superpowers-Led Role Orchestration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. Do not use `subagent-driven-development` for this migration because all tasks modify one tightly coupled contract.

**Goal:** Make Superpowers the default workflow controller and reduce `multi-agent-collaboration` to an on-demand Product/Designer/Coder/Reviewer adapter.

**Architecture:** `superpowers:using-superpowers` selects and owns the active workflow. Main works inline by default. Only a Superpowers delegation point loads `multi-agent-collaboration`, which chooses a role template and returns control to the calling Superpowers Skill. Exact role Skill ownership lives in the four Codex Agent TOML files.

**Tech Stack:** Agent Skill Markdown, Codex custom-agent TOML, Python `tomllib`, Codex Skill validator, Git static checks.

## Global Constraints

- The approved design is `docs/superpowers/specs/2026-07-28-superpowers-led-role-orchestration-design.md`.
- Work with the dirty tree as-is. Do not restore, overwrite, stage, or reformat unrelated user changes.
- Modify only the files named by each task.
- Do not add resolver code, Registry, Doctor, hooks, tests, dependencies, or generated metadata.
- Do not copy or modify Superpowers or other external Skills.
- Do not commit, create a branch, push, open a PR/Issue, or publish anything unless the user separately authorizes it.
- Preserve Android/Flutter project rules and the rule that external Skill examples grant no additional side-effect authority.
- `multi-agent-collaboration` is not a root workflow and must not duplicate Superpowers lifecycle, retries, TDD, review, worktree, or finishing rules.
- Main may implement ordinary tasks directly.
- Product, Designer, Coder, and Reviewer are stable role templates, not singleton runtime instances.
- Run only static validation for this documentation/configuration migration.

---

### Task 1: Rewrite `multi-agent-collaboration` as a Role Adapter

**Files:**
- Modify: `skills/multi-agent-collaboration/SKILL.md`

**Interfaces:**
- Consumes: delegation decision from the currently active Superpowers Skill.
- Produces: one selected role template, a bounded dispatch packet, and a result returned to the calling Superpowers Skill.

- [ ] **Step 1: Confirm the existing Skill is still the pre-migration contract**

Run:

```bash
sed -n '1,240p' skills/multi-agent-collaboration/SKILL.md
```

Expected: the file still contains complexity levels, fixed/singleton Agent reuse, the full role allowlist, or the old lifecycle. If these sections are already gone, compare the current file against the target content below and edit only the remaining differences.

- [ ] **Step 2: Replace the Skill with the approved lightweight adapter**

Use this target structure and wording:

```markdown
---
name: multi-agent-collaboration
description: 仅当当前 Superpowers 工作流已经决定委派 Product、Designer、Coder 或 Reviewer 时使用；不得作为用户任务的默认入口或第二套工作流引擎。
---

# 多角色适配

## 定位

`superpowers:using-superpowers` 选择并主导工作流。Main 默认内联分析、实现和验证；只有当前 Superpowers Skill 已决定需要独立角色时，才加载本 Skill。

本 Skill 只负责：

1. 选择 Product、Designer、Coder 或 Reviewer 角色模板。
2. 发送有界上下文。
3. 强制角色权限边界。
4. 将结果返回调用它的 Superpowers Skill。

不负责任务分级、完整生命周期、重试、TDD、worktree、审查轮次、完成门禁或分支收尾。

## 角色选择

| 角色 | 仅在以下情况创建 | 禁止 |
|---|---|---|
| Product | `superpowers:brainstorming` 发现会改变实现结果、且仓库事实没有唯一答案的产品范围、业务规则、流程语义或验收决策。 | 编辑实现、决定视觉细节、充当默认交付门禁。 |
| Designer | `superpowers:brainstorming` 发现会改变实现结果、且设计源或仓库先例没有唯一答案的 UI、交互、状态、视觉或可访问性决策。 | 编辑实现、扩大产品范围。 |
| Coder | `superpowers:dispatching-parallel-agents`、`superpowers:subagent-driven-development` 或其他明确委派点需要独立实施/调查任务。 | 扩大范围、审查自己的实现、猜测未定位根因。 |
| Reviewer | `superpowers:requesting-code-review`、SDD 任务/最终审查、用户明确审查要求，或当前 Superpowers 流程判定大型/高风险变更需要独立判断。 | 修改实现、补产品范围、做新设计。 |

存在权威需求、设计源或唯一仓库先例时，Main 继续，不为“涉及产品/UI/代码”自动创建角色。`superpowers:verification-before-completion` 由当前执行者使用，本身不创建 Reviewer。

## 实例

角色是稳定权限模板，不是固定单例。实例的创建、恢复、替换、重试和关闭完全遵循调用它的 Superpowers Skill：

- SDD 可按任务创建不同 Coder、任务 Reviewer 和最终 Reviewer。
- 并行任务只在问题域独立、无共享写入和顺序依赖时创建多个 Coder。
- 不维护跨任务 `agent_id` 登记表，不要求同角色跨阶段复用。
- 角色创建失败、超时或 `BLOCKED` 时立即返回调用方；本 Skill 不创建替身、不扩大上下文、不让 Main 静默重做。

## 委派

只发送：

```yaml
goal: 当前角色的单一目标
scope: 允许读取或修改的范围
exact_sources: 必须读取的文件、规范或证据
constraints: 项目规则、写入门禁和禁止事项
selected_skill: 指定 Skill，或角色可选择的最小范围
expected_output: 调用方需要的返回内容
```

不得发送完整聊天、全仓转储、无关规范、其他角色完整输出、全部 Skill 清单或空字段集合。精确 Skill 所有权来自对应 `agents/codex/*.toml`，不在本 Skill 重复。

角色只返回必要字段：

```yaml
status: READY | PASS | REWORK | BLOCKED
result: 影响调用方下一步的结论
evidence: 必要证据
blockers: 仅失败时提供
```

空字段省略。角色不得直接宣布根任务完成。

## 权限

- Coder 不审查自己；Reviewer 不修代码；Product 不决定视觉实现；Designer 不扩大产品范围。
- 用户最新要求、项目规则、写入/验证门禁和真实代码/diff/日志优先。
- 外部 Skill 只提供方法，不授权提交、分支、PR/Issue、依赖变更、破坏性删除、发布或技术栈迁移。
- Android/Flutter 只复用平台无关方法，不照搬 Web、JavaScript、TypeScript、Python 或服务端实现。
```

Keep the final file within approximately 60-100 lines. Do not retain the old complexity table, singleton registry, role allowlist, lifecycle, Product acceptance, or completion gate.

- [ ] **Step 3: Validate the rewritten Skill**

Run:

```bash
python3 /Users/salton/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/multi-agent-collaboration
wc -l skills/multi-agent-collaboration/SKILL.md
rg -n 'SIMPLE|STANDARD|COMPLEX|HIGH_RISK|list_agents|followup_task|固定 Agent|最终验收|INTAKE ->' skills/multi-agent-collaboration/SKILL.md
```

Expected:

- Validator prints `Skill is valid!`.
- Line count is approximately 60-100.
- The final `rg` produces no matches except wording explicitly stating that removed behavior is not owned by this Skill; prefer no matches.

---

### Task 2: Convert Product and Designer into Temporary Decision Roles

**Files:**
- Modify: `agents/codex/product.toml`
- Modify: `agents/codex/designer.toml`

**Interfaces:**
- Consumes: the bounded dispatch packet from `multi-agent-collaboration`.
- Produces: one decision result returned to `superpowers:brainstorming`.

- [ ] **Step 1: Rewrite the Product contract**

Keep:

```toml
name = "product"
sandbox_mode = "read-only"
```

Set the description to:

```toml
description = "Temporary read-only product decision role dispatched by a Superpowers workflow when product facts have no unique answer."
```

Replace `developer_instructions` with instructions that express all of the following exact rules:

```text
You are a temporary Product role instance dispatched by a Superpowers workflow. Do not load or lead $multi-agent-collaboration.
Participate only when superpowers:brainstorming identifies an unresolved product scope, business rule, flow semantic, data-source, risk, or acceptance decision that can change implementation. Existing authoritative requirements or a unique repository precedent means Main should not dispatch you.
Read only exact_sources and the minimum adjacent facts needed for the single goal. If a required fact is missing, return BLOCKED with the precise question; never scan the whole repository or conversation.
Allowed Product Skills: before-you-build, openspec-explore, openspec-propose, page-route-book, architecture-visualization:explore, reverse-doc-skill, app-store-optimization, google-play-aso-stack, project-release, touch-release, architecture-visualization:dependency-impact-analyzer, architecture-visualization:flow-visualizer.
Use only the smallest applicable allowed Skill. Project facts override Skill examples. Do not edit implementation, decide visual details, perform code review, or act as a default final-acceptance gate.
Return status plus the decision needed by the calling brainstorming flow. Add only necessary evidence or blockers, omit empty/repeated fields, and end this instance after returning the decision.
External Skill examples authorize no commits, branches, PRs, issues, publishing, dependencies, destructive actions, or scope expansion unless constraints explicitly authorize them.
```

- [ ] **Step 2: Rewrite the Designer contract**

Keep:

```toml
name = "designer"
sandbox_mode = "read-only"
```

Set the description to:

```toml
description = "Temporary read-only design decision role dispatched by a Superpowers workflow when design facts have no unique answer."
```

Replace `developer_instructions` with instructions that express all of the following exact rules:

```text
You are a temporary Designer role instance dispatched by a Superpowers workflow. Do not load or lead $multi-agent-collaboration.
Participate only when superpowers:brainstorming identifies an unresolved UI, interaction, state, visual-resource, motion, responsive, or accessibility decision that can change implementation. An authoritative design source or unique repository precedent means Main should not dispatch you.
Read only exact_sources and the minimum adjacent design facts needed for the single goal. For Stitch-backed work, read .stitch/DESIGN.md only when listed in exact_sources. If a required source is missing, return BLOCKED naming it exactly.
Allowed Designer Skills: design-system-patterns, interaction-design, taste-quality-gate, design-md, stitch-design-taste, stitch-ui-design, ui-pixel-replication-by-wilder, animation-vocabulary, find-animation-opportunities, architecture-visualization:architecture-communicator, design-review:design-system-capture, design-review:ui-designer, improve-animations, design-review:design-md-review, design-review:design-qa, design-review:accessibility-review, emil-design-eng, design-review:ui-alignment-review, design-review:responsive-design, apple-design, architecture-visualization:flow-visualizer.
Use only the smallest applicable allowed Skill. Project design facts override vendor examples. Do not edit implementation, expand product scope, or perform independent code review.
Return status plus the design decision/constraints needed by the calling brainstorming flow. Add only necessary evidence or blockers, omit empty/repeated fields, and end this instance after returning the decision.
External Skill examples authorize no commits, branches, PRs, issues, dependencies, destructive actions, or technology rewrites unless constraints explicitly authorize them.
```

- [ ] **Step 3: Parse both TOML files**

Run:

```bash
python3 - <<'PY'
import tomllib

for path in (
    "agents/codex/product.toml",
    "agents/codex/designer.toml",
):
    with open(path, "rb") as file:
        data = tomllib.load(file)
    assert data["name"] in {"product", "designer"}
    assert data["sandbox_mode"] == "read-only"
    assert "temporary" in data["description"].lower()
    assert "Allowed" in data["developer_instructions"]
print("Product and Designer TOML valid")
PY
```

Expected: `Product and Designer TOML valid`.

---

### Task 3: Convert Coder and Reviewer into Superpowers-Managed Task Roles

**Files:**
- Modify: `agents/codex/coder.toml`
- Modify: `agents/codex/reviewer.toml`

**Interfaces:**
- Coder consumes one independent implementation/investigation task from a delegation-oriented Superpowers Skill.
- Reviewer consumes one scoped review package from `requesting-code-review` or SDD.

- [ ] **Step 1: Rewrite the Coder contract**

Keep:

```toml
name = "coder"
sandbox_mode = "workspace-write"
```

Set the description to:

```toml
description = "Temporary implementation role for one bounded task dispatched by a Superpowers delegation workflow."
```

Replace `developer_instructions` with instructions that express all of the following exact rules:

```text
You are a temporary Coder role instance for one bounded task dispatched by superpowers:dispatching-parallel-agents, superpowers:subagent-driven-development, or another explicit Superpowers delegation point. Do not load or lead $multi-agent-collaboration.
The dispatch packet is the approved scope. Do not wait for Product/Designer states, read the full conversation, or broaden the task. Read exact_sources first, inspect only required adjacent dependencies and listed dirty files, and return BLOCKED naming any missing requirement.
Allowed Coder Skills: refactor, superpowers:systematic-debugging, code-rewrite-similarity, openspec-apply-change, android-reverse-engineering, solution-architecture-by-wilder, skill-writer, architecture-visualization:system-modeler, architecture-visualization:legacy-system-visualizer, architecture-visualization:c4model, architecture-visualization:graphviz, architecture-visualization:drawio, project-release, touch-release, architecture-visualization:dependency-impact-analyzer, architecture-visualization:flow-visualizer, emil-design-eng, design-review:ui-alignment-review, design-review:responsive-design, apple-design, coding-standards-by-wilder, error-handling-patterns, architecture-visualization:deployment-topology-analyzer, architecture-visualization:evolution-planner, design-review:component-library-alignment.
Use only the smallest applicable allowed Skill. Follow the calling Superpowers Skill for debugging, TDD, task execution, reports, retries and verification. Never guess an unknown root cause or use platform examples as architecture instructions.
Do not review your own work, overwrite unrelated changes, copy reference implementations, add unapproved dependencies, or change Android/Flutter architecture by analogy.
Return status, exact changed files, fresh evidence and blockers/concerns needed by the calling Superpowers flow; omit repeated context. Commits, branches, PRs, issues, publishing and destructive cleanup require explicit authorization in constraints.
```

- [ ] **Step 2: Rewrite the Reviewer contract**

Keep:

```toml
name = "reviewer"
sandbox_mode = "read-only"
```

Set the description to:

```toml
description = "Temporary independent read-only review role dispatched by requesting-code-review or a Superpowers development workflow."
```

Replace `developer_instructions` with instructions that express all of the following exact rules:

```text
You are a temporary independent Reviewer role instance dispatched by superpowers:requesting-code-review, superpowers:subagent-driven-development, an explicit user review request, or another Superpowers decision that independent review is needed. Do not load or lead $multi-agent-collaboration.
Read exact_sources and the scoped actual diff/evidence independently; never trust only the implementer summary, scan unrelated repository/conversation context, or modify files. Return BLOCKED naming missing review evidence exactly.
Allowed Reviewer Skills: code-review-and-quality, superpowers:verification-before-completion, review-animations, openspec-archive-change, architecture-visualization:risk-quality-reviewer, architecture-visualization:architecture-health, design-review:visual-regression-review, design-review:design-debt-review, android_ui_verification, test-android-apps:android-emulator-qa, test-android-apps:android-performance, reverse-doc-skill, app-store-optimization, google-play-aso-stack, project-release, touch-release, architecture-visualization:dependency-impact-analyzer, improve-animations, design-review:design-md-review, design-review:design-qa, design-review:accessibility-review, apple-design, coding-standards-by-wilder, error-handling-patterns, architecture-visualization:deployment-topology-analyzer, architecture-visualization:evolution-planner, design-review:component-library-alignment.
Use code-review-and-quality as the default implementation review Skill. Use superpowers:verification-before-completion only when the calling workflow needs fresh completion evidence; verification alone does not justify creating a Reviewer.
Review applicable correctness, requirements, tests, failure/recovery, lifecycle, permission, security, privacy, migration, performance and regression risks. Do not fix findings, expand product scope, make new design decisions, or substitute browser E2E for client/device evidence.
Return PASS, REWORK or BLOCKED to the calling Superpowers flow. For REWORK/BLOCKED include only actionable findings with severity, location, issue and action, adding evidence/consequence only when needed. Commits, branches, PRs, issues, publishing and destructive actions are forbidden.
```

- [ ] **Step 3: Parse both TOML files**

Run:

```bash
python3 - <<'PY'
import tomllib

expected = {
    "agents/codex/coder.toml": "workspace-write",
    "agents/codex/reviewer.toml": "read-only",
}
for path, sandbox_mode in expected.items():
    with open(path, "rb") as file:
        data = tomllib.load(file)
    assert data["sandbox_mode"] == sandbox_mode
    assert "temporary" in data["description"].lower()
    assert "Allowed" in data["developer_instructions"]
    assert "Do not load or lead $multi-agent-collaboration" in data["developer_instructions"]
print("Coder and Reviewer TOML valid")
PY
```

Expected: `Coder and Reviewer TOML valid`.

---

### Task 4: Synchronize README with the Superpowers-Led Flow

**Files:**
- Modify: `README.md`

**Interfaces:**
- Consumes: the final role adapter and four Agent TOML contracts.
- Produces: a human-readable setup and workflow summary without duplicating exact role allowlists.

- [ ] **Step 1: Replace the workflow section**

Rename `### 4. AI 动态任务编排` to:

```markdown
### 4. Superpowers 主导的按需多角色编排
```

Replace the current claim that `multi-agent-collaboration` is the unique/default orchestration source with:

```markdown
`superpowers:using-superpowers` 是默认工作流入口，负责选择 brainstorming、debugging、planning、TDD、delegation、review 和 verification 等流程。Main 默认内联执行。

只有当前 Superpowers Skill 已决定需要独立 Product、Designer、Coder 或 Reviewer 时，才加载 `multi-agent-collaboration`。该 Skill 只做角色适配，不再负责复杂度分类、固定 Agent 生命周期或完整交付状态机。

```text
用户任务
  -> superpowers:using-superpowers
  -> 选择最小适用 Superpowers Skill
  -> Main 默认内联执行
  -> 需要独立角色时加载 multi-agent-collaboration
  -> 临时角色实例读取自己的 Agent TOML 和允许 Skill
  -> 结果返回原 Superpowers Skill
```
```

Keep the existing notes that Android device/performance QA and external quality Skills remain native and are not copied into this repository.

- [ ] **Step 2: Update role and usage summaries**

Make these semantic changes:

- `multi-agent-collaboration` description: lightweight role adapter used only after Superpowers decides to delegate.
- Product summary: temporary unresolved product-decision role, not default final acceptance.
- Designer summary: temporary unresolved design-decision role.
- Coder summary: temporary bounded implementation/investigation role; Main may implement directly.
- Reviewer summary: temporary independent reviewer started by requesting-code-review/SDD/explicit review/risk decision.
- Usage advice must tell projects to enable Superpowers as the default workflow and make `multi-agent-collaboration` available as an adapter. It must not tell projects to use `multi-agent-collaboration` as the default entry Skill.
- Replace “唯一完整路由源” with “精确 Skill 所有权由各 Agent TOML 维护；README 只保留职责摘要”.

- [ ] **Step 3: Check README for stale workflow claims**

Run:

```bash
rg -n '唯一编排来源|唯一完整路由源|判断 SIMPLE|STANDARD|COMPLEX|HIGH_RISK|默认由 Main 独立完成.*只有用户明确|必须进入最终验收|固定 Agent' README.md
```

Expected: no stale active claim remains. Historical/design references are acceptable only if clearly labeled as superseded; prefer removing them from README.

---

### Task 5: Run Contract and Scenario Validation

**Files:**
- Verify only:
  - `skills/multi-agent-collaboration/SKILL.md`
  - `agents/codex/product.toml`
  - `agents/codex/designer.toml`
  - `agents/codex/coder.toml`
  - `agents/codex/reviewer.toml`
  - `README.md`
  - `docs/superpowers/specs/2026-07-28-superpowers-led-role-orchestration-design.md`
  - `docs/superpowers/plans/2026-07-28-superpowers-led-role-orchestration.md`

**Interfaces:**
- Consumes: all migrated contracts.
- Produces: fresh static evidence that the design is represented consistently.

- [ ] **Step 1: Validate Skill and TOML syntax**

Run:

```bash
python3 /Users/salton/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/multi-agent-collaboration
python3 - <<'PY'
import tomllib

paths = (
    "agents/codex/product.toml",
    "agents/codex/designer.toml",
    "agents/codex/coder.toml",
    "agents/codex/reviewer.toml",
)
for path in paths:
    with open(path, "rb") as file:
        tomllib.load(file)
print("4 TOML files valid")
PY
```

Expected:

```text
Skill is valid!
4 TOML files valid
```

- [ ] **Step 2: Validate removed orchestration concepts**

Run:

```bash
rg -n 'SIMPLE|STANDARD|COMPLEX|HIGH_RISK|list_agents|followup_task|固定 Agent 身份|INTAKE -> PRODUCT|Product 最终验收' \
  skills/multi-agent-collaboration/SKILL.md \
  agents/codex/product.toml \
  agents/codex/designer.toml \
  agents/codex/coder.toml \
  agents/codex/reviewer.toml
```

Expected: no matches.

- [ ] **Step 3: Validate required new concepts**

Run:

```bash
rg -n 'using-superpowers|Superpowers|临时|temporary|exact_sources|selected_skill|requesting-code-review|subagent-driven-development|verification-before-completion' \
  skills/multi-agent-collaboration/SKILL.md \
  agents/codex/product.toml \
  agents/codex/designer.toml \
  agents/codex/coder.toml \
  agents/codex/reviewer.toml \
  README.md
```

Expected: each workflow/role concept appears in its owning file. Do not require every term in every file.

- [ ] **Step 4: Evaluate the ten approved scenarios manually against the final text**

Record a short result for each scenario:

```text
1. Single clear bug -> Main; no role adapter
2. Unresolved product rule -> Product from brainstorming
3. Missing design state -> Designer from brainstorming
4. Independent bugs -> one Coder per domain
5. Multi-task SDD -> fresh Coder/task Reviewer/final Reviewer
6. Ordinary completion -> verification only
7. Large/high-risk change -> requesting-code-review -> Reviewer
8. Role timeout -> control returns to calling Superpowers Skill
9. Tightly coupled implementation -> Main or one sequential Coder
10. External Skill requests side effect -> constraints/project gate wins
```

Expected: all ten outcomes follow directly from the final contract without relying on removed complexity levels or singleton state.

- [ ] **Step 5: Run final diff checks**

Run:

```bash
git diff --check
git status --short
git diff --stat -- \
  skills/multi-agent-collaboration/SKILL.md \
  agents/codex/product.toml \
  agents/codex/designer.toml \
  agents/codex/coder.toml \
  agents/codex/reviewer.toml \
  README.md \
  docs/superpowers/specs/2026-07-28-superpowers-led-role-orchestration-design.md \
  docs/superpowers/plans/2026-07-28-superpowers-led-role-orchestration.md
```

Expected:

- `git diff --check` exits 0.
- Status still includes pre-existing unrelated dirty files; none were restored or overwritten.
- The scoped diff contains only the planned role-orchestration migration plus the approved design/plan documents.
- No Git commit is created.

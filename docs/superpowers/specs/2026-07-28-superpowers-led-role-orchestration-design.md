# Superpowers 主导的多角色编排设计

## 背景

当前 `client-ai` 由 `multi-agent-collaboration` 同时承担任务分级、角色选择、Agent 生命周期、Skill 路由、交接、审查和完成门禁。普通维护任务也可能经历 Product、Coder、Product 等串行阶段，并重复读取规范、同步无关 OpenSpec、执行重复验证。

会话 `019f6e63-ae36-77f3-bd89-9cb06a3f277e` 中，一次预期约 3-5 分钟的 Flutter 日志库接入耗时约 20 分钟。主要成本来自二次写入确认、角色串行交接、重复上下文读取、无关规范同步和子角色等待，而不是实现本身。

此前将流程改成“默认 Main-only，只有用户点名才启用多角色”能够止损，但也使多角色调度过度依赖用户判断。目标状态应由 Superpowers 选择工作方法，并在确有独立职责时按需调用角色。

## 目标

1. `superpowers:using-superpowers` 成为默认流程入口和 Skill 选择器。
2. Main 默认内联工作，不因任务涉及产品、UI 或代码就自动创建角色。
3. Superpowers 在出现独立决策、独立实施或独立审查需要时调用多角色。
4. `multi-agent-collaboration` 降级为轻量角色适配器，不再实现第二套工作流引擎。
5. Product、Designer、Coder、Reviewer 保留稳定职责和权限，但实例由 Superpowers 按任务创建。
6. 精确 Skill 所有权下沉到四个 Agent TOML，仅加载实际启动角色的配置。
7. 保留用户写入门禁、项目规则、Android/Flutter 架构约束和外部 Skill 副作用限制。

## 非目标

- 不新增 resolver、Registry、Doctor 或运行时编排代码。
- 不复制、包装或修改 Superpowers 及其他外部 Skill。
- 不要求所有任务使用多 Agent。
- 不要求 Main 永远只做编排；普通实现可以由 Main 直接完成。
- 不保留固定 Agent 单例、全局角色登记表或自定义生命周期状态机。
- 不因本次设计修改具体 Android 或 Flutter 项目规则。
- 不自动提交 Git、创建分支、PR、Issue 或执行发布动作。

## 方案比较

### 方案 A：Superpowers 主流程，多角色按需适配

`using-superpowers` 先选择最小适用流程。Main 默认执行；只有当前 Superpowers Skill 需要独立决策、实施、并行调查或审查时，才加载 `multi-agent-collaboration` 并创建相应角色。

优点：

- 只有真正委派时才付出 Agent 和上下文成本。
- 直接复用 Superpowers 的调试、规划、TDD、验证、委派和审查流程。
- 多角色仍保留清晰权限边界。
- 不需要额外配置解析器。

缺点：

- 必须明确 Superpowers 与角色适配器的主从关系。
- 四个 Agent TOML 需要成为各自 Skill 所有权的权威来源。

本设计采用方案 A。

### 方案 B：完整 Superpowers 生命周期默认启用

所有非简单任务默认经过 brainstorming、计划、worktree、TDD、逐任务 Coder、逐任务 Reviewer 和最终 Reviewer。

不采用原因：`subagent-driven-development` 本身要求每个任务使用新 Implementer、任务审查和最终审查。对小型维护任务仍然过重，不能解决耗时问题。

### 方案 C：多角色只由用户点名

Main 始终独立工作，只有用户明确要求 Product、Designer、Coder 或 Reviewer 时才创建角色。

不采用原因：用户不应承担工作流调度职责；复杂产品、设计和高风险审查场景可能被漏掉。

## 总体架构

```text
用户任务
  -> superpowers:using-superpowers
  -> 选择最小适用 Superpowers Skill
  -> Main 执行当前阶段
  -> 是否需要独立角色？
       否 -> Main 继续
       是 -> multi-agent-collaboration
               -> 选择角色模板
               -> 创建临时角色实例
               -> 角色从自身 TOML 允许范围选择专业 Skill
               -> 结果返回原 Superpowers Skill
```

控制权始终属于当前 Superpowers Skill。`multi-agent-collaboration` 只在 Superpowers 已决定委派后加载，不能作为收到用户任务后的默认入口。

## Superpowers 与角色映射

| 当前流程 | 默认执行者 | 何时创建角色 |
|---|---|---|
| 说明、查询、机械修改 | Main | 不创建 |
| `superpowers:systematic-debugging` | Main | 存在多个独立问题域且可并行时，为各问题创建 Coder |
| `superpowers:brainstorming` | Main | 出现未决产品决策时创建 Product；出现未决设计决策时创建 Designer |
| `superpowers:writing-plans` | Main | 默认不创建角色 |
| `superpowers:test-driven-development` | Main 或当前 Coder | 不因 TDD 本身创建角色 |
| `superpowers:dispatching-parallel-agents` | Main 调度 | 每个独立问题域创建一个 Coder |
| `superpowers:executing-plans` | Main | 默认内联执行，不创建 Coder |
| `superpowers:subagent-driven-development` | Main 调度 | 按计划任务创建新的 Coder，并按该 Skill 的规则创建任务 Reviewer 和最终 Reviewer |
| `superpowers:requesting-code-review` | Main 调度 | 创建独立 Reviewer |
| `superpowers:verification-before-completion` | 当前执行者 | 只收集新鲜证据，不自动创建 Reviewer |

## 角色触发条件

### Product

只有 `brainstorming` 发现会改变实现结果、且仓库事实没有唯一答案的产品决策时创建，例如：

- 产品范围或业务规则存在多个合理选项。
- 账号、支付、权限、数据保留或流程语义未确定。
- 验收标准无法从用户目标或现有规范唯一推导。

仅仅“任务涉及产品功能”不能触发 Product。Product 输出决策后结束，不默认参与实现或最终验收。

### Designer

只有 `brainstorming` 发现会改变实现结果、且设计源或仓库先例没有唯一答案的设计决策时创建，例如：

- 页面结构、交互状态或视觉取舍未确定。
- Figma/Stitch/截图缺少错误、空态、加载、键盘、横屏或可访问性状态。
- 新设计没有可复用的组件和交互先例。

已有权威设计源或唯一仓库先例时由 Main 继续，不创建 Designer。

### Coder

Main 默认可以直接实现。只有委派明显有价值，或当前 Superpowers Skill 明确要求子 Agent 时创建 Coder：

- `dispatching-parallel-agents` 已确认存在互不依赖的问题域。
- `subagent-driven-development` 正在执行包含独立任务的实施计划。
- 一个实施任务可独立交付、边界清晰，委派能减少主上下文和墙钟时间。

根因未明的 Bug 先由 Main 使用 `systematic-debugging` 定位，不能先派 Coder 猜修复。紧密耦合、共享文件或共享状态的实现不得并行。

### Reviewer

验证和审查分离：

- `verification-before-completion` 由当前执行者运行，用新鲜证据证明测试、构建或静态检查结果。
- Reviewer 只在需要独立判断时创建。

Reviewer 的触发来源包括：

- `superpowers:requesting-code-review`。
- `superpowers:subagent-driven-development` 的任务审查或最终审查。
- 用户明确要求 review、审查或复审。
- 大型、高风险、跨模块、公共 API、持久化格式或核心状态流变更，当前 Superpowers 流程判断需要独立审查。

普通机械修改、局部配置和有针对性验证的小修复不自动创建 Reviewer。

## 角色实例

Product、Designer、Coder、Reviewer 是稳定角色类型和权限模板，不是固定单例。

- Superpowers 可以按任务创建临时角色实例。
- `subagent-driven-development` 可以为不同任务创建不同 Coder。
- 任务 Reviewer 与最终 Reviewer 可以是不同实例。
- 每个实例只接收当前任务所需的有界上下文。
- 不维护跨任务 `agent_id` 登记表。
- 不要求同一角色跨阶段复用。
- 不允许角色越权：Coder 不审查自己，Reviewer 不修代码，Product 不决定视觉实现，Designer 不扩大产品范围。

实例的创建、恢复、替换、重试和关闭遵循调用它的 Superpowers Skill，不由 `multi-agent-collaboration` 重新定义。

## 配置责任

### `multi-agent-collaboration`

只保留：

- 该 Skill 只能在 Superpowers 已决定委派后使用。
- Product、Designer、Coder、Reviewer 的选择条件。
- 角色不可越权规则。
- 有界上下文和最小返回契约。
- 控制权返回调用方的规则。

删除：

- `SIMPLE`、`STANDARD`、`COMPLEX`、`HIGH_RISK` 分类。
- `INTAKE -> PRODUCT -> DESIGN -> CODER -> REVIEW` 生命周期。
- 固定 Agent 单例、登记、复用和 `agent_id` 规则。
- 默认 Product 最终验收。
- 默认 Reviewer 门禁。
- 全角色完整 Skill allowlist。
- 重复的完成门禁和验证流程。
- Superpowers 已定义的重试、worktree、TDD、审查和分支流程。

目标长度约 60-100 行。

### `agents/codex/product.toml`

保存 Product 权限、输入输出和产品类 Skill 所有权。只处理范围、业务规则、流程语义和验收决策。

### `agents/codex/designer.toml`

保存 Designer 权限、输入输出和设计类 Skill 所有权。只处理 UI、交互、状态、视觉资源和可访问性决策。

### `agents/codex/coder.toml`

保存 Coder 权限、输入输出和实现类 Skill 所有权。只处理明确任务范围内的实现、调试和重构。

### `agents/codex/reviewer.toml`

保存 Reviewer 只读权限、输入输出和审查/设备证据类 Skill 所有权。只做独立判断，不直接修复。

Agent TOML 是精确 Skill 所有权的权威来源。`multi-agent-collaboration` 不再重复完整 allowlist。

## 委派契约

Main 发送的最小上下文：

```yaml
goal: 当前角色要解决的一个目标
scope: 允许读取或修改的范围
exact_sources: 必须读取的文件、规范或证据
constraints: 项目规则、写入门禁和禁止事项
selected_skill: 指定 Skill，或允许角色选择的最小范围
expected_output: 当前 Superpowers 流程需要的返回内容
```

禁止发送：

- 完整聊天记录。
- 全仓库转储。
- 与当前角色无关的规范和角色输出。
- 所有可用 Skill 的完整列表。
- 重复的状态、证据和空字段。

角色最小返回：

```yaml
status: READY | PASS | REWORK | BLOCKED
result: 影响主流程下一步的结论
evidence: 必要证据
blockers: 仅失败时提供
```

字段为空时省略。角色结果返回调用它的 Superpowers Skill，不能直接向用户宣布整个任务完成。

## 失败处理

角色创建失败、超时或返回 `BLOCKED` 时，控制权立即返回调用它的 Superpowers Skill。

`multi-agent-collaboration` 不得：

- 自行创建替身角色。
- 将同一任务静默交给 Main 重做。
- 扩大上下文后重新派发。
- 覆盖 Superpowers 的重试次数和停止条件。

具体处理：

- SDD 中 Coder 或 Reviewer 失败：按 SDD 的 fix-loop、恢复或新实例规则处理。
- 并行调查中某个 Coder 失败：其他独立任务继续，失败项返回 Main。
- Product/Designer 缺少事实：返回 `brainstorming`，由 Main 向用户澄清。
- Reviewer 返回 `REWORK`：返回当前 Superpowers 审查流程，由原执行者或该流程选定的新 Coder 修复。

用户门禁、项目规则和角色权限优先于外部 Skill。外部示例不能授权提交、分支、PR、Issue、依赖变更、破坏性删除或技术栈迁移。

## 目标文件

后续实施预计修改：

- `skills/multi-agent-collaboration/SKILL.md`
- `agents/codex/product.toml`
- `agents/codex/designer.toml`
- `agents/codex/coder.toml`
- `agents/codex/reviewer.toml`
- `README.md`

不新增运行时代码、Registry 或 Doctor。

## 验证

### 场景验证

1. 明确的单一 Bug：Main 使用 debugging/TDD/verification，不加载多角色。
2. 未明确产品规则的新功能：brainstorming 创建 Product，结论返回 Main。
3. 设计源缺少关键交互状态：brainstorming 创建 Designer。
4. 两个独立 Bug：dispatching-parallel-agents 创建两个 Coder。
5. 多任务实施计划：SDD 按任务创建 Coder 和 Reviewer。
6. 普通小改完成：verification 收集证据，不创建 Reviewer。
7. 大型或高风险功能：requesting-code-review 创建 Reviewer。
8. 角色超时：控制权返回调用它的 Superpowers Skill。
9. 紧密耦合实现：Main 或单个 Coder 串行执行，不并行。
10. 外部 Skill 提议提交或建 PR：项目门禁覆盖该建议。

### 静态验证

- 对 `multi-agent-collaboration` 运行 `quick_validate.py`。
- 使用 Python `tomllib` 解析四个 Agent TOML。
- 运行 `git diff --check`。
- 搜索确认旧复杂度分类、固定 Agent 单例和默认角色链已从活跃契约删除。
- 核对 README 与实际触发顺序一致。

## 验收标准

- 普通任务从 `using-superpowers` 开始，不自动加载 `multi-agent-collaboration`。
- Main 可以直接分析、实现和验证普通任务。
- 多角色只由当前 Superpowers Skill 在明确委派点触发。
- Product/Designer 只在存在未决决策时启动。
- Coder 只在委派有价值或委派型 Superpowers Skill 要求时启动。
- Reviewer 只在需要独立审查时启动；verification 本身不创建 Reviewer。
- SDD 可以按任务创建新的 Coder/Reviewer，不受固定单例限制。
- Skill 所有权位于对应 Agent TOML，不在协作 Skill 中重复大表。
- 角色失败回到调用它的 Superpowers Skill，不建立第二套重试逻辑。
- 项目中不增加 resolver、Registry、Doctor 或其他编排程序。


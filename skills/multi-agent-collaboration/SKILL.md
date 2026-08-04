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

# 土豆姐 pstack 技能速查

在 Codex 对话中输入技能名和需求，例如 `$poteto-mode 排查首页加载慢的问题，找到原因并验证修复效果。` Antigravity 中可以直接写技能名和需求，具体调用方式以客户端为准。

大多数技能需要明确指定。示例中的 `$` 用于 Codex，复制时可以替换任务内容。部分技能依赖子代理、浏览器、形式化验证工具或 Cursor 功能，实际能力取决于当前环境。

## 日常工作

| 技能 | 作用 | 直接使用示例 |
| --- | --- | --- |
| poteto-mode | 按土豆姐工作方式执行并验证 | `$poteto-mode 修复首页加载慢的问题并验证。` |
| poteto-help | 帮你选择技能 | `$poteto-help 我要检查 Flutter 页面，应该用哪个技能？` |
| figure-it-out | 规划复杂或无人值守任务 | `$figure-it-out 规划并完成清理应用的发布准备。` |
| architect | 设计数据结构和模块接口 | `$architect 设计清理任务的数据模型和模块接口。` |
| blast-radius | 检查改动的影响范围 | `$blast-radius 检查修改登录状态可能影响哪些页面。` |
| how | 解释代码如何工作 | `$how 首页数据是怎么加载的？` |
| why | 查找设计原因 | `$why 为什么这里使用本地缓存？` |
| pstack-teach | 通俗讲解代码和原因 | `$pstack-teach 帮我理解项目的广告加载流程。` |
| bro | 用大白话重述 | `$bro 用大白话解释你刚才的结论。` |
| in-your-own-words | 复述需求 | `$in-your-own-words 说说你对我刚才需求的理解。` |
| sharpen | 把任务要求写得更明确 | `$sharpen 帮我完善“修复所有 UI 问题”的任务描述。` |
| reframe | 用专业术语重新描述问题 | `$reframe 帮我整理这个产品需求并补充专业术语。` |
| recall | 恢复近期工作上下文 | `$recall 整理这个任务已经完成和未完成的工作。` |
| ketchup | 总结会话进展 | `$ketchup 总结我离开后发生的事和待办。` |
| ketchup-video | 用视频总结进展 | `$ketchup-video 把本次进展做成简短视频。` |
| show-me-your-work | 记录长任务的决策 | `$show-me-your-work 托管修复任务并记录关键决策。` |
| automate-me | 将工作偏好整理为技能 | `$automate-me 根据我的工作习惯创建个人技能。` |
| reflect | 将经验写入现有技能 | `$reflect 总结本次反复出现的问题并更新相关技能。` |
| setup-pstack | 配置 Cursor 中的模型规则 | `$setup-pstack 配置 pstack 使用的模型。` |

## 开发与检查

| 技能 | 作用 | 直接使用示例 |
| --- | --- | --- |
| pstack-tdd | 用测试驱动修复或开发 | `$pstack-tdd 先写失败测试，再修复重复提交。` |
| create-verification-skill | 创建项目实际操作验证技能 | `$create-verification-skill 为 Cleaner 创建逐页验证技能。` |
| maintain-verification-skill | 更新项目验证技能 | `$maintain-verification-skill 更新 Cleaner 的页面验证流程。` |
| create-formal-verification-skill | 创建形式化验证技能 | `$create-formal-verification-skill 验证订单状态流转。` |
| maintain-formal-verification-skill | 维护形式化验证 | `$maintain-formal-verification-skill 更新订单状态验证模型。` |
| statechart | 检查状态模型并绘图 | `$statechart 检查支付状态模型并生成状态图。` |
| benchmark-checklist | 检查性能测量是否可信 | `$benchmark-checklist 检查启动耗时的测量方法。` |
| correct | 防止重复出现的问题 | `$correct 分析项目反复出现的错误并增加约束。` |
| no-comments | 审查代码注释 | `$no-comments 检查这次修改中的注释。` |
| no-prose | 将可执行规则转成检查 | `$no-prose 检查项目规范中可以自动验证的规则。` |
| typescript-best-practices | 检查 TypeScript 实践 | `$typescript-best-practices 检查这个 TypeScript 模块。` |
| technical-writing | 编写技术文档 | `$technical-writing 为这个接口编写使用说明。` |
| pstack-unslop | 精简和润色文本 | `$pstack-unslop 精简这份发布说明。` |
| make-bot-ui | 面向自动化工具改进界面 | `$make-bot-ui 检查并改进页面的自动化操作体验。` |
| arena | 比较多个候选方案 | `$arena 比较几个首页布局方案并选出最佳方案。` |
| interrogate | 质疑方案并找盲点 | `$interrogate 审查这个广告商业化方案的漏洞。` |
| swarm | 并行拆分任务 | `$swarm 并行检查各页面的 UI 问题。` |

## 决策原则

这些技能也可以单独指定，适合要求 AI 特别关注某个问题。

| 技能 | 作用 | 直接使用示例 |
| --- | --- | --- |
| principle-attack-the-premise | 检查反复失败的共同假设 | `$principle-attack-the-premise 两次修复都失败了，检查共同假设。` |
| principle-boundary-discipline | 在系统边界验证输入 | `$principle-boundary-discipline 检查接口输入和错误处理。` |
| principle-build-the-lever | 用可复用工具完成或证明工作 | `$principle-build-the-lever 为批量迁移设计验证工具。` |
| principle-encode-lessons-in-structure | 将重复经验变成约束 | `$principle-encode-lessons-in-structure 防止重复引入同类错误。` |
| principle-exhaust-the-design-space | 比较多个新设计 | `$principle-exhaust-the-design-space 比较三个清理页交互方案。` |
| principle-experience-first | 优先考虑用户体验 | `$principle-experience-first 调整首次清理流程。` |
| principle-explain-the-number | 核实指标含义和测量 | `$principle-explain-the-number 检查启动耗时下降的数据。` |
| principle-fix-root-causes | 追查并修复根因 | `$principle-fix-root-causes 排查页面偶发白屏。` |
| principle-foundational-thinking | 先确定基础数据结构 | `$principle-foundational-thinking 设计清理任务状态。` |
| principle-guard-the-context-window | 控制上下文占用 | `$principle-guard-the-context-window 整理大型项目的调查结果。` |
| principle-laziness-protocol | 用最小改动解决问题 | `$principle-laziness-protocol 简化这次修复。` |
| principle-make-operations-idempotent | 保证重试结果一致 | `$principle-make-operations-idempotent 检查支付回调重试。` |
| principle-migrate-callers-then-delete-legacy-apis | 迁移调用方并清理旧接口 | `$principle-migrate-callers-then-delete-legacy-apis 迁移旧的缓存接口。` |
| principle-minimize-reader-load | 降低代码阅读成本 | `$principle-minimize-reader-load 简化这段调用链。` |
| principle-model-the-domain | 用模型表达业务状态 | `$principle-model-the-domain 设计购买和恢复购买状态。` |
| principle-never-block-on-the-human | 自主处理可逆选择 | `$principle-never-block-on-the-human 自行处理常规可逆决策。` |
| principle-outcome-oriented-execution | 按目标完成迁移 | `$principle-outcome-oriented-execution 完成路由迁移并验证。` |
| principle-prove-it-works | 用实际运行结果验证 | `$principle-prove-it-works 验证清理按钮确实能完成操作。` |
| principle-redesign-from-first-principles | 从需求出发重新审视设计 | `$principle-redesign-from-first-principles 重新设计广告位。` |
| principle-separate-before-serializing-shared-state | 先隔离并发共享状态 | `$principle-separate-before-serializing-shared-state 检查并发写入。` |
| principle-sequence-verifiable-units | 分成可逐项验证的工作 | `$principle-sequence-verifiable-units 逐页修复并验收 UI。` |
| principle-subtract-before-you-add | 先清理冗余再开发 | `$principle-subtract-before-you-add 清理废弃代码后实现新功能。` |
| principle-test-behavior-not-implementation | 测试用户可观察的行为 | `$principle-test-behavior-not-implementation 测试购买恢复流程。` |
| principle-type-system-discipline | 用类型约束有效状态 | `$principle-type-system-discipline 检查订单状态的类型设计。` |

`pstack-tdd`、`pstack-teach` 和 `pstack-unslop` 是本项目为避免同名冲突使用的名称。`setup-pstack` 面向 Cursor 的模型配置，Codex 和 Antigravity 使用各自环境中可用的能力。

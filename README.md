# client-ai

`client-ai` 用于集中管理客户端研发场景下的 AI 辅助资产，当前沉淀为可复用的 `skills`、Codex custom agents 与 Codex plugins。这些资产面向 Android 客户端、Stitch/UI 设计、代码质量治理、多 Agent 协作、架构可视化、设计评审和文档反向梳理等工作流，便于在不同 AI 编码工具之间复用同一套规范。

> 当前仓库仍在整理中：已有内容以 `skills/` 和 `agents/codex/` 为主；`commands/`、`rules/` 已预留目录，但暂未放入可用文件。

## 目录结构

```text
client-ai/
├── .agents/
│   └── plugins/
│       └── marketplace.json   # repo-local Codex plugin marketplace
├── agents/
│   └── codex/               # Codex custom agents 配置
├── commands/                # 预留：命令模板或快捷指令
├── install-link-client-skills
├── plugins/
│   ├── architecture-visualization/
│   └── design-review/
├── rules/                   # 预留：通用规则、项目规则或工具规则
└── skills/
    ├── link-client-skills   # 将本仓库 skill 链接到目标 AI 工具目录的脚本
    ├── wilder-app-develop-work-flow/
    ├── wilder-in-app-purchase-work-flow/
    ├── wilder-skill-iteration-work-flow/
    ├── wilder-store-aso-work-flow/
    ├── agent-harness/
    ├── multi-agent-collaboration/
    ├── before-you-build/
    ├── design-system-patterns/
    ├── interaction-design/
    ├── taste-quality-gate/
    ├── animation-vocabulary/
    ├── apple-design/
    ├── emil-design-eng/
    ├── find-animation-opportunities/
    ├── improve-animations/
    ├── review-animations/
    ├── error-handling-patterns/
    ├── marketingskills/       # 上游 Marketing Skills 的许可证
    ├── harmonyos-dev/
    ├── harmonyos-review/
    ├── harmonyos-design/
    ├── review-harmonyos-design/
    ├── deveco-cli/
    ├── android_ui_verification/
    ├── android-reverse-engineering/
    ├── app-store-optimization/
    ├── aso-agent/
    ├── code-simplifier/
    ├── code-rewrite-similarity/
    ├── coding-standards-by-wilder/
    ├── design-md/
    ├── frontend-design/
    ├── impeccable/
    ├── page-route-book/
    ├── google-play-aso-stack/
    ├── project-release/
    ├── reverse-doc-skill/
    ├── solution-architecture-by-wilder/
    ├── skill-writer/
    ├── find-skills/
    ├── stitch-design-taste/
    ├── stitch-ui-design/
    ├── touch-release/
    ├── ui-ux-pro-max/
    └── ui-pixel-replication-by-wilder/
```

## 核心功能

### 1. Skill 资产集中管理

每个 skill 使用独立目录维护，核心入口为 `SKILL.md`。部分 skill 还带有辅助文件，例如：

- `agents/openai.yaml`：特定 Agent 的配置补充。
- `references/`：工具说明、提示词或流程参考。

### 2. Codex 和 Antigravity 技能链接

`link-client-skills` 默认把仓库里的全部 Skill 链接到当前用户的 Codex（桌面版和 CLI）和 Antigravity（App、IDE 和 CLI）。技能来源由 `skills/` 下的 `SKILL.md` 自动发现。

| 平台 | 用户级目录 | 项目级目录 |
| --- | --- | --- |
| Codex | `~/.agents/skills` | `.agents/skills` |
| Antigravity | `~/.gemini/config/skills` | `.agents/skills` |

两边共用同一个项目目录。终端面板默认选中 `Link(global)`，按回车使用这个范围，也可以选择 `Link(project)`、`Link(both)` 或 `Reset(project)`。非交互运行默认使用全局范围。

在仓库根目录安装命令：

```bash
./install-link-client-skills
```

命令安装在 `~/.local/bin`。也可以直接运行 `python3 skills/link-client-skills`。

```bash
# 默认将全部 Skill 链接到当前用户的 Codex 和 Antigravity
link-client-skills

# 仅配置当前项目
link-client-skills --scope project

# 仅配置指定项目
link-client-skills --project-root /path/to/project

# 同时配置全局和指定项目
link-client-skills --scope both --project-root /path/to/project

# 仅向 Codex 用户级目录链接指定技能
link-client-skills --agents codex --skills aso-agent,find-skills

# 先查看计划与冲突
link-client-skills --dry-run

# 移除本脚本来源的项目级或全局链接
link-client-skills --scope project --reset
link-client-skills --scope global --reset
```

`--agents` 接受 `codex`、`antigravity` 或 `all`。项目模式写入共享的 `.agents/skills`，两个平台均可发现其中的技能。项目模式选中 `multi-agent-collaboration` 时，会为 Codex 链接自定义角色到 `.codex/agents`。用 `--no-codex-agents` 跳过，或用 `link-client-skills --codex-agents all` 只链接当前项目的角色。角色与技能一起安装时，传入 `--codex-agents all --skills all`。

`link-client-skills --install-superpowers` 单独安装 Codex 原生插件。需要同时链接技能时，传入 `--skills`。

目标名称有冲突时，脚本会列出路径并在覆盖前询问。预览只打印计划。重置只移除指向本次技能、角色或规则来源的链接，`--reset` 默认作用于项目范围。已有会话可能需要重新加载技能或重启。

#### Wilder Mode 自动选择技能

在任意项目的新对话里直接写目标。需要先查看选技效果时，加上“只预览”。

| 平台 | 调用示例 |
| --- | --- |
| Codex | `$wilder-mode 排查 Flutter 相册滚动掉帧，修复后用相同设备对比慢帧数。` |
| Antigravity | `/wilder-mode 只预览，检查 Android 内存泄漏和 iOS 恢复购买应选哪些技能，如何验收？` |

每次链接技能时，脚本都会刷新 [wilder-mode](skills/wilder-mode/SKILL.md) 的本地 `skills-index.json`，覆盖当前来源下所有含 `SKILL.md` 的一级目录。单项 Link 也会刷新完整索引。`--dry-run` 只预览，`--reset` 只处理链接。更改技能名称或描述后重新执行 `link-client-skills --scope global`。

模式会按目标检索候选，读取选中的说明并报告验证结果。可用 `python3 ~/.agents/skills/wilder-mode/scripts/catalog.py --list` 查看索引，或把 `--list` 换成 `ASO GA4 转化漏斗` 查看候选。插件缓存和其他独立安装目录由各平台管理。

#### Ponytail

仓库收录 [Ponytail 5.3.3](https://github.com/DietrichGebert/ponytail/tree/ebd8654c2c627f721eb8f9c0d1bd4090a29f9e10) 的 6 个技能。全量链接会自动纳入它们。只为 Antigravity 分发 Ponytail 时，可在本仓库运行以下命令。

```bash
python3 skills/link-client-skills --agents antigravity --scope both \
  --skills ponytail,ponytail-audit,ponytail-debt,ponytail-gain,ponytail-help,ponytail-review
```

选中主技能 `ponytail` 时，脚本会一并链接 Antigravity 的常驻规则。全局写入 `~/.gemini/config/rules/ponytail.md`，项目写入 `.agents/rules/ponytail.md`。常驻规则默认采用 `full`，切换模式作用于当前对话。Antigravity 的上游实现没有跨会话保存模式的钩子。

### 3. Codex 插件市场

`client-ai` 也维护 repo-local Codex plugin marketplace，用来分发原生 Codex 插件，而不是把插件内容复制成普通 skill。

Marketplace 文件：

```text
/Users/salton/codeGit/client-ai/.agents/plugins/marketplace.json
```

当前插件：

| Plugin | 来源 | 用途 |
| --- | --- | --- |
| `architecture-visualization` | Qoder `architecture-visualization` 转换为 Codex plugin | 架构建模、流程图、依赖影响、部署拓扑、演进计划、风险评审、架构健康检查 |
| `design-review` | Qoder `design-review` 转换为 Codex plugin | 设计契约、UI 对齐、视觉回归、可访问性、组件库一致性、设计债、响应式评审 |

首次安装到 Codex：

```bash
codex plugin marketplace add /Users/salton/codeGit/client-ai
codex plugin add architecture-visualization@client-ai
codex plugin add design-review@client-ai
```

安装后，Superpowers 工作流在决定创建独立角色时，通过对应 Agent TOML 调用这些插件的原生 Skill，例如：

- `architecture-visualization:system-modeler`
- `architecture-visualization:dependency-impact-analyzer`
- `architecture-visualization:risk-quality-reviewer`
- `design-review:design-qa`
- `design-review:ui-alignment-review`
- `design-review:accessibility-review`

原则：插件能力保持插件形态；`client-ai/skills/multi-agent-collaboration` 只负责按 Superpowers 的委派决定选择角色，精确 Skill 所有权由对应 Agent TOML 维护。

角色对应插件：

| 角色 | 默认插件 | 使用边界 |
| --- | --- | --- |
| Product | `architecture-visualization` | 用于业务流、数据流、范围影响和验收标准判断；不主导设计评审插件 |
| Designer | `design-review`, `architecture-visualization` | `design-review` 是主责插件；`architecture-visualization` 只用于页面流、状态流和架构约束表达 |
| Coder | `architecture-visualization`, `design-review` | `architecture-visualization` 是实现前/实现中的架构理解插件；`design-review` 只用于按设计评审结果修 UI |
| Reviewer | `architecture-visualization`, `design-review` | 被独立审查流程创建时，检查架构风险/健康与设计 QA/视觉/a11y/设计债 |

插件主责：

| Plugin | 主责角色 | 协作角色 |
| --- | --- | --- |
| `architecture-visualization` | Coder, Reviewer | Product, Designer |
| `design-review` | Designer, Reviewer | Coder |

### 功能交付的设计先行门禁

**wilder-app-develop-work-flow**（`wilder-app-develop-work-flow`）是共享功能交付约束，不替换下面的Superpowers编排。新增或重做客户端功能时，先在原交互框架内完成Web高保真稿，实际启动并保持预览服务、验证页面与资源并交付可点击链接，用户确认后才对照实现目标Android/iOS/Flutter；已有明确平台范围优先，未交付端不能静默跳过。主题、组件与图标使用同一契约，设计/源码变动使旧检查失效，源码完成与运行验收分别记录。

四个Codex角色模板都已接入相应职责；只读角色仍不写产物，不因本技能自动创建子agent。技能包提供Python标准库检查器、模板和参考规范，可直接显式调用`$wilder-app-develop-work-flow`。检查器校验记录/哈希，不能认证用户原话、截图或运行结果，也不是所有宿主的写入拦截hook。

```bash
# 将本技能分发到 Codex 和 Antigravity 的全局与项目目录，并链接项目的 Codex 角色。
python3 skills/link-client-skills --scope both --skills wilder-app-develop-work-flow --codex-agents all --dry-run
# 去掉--dry-run实际链接；活动会话需要重载，未链接角色模板的内置agent不会被替换。
```

技能及使用方法见[wilder-app-develop-work-flow](skills/wilder-app-develop-work-flow/SKILL.md)。构建、安装、测试变更和发布仍由用户/项目授权；已有设计批准适用当前版本时不重复申请。

### 内购支付与商店页面一体化

`wilder-in-app-purchase-work-flow` 覆盖 Google Play Billing、StoreKit 和 Flutter 内购的商品报价、优惠阶段、购买/恢复、完成交易与会员权益，以及商店页面布局和交互。复用现有支付所有者；新建或重做页面时衔接 Web 先行流程，纯支付修复不强制重做设计。`paywalls` 继续负责转化建议。

可直接调用 `$wilder-in-app-purchase-work-flow`。随包提供接入清单、平台规则、验收矩阵和脱敏报价校验器；校验器只做静态一致性检查，不验证真实商店来源、不授权支付。Product/Designer/Coder/Reviewer 已按各自职责接入，未改变角色创建规则。

```bash
python3 skills/link-client-skills --scope both --skills wilder-in-app-purchase-work-flow --codex-agents all --dry-run
```

技能入口见 [wilder-in-app-purchase-work-flow](skills/wilder-in-app-purchase-work-flow/SKILL.md)。不默认安装支付依赖或修改商店商品；具体平台、价格、试用与页面采用项目规则。活动会话需重新加载才能发现新技能。

### 4. Superpowers 主导的按需多角色编排

`superpowers:using-superpowers` 是默认工作流入口，负责选择 brainstorming、debugging、planning、TDD、delegation、review 和 verification 等流程。Main 默认内联执行。

只有当前 Superpowers Skill 已决定需要独立 Product、Designer、Coder 或 Reviewer 时，才加载 `multi-agent-collaboration`。该 Skill 只做角色适配，不再负责复杂度分类、跨阶段角色实例管理或完整交付状态机。

```text
用户任务
  -> superpowers:using-superpowers
  -> 选择最小适用 Superpowers Skill
  -> Main 默认内联执行
  -> 需要独立角色时加载 multi-agent-collaboration
  -> 临时角色实例读取自己的 Agent TOML 和允许 Skill
  -> 结果返回原 Superpowers Skill
```

Product 和 Designer 仅解决 `superpowers:brainstorming` 暴露的未决决策；Coder 仅在并行、SDD 或其他明确委派点创建；Reviewer 仅在 `superpowers:requesting-code-review`、SDD、用户明确审查要求或大型/高风险任务确需独立判断时创建。`superpowers:verification-before-completion` 由当前执行者使用，本身不创建 Reviewer。

HarmonyOS 专项能力同样只在角色已被创建后按任务选择：

| 角色 | Skill | 使用条件 |
| --- | --- | --- |
| Designer | `harmonyos-design` | 已创建 Designer 且存在 HarmonyOS 设计决策 |
| Coder | `harmonyos-dev` | 已委派 HarmonyOS 实现 |
| Coder | `harmonyos-design` | 把已确认设计映射为 ArkUI |
| Coder | `deveco-cli` | 工具存在且具体命令获项目授权 |
| Reviewer | `harmonyos-review` | 调用项目已经启用独立 HarmonyOS 审查 |
| Reviewer | `review-harmonyos-design` | 审查范围包含 HarmonyOS UI、交互、适配、无障碍或动效 |

五个 HarmonyOS Skill 也随全量分发安装。是否调用仍由任务范围决定，Android、Flutter、iOS、Web 和服务端任务不调用这些 HarmonyOS Skill。

固定版本、导入范围和完整性规则见 [HarmonyOS Skill 来源记录](docs/harmonyos-skills-provenance.md)，分发许可证见 [第三方通知](THIRD_PARTY_NOTICES.md)。项目专属的 `harmonyos-development` 和 `optimizer-parity` 不属于共享资产。

#### Android 性能与设备验证

[android-performance](skills/android-performance/SKILL.md) 负责启动、掉帧、CPU 热点和内存分析。配套的 [android-emulator-qa](skills/android-emulator-qa/SKILL.md) 负责选择设备、操作界面、截图和日志。Reviewer 优先使用集中分发的技能，缺失时可使用 Codex 的 `test-android-apps` 同名技能。

按需分发用 `link-client-skills --scope global --skills android-performance,android-emulator-qa`。在 Android 项目中输入以下示例，Antigravity 将开头的 `$` 换成 `/`。

```text
$android-performance 在同一台设备上重复三次首页列表滑动，统计慢帧和 P95，用 Perfetto 定位最长帧的耗时，附原始文件路径。
```

采集需要可用的 ADB 设备。Simpleperf 的应用 CPU 采样通常需要 debuggable 或 profileable 构建。分析 heapprofd 记录时，用 `TRACE_PROCESSOR_SHELL` 指定 Perfetto 的 Trace Processor，或将其加入 PATH。

#### 代码质量

以下代码质量技能由外部工具提供。

| 角色 | 精确 Skill ID | 上游 |
| --- | --- | --- |
| Coder | `refactor` | [github/awesome-copilot](https://github.com/github/awesome-copilot/tree/main/skills/refactor) |
| Coder | `superpowers:systematic-debugging` | [obra/superpowers](https://github.com/obra/superpowers/tree/main/skills/systematic-debugging) |
| Reviewer | `code-review-and-quality` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills/tree/main/skills/code-review-and-quality) |
| Reviewer | `superpowers:verification-before-completion` | [obra/superpowers](https://github.com/obra/superpowers/tree/main/skills/verification-before-completion) |

其中 `refactor` 和 `code-review-and-quality` 作为 Codex 用户级 Skill 独立安装；`superpowers:*` 由原生插件提供。对应 Agent TOML 只引用精确 ID，并限制角色、触发条件和副作用，不包装或修改上游正文。本机首次采用的两个用户级 Skill 分别对应上游提交 `bb146c059f3c9818cbaa79fe366d013fe487bede` 和 `e270415226899ad9c6947e5474a16f28bb0a2f55`。

首次安装两个用户级 Skill：

```bash
INSTALLER="${CODEX_HOME:-$HOME/.codex}/skills/.system/skill-installer/scripts/install-skill-from-github.py"
python3 "$INSTALLER" --repo github/awesome-copilot --ref bb146c059f3c9818cbaa79fe366d013fe487bede --path skills/refactor
python3 "$INSTALLER" --repo addyosmani/agent-skills --ref e270415226899ad9c6947e5474a16f28bb0a2f55 --path skills/code-review-and-quality
```

`superpowers:systematic-debugging` 和 `superpowers:verification-before-completion` 必须由 Codex 的 Superpowers 插件提供；缺失时对应角色返回 `BLOCKED`，不得临时复制或自创替代 Skill。

## 已收录 Skills

### 项目协作与文档

| Skill | 用途 |
| --- | --- |
| `wilder-app-develop-work-flow` | wilder-app-develop-work-flow：Web设计先行，启动并验证预览服务、交付链接，确认后同步客户端；统一组件、主题、图标与分阶段证据。 |
| `wilder-in-app-purchase-work-flow` | 内购支付与商店页面一体化：真实报价/折扣、购买恢复、交易确认、会员权益和多端适配。 |
| `wilder-skill-iteration-work-flow` | 结合会话落地经验对指定 Skill 执行最小改动反哺迭代、清理无用冗余并完成代码与泄漏审计。 |
| `agent-harness` | 为项目生成 `AGENTS.md` 入口和 `doc/` 协作文档体系。 |
| `multi-agent-collaboration` | Superpowers 决定委派后使用的轻量角色适配器，负责选择 Product、Designer、Coder 或 Reviewer 并传递有界上下文。 |
| `before-you-build` | 在新产品、MVP、Agent 工作流或重大功能开工前做产品风险预检。 |
| `page-route-book` | 扫描页面、生成页面路书，并维护页面中文定位注释。 |
| `reverse-doc-skill` | 从现有代码反向生成产品文档和技术文档。 |
| `skill-writer` | 创建、更新或排查 Agent Skill 的 `SKILL.md`、frontmatter 和目录结构。 |
| `find-skills` | 使用 Skills CLI 查找可安装的 Agent Skills，并核对来源与安装方式。 |

`skill-writer` 来自 [PyTorch 上游 Skill](https://github.com/pytorch/pytorch/tree/main/.claude/skills/skill-writer)，按 BSD-3-Clause 许可保留原始 `SKILL.md`；本项目仅负责分发和角色路由。

`find-skills` 来自 [vercel-labs/skills](https://github.com/vercel-labs/skills/tree/13e4063a1cf913f5606d57d42ab83a86f5001e04/skills/find-skills)，固定到提交 `13e4063a1cf913f5606d57d42ab83a86f5001e04`。保留上游 `SKILL.md` 和仓库根目录的 MIT `LICENSE`，可通过 `link-client-skills --scope project --skills find-skills` 分发到目标项目。

### Matt Pocock 工程与生产力技能

从 [mattpocock/skills](https://github.com/mattpocock/skills/tree/5863806dd4e15c63174bee4e7515a4256792ecfa) 导入固定提交 `5863806dd4e15c63174bee4e7515a4256792ecfa` 的 38 个技能，包括 `grill-with-docs`、`code-review`、`diagnosing-bugs`、`tdd` 和 `to-spec`。本仓库将其中 23 个原本需要手动调用的技能设为允许自动触发。实验技能 [`software-factory`](https://github.com/mattpocock/skills/tree/bbadaa631c37af594e5a05c9cefacd9956136b18/skills/in-progress/software-factory) 使用上游修复 YAML 后的版本，合计 39 个。MIT 许可证见 [LICENSE](skills/mattpocock-skills/LICENSE)。

`link-client-skills` 会自动发现这些技能。全量分发使用 `link-client-skills --scope global`，项目内可用 `link-client-skills --scope project --skills code-review,diagnosing-bugs,tdd` 按需选择。已用 Skills CLI 安装过时，可先加 `--dry-run` 检查同名目录；若 Codex 原生插件也已启用，同一技能可能出现多个来源。

只向 Antigravity 全量分发本仓库的技能，可用 `link-client-skills --agents antigravity`。加上 `--scope both` 也会链接当前项目。Antigravity 支持用 `/技能名` 调用，例如 `/tdd` 和 `/software-factory`。其中 `claude-handoff` 和 `git-guardrails-claude-code` 分别依赖 Claude CLI 和 Claude Code 的钩子配置。

需要配置工单跟踪、分诊标签或领域文档位置的项目，可在对应项目里调用 `setup-matt-pocock-skills`。

### 多 Agent 角色方法

| Skill | 用途 |
| --- | --- |
| `design-system-patterns` | 将设计事实映射为组件、token、资源和命名约束。 |
| `interaction-design` | 定义交互流、状态表、反馈、取消、重试和恢复行为。 |
| `taste-quality-gate` | 对新视觉、重设计、首屏、订阅页等做最终视觉质量检查。 |
| `error-handling-patterns` | 处理网络、文件、权限、系统 API、计费、广告、并发和生命周期等失败路径。 |

### 编码规范与质量治理

| Skill | 用途 |
| --- | --- |
| `coding-standards-by-wilder` | 跨项目通用编码规范，覆盖命名、状态、错误处理、测试和结构组织。 |
| `code-simplifier` | 简化最近修改的代码，保持行为并提升可读性和可维护性。 |
| `code-rewrite-similarity` | 按功能重写项目并检查新旧代码相似度。 |

`code-simplifier` 来自 [simonwong/skills](https://github.com/simonwong/skills)，固定到提交 `c722e47d2e89ec01038bdad8dc829ca18e076c3f`，许可证为 MIT。本仓库允许 Codex 在任务匹配时自动调用。

### 规划、架构与流程

| Skill | 用途 |
| --- | --- |
| `solution-architecture-by-wilder` | 设计或调整系统架构时，梳理职责、接口、数据流和权衡。 |

### UI、Stitch 与设计

| Skill | 用途 |
| --- | --- |
| `ui-ux-pro-max` | 基于上游设计数据和检索脚本，为 Web、移动端和桌面端任务提供 UI/UX 方向、设计系统和实现建议。 |
| `frontend-design` | 为新 UI 或现有 UI 重塑提供有辨识度的视觉方向、排版、布局、动效和自我审查原则。 |
| `impeccable` | 为 Web、iOS 和 Android 界面提供设计规划、UX 审查、质量审计、视觉打磨及浏览器迭代工作流。 |
| `design-md` | 分析 Stitch 项目并生成语义化 `DESIGN.md`。 |
| `stitch-design-taste` | 为 Google Stitch 生成高质量视觉风格约束和设计系统提示。 |
| `stitch-ui-design` | 编写 Google Stitch UI/UX 设计提示词。 |
| `stitch` | Google Stitch CLI 0.13.0 自带的设计技能。用 `npm install -g @google/stitch@0.13.0` 安装 CLI，运行 `stitch login` 登录，再用 `link-client-skills --skills stitch` 将技能分发给 Codex 和 Antigravity。 |
| `ui-pixel-replication-by-wilder` | 统一处理 Figma、截图、CSS 的 UI 像素级复刻和校验。 |

`ui-ux-pro-max` 来源于 [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill)，当前纳入上游 `v2.13.0` 生成的 Universal / Agent Standard 版本（commit `f23267105ad1f4ccd94af45d382584ad45b586f7`）。本仓库只纳入主 Skill 及其必要数据、脚本，不展开上游其它独立子 Skill；链接到 `.agents/skills` 后即可使用。

`frontend-design` 来源于 [anthropics/skills](https://github.com/anthropics/skills)，固定到提交 `34040c9c568585f6929bedeaad110ad08f079624`，保留上游 `SKILL.md` 和 `LICENSE.txt`（Apache 2.0）。本次只纳入 Skill 资产，不复制 Anthropic 的插件配置或其它示例 Skill。

`impeccable` 来源于 [pbakaus/impeccable](https://github.com/pbakaus/impeccable/tree/5bf0a069dc857e1b5f4b090e004d9d5b231416ca/.agents/skills/impeccable)，纳入上游 `4.6.0` 的 Codex / Agent Standard 版本，固定到提交 `5bf0a069dc857e1b5f4b090e004d9d5b231416ca`。保留完整 `SKILL.md`、`reference/`、`agents/`、`scripts/`，以及上游 Apache-2.0 `LICENSE` 和 `NOTICE.md`。

通过 `link-client-skills --scope project --skills impeccable` 分发到目标项目后，可使用 `$impeccable audit`、`$impeccable critique` 或 `$impeccable polish`。缺少可用引擎时，启动器按 `scripts/VERSION`（本次为 `0.1.15`）下载并校验对应引擎，保存到用户缓存；本仓库集中管理 Skill 资产，自动检测 hooks 和浏览器扩展由目标项目按需配置。

### 动效与设计工程

| Skill | 用途 |
| --- | --- |
| `emil-design-eng` | UI 精修、组件设计和动效决策的综合设计工程原则。 |
| `review-animations` | 按严格标准独立审查现有动效实现。 |
| `improve-animations` | 只读审计整个代码库的动效，并生成可执行改进计划。 |
| `find-animation-opportunities` | 发现真正值得增加动效的位置，并拒绝无意义动效。 |
| `animation-vocabulary` | 把模糊动效描述映射为准确术语。 |
| `apple-design` | Apple 风格的界面、手势、物理动效和设计原则，面向 Web 实现。 |

以上 6 个 Skill 来自 [emilkowalski/skills](https://github.com/emilkowalski/skills)，固定到提交 `6bf24434f7730ad169077756cf9c7cd7bd675fc6`，许可证为 MIT。正文和辅助文件保持上游内容；仅将 `review-animations` 的非标准顶层字段无损下沉到 `metadata` 以通过 Codex 校验。`multi-agent-collaboration` 只负责角色路由；Android/Flutter 不得照搬其中的 CSS、WAAPI 或 React 实现。

### 移动端专项

| Skill | 用途 |
| --- | --- |
| `android_ui_verification` | 旧版兼容入口，Reviewer 默认优先使用 `android-emulator-qa`。 |
| `android-reverse-engineering` | 对 APK、XAPK、JAR 或 AAR 做反编译、接口提取和调用链分析。 |
| [`funup-image-request-sizing`](skills/funup-image-request-sizing/SKILL.md) | 确定 Funup Android 图片加载宽高，核对 OSS 下载规格、Glide 解码目标及尺寸清单。 |
| `app-store-optimization` | App Store 和 Google Play 的 ASO 研究、优化与跟踪。 |
| `aso-agent` | 面向任意 Android 应用的多渠道 Google Play 关键词研究、证据审计、文案检查与变化对比。 |
| `google-play-aso-stack` | Google Play 商店元数据、素材、实验、本地化和评价策略专项。 |
| `wilder-store-aso-work-flow` | 跨项目通用的应用商店日常数据分析、关键词热度排位归因、GA4 漏斗诊断与可视化报告生成。 |
| `project-release` | 按项目事实编排版本检查、构建、发布和发布后验证。 |
| `touch-release` | 移动端发布流水线、Fastlane、签名、CI 和 beta 分发。 |

`aso-agent` 从本机 `/Users/salton/.codex/skills/aso-agent/` 导入，保留 `SKILL.md`、`agents/openai.yaml`、`references/` 和 Python 标准库脚本，排除缓存文件。可通过 `link-client-skills --scope project --agents codex --skills aso-agent` 分发到目标项目。

### 营销与增长专项

已纳入 [coreyhaines31/marketingskills 的 53 个技能](https://github.com/coreyhaines31/marketingskills/tree/913b9028f33948979784d5fe012f604d42eb9b7c/skills)，保留各技能随附的参考、素材、脚本、评测和 [MIT 许可](skills/marketingskills/LICENSE)。

| 能力组 | Skill |
| --- | --- |
| 产品与策略 | `product-marketing`, `marketing-plan`, `marketing-ideas`, `marketing-council`, `marketing-psychology`, `customer-research`, `content-strategy`, `offers` |
| 转化与生命周期 | `cro`, `ab-testing`, `signup`, `onboarding`, `popups`, `paywalls`, `pricing`, `churn-prevention` |
| SEO 与发现 | `seo-audit`, `ai-seo`, `site-architecture`, `schema`, `programmatic-seo`, `competitors`, `competitor-profiling`, `directory-submissions`, `link-building`, `reverse-engineer-marketing` |
| 内容与分发 | `copywriting`, `copy-editing`, `emails`, `cold-email`, `social`, `sms`, `video`, `image`, `ad-creative`, `ads`, `public-relations`, `events`, `influencer-marketing` |
| 增长执行 | `launch`, `lead-magnets`, `free-tools`, `referrals`, `co-marketing`, `community-marketing`, `marketing-loops` |
| 销售与度量 | `analytics`, `attribution`, `aso`, `prospecting`, `sales-enablement`, `revops`, `conversion-tracking` |

#### 多个 App 共用一套 ASO 流程

用 [wilder-aso](skills/wilder-aso/SKILL.md) 统一流程。每个项目单独维护产品定位 `.agents/product-marketing.md` 和分析配置 `docs/aso/store-analytics.json`。同仓多品牌可用 `.agents/brands/<target>/product-marketing.md`。每个版本单独核对包名、商店与 GA4 数据流。

| 场景 | Codex 示例，Antigravity 将开头的 `$` 改成 `/` |
| --- | --- |
| 首次建档 | `$wilder-aso 为当前应用初始化 ASO，复用已有配置，建立产品定位，标出待核实项。` |
| 多项目盘点 | `$wilder-aso 只盘点 ~/codeGit 下已配置的项目，列出应用、版本和数据缺口。` |
| 每周诊断 | `$wilder-aso 对 ~/codeGit 下已配置的应用做只读周诊断，按优先级排序，每个应用只选一项实验。` |
| 单应用优化 | `$wilder-aso 优化当前应用的美国区 Google Play，交付英文文案、前三张截图方案和实验计划，仅本地草稿。` |
| 复盘 | `$wilder-aso 复盘上轮实验，比较安装转化和首次核心操作完成率，给出是否保留的依据。` |

本地清单可用 `python3 ~/.agents/skills/wilder-aso/scripts/inventory.py --parent ~/codeGit` 查看。仅扫描直属子目录。也可传多个项目路径，包括尚未配置分析的应用。实时指标需要相应商店及 GA4 读取权限。

## 使用建议

1. 将本仓库作为中心仓库维护，通过 `install-link-client-skills` 安装全局命令。
2. 执行 `link-client-skills` 配置当前用户的 Codex 和 Antigravity。
3. 单独配置项目时，在项目根目录执行 `link-client-skills --scope project`，或指定 `--project-root`。
4. 使用 `--dry-run` 预览链接与冲突。
5. 在具体项目启用 Superpowers 作为默认工作流，并让 `multi-agent-collaboration` 作为按需角色适配器可用；不要把它声明为默认入口。

## 当前状态与后续补充

### Codex Custom Agents

| Agent | 用途 |
| --- | --- |
| `product` | `superpowers:brainstorming` 按需创建的临时只读角色，解决没有唯一事实答案的产品决策。 |
| `designer` | `superpowers:brainstorming` 按需创建的临时只读角色，解决没有唯一事实答案的设计决策。 |
| `coder` | Superpowers 委派点为一个有界实施或调查任务创建的临时可写角色；Main 可以直接实现普通任务。 |
| `reviewer` | `superpowers:requesting-code-review`、SDD、明确审查要求或风险判断创建的临时独立只读角色。 |

### 角色 Skill 分配

精确 Skill 所有权由各 Agent TOML 维护；README 只保留职责摘要。`multi-agent-collaboration` 不再是完整工作流，只在 Superpowers 已决定委派后选择 Product、Designer、Coder 或 Reviewer。

| 角色 | 动态职责 |
| --- | --- |
| Main Agent | 通过 `superpowers:using-superpowers` 选择最小适用流程，默认内联工作并汇总最终交付。 |
| Product | 只解决会改变实现结果、且仓库事实没有唯一答案的产品决策。 |
| Designer | 只解决会改变实现结果、且设计事实没有唯一答案的 UI/交互/视觉决策。 |
| Coder | 在明确委派点执行一个有界实施或调查任务。 |
| Reviewer | 在需要独立判断时检查真实 diff、证据、回归风险和角色边界。 |

当前已具备：

- 一组客户端研发相关 skill。
- Stitch 与 UI 设计相关 skill。
- 多 Agent 协作 skill、角色方法 skill 和 Codex custom agents。
- Codex plugin marketplace，以及 `architecture-visualization`、`design-review` 两个已转换插件。
- 面向 Codex 和 Antigravity 的 skill 链接脚本。
- 全局安装脚本 `install-link-client-skills`。

当前暂未体现：

- `commands/` 下的命令模板。
- `rules/` 下的通用规则文件。

后续补齐这些目录后，应同步更新本文档，保持 README 与仓库实际内容一致。

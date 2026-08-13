# client-ai

`client-ai` 用于集中管理客户端研发场景下的 AI 辅助资产，当前沉淀为可复用的 `skills`、Codex custom agents 与 Codex plugins。这些资产面向 Android 客户端、OpenSpec 流程、Stitch/UI 设计、代码质量治理、多 Agent 协作、架构可视化、设计评审和文档反向梳理等工作流，便于在不同 AI 编码工具之间复用同一套规范。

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
    ├── harmonyos-dev/
    ├── harmonyos-review/
    ├── harmonyos-design/
    ├── review-harmonyos-design/
    ├── deveco-cli/
    ├── android_ui_verification/
    ├── android-reverse-engineering/
    ├── app-store-optimization/
    ├── code-rewrite-similarity/
    ├── coding-standards-by-wilder/
    ├── design-md/
    ├── openspec-apply-change/
    ├── openspec-archive-change/
    ├── openspec-explore/
    ├── openspec-propose/
    ├── page-route-book/
    ├── google-play-aso-stack/
    ├── project-release/
    ├── reverse-doc-skill/
    ├── solution-architecture-by-wilder/
    ├── skill-writer/
    ├── stitch-design-taste/
    ├── stitch-ui-design/
    ├── touch-release/
    └── ui-pixel-replication-by-wilder/
```

## 核心功能

### 1. Skill 资产集中管理

每个 skill 使用独立目录维护，核心入口为 `SKILL.md`。部分 skill 还带有辅助文件，例如：

- `agents/openai.yaml`：特定 Agent 的配置补充。
- `references/`：工具说明、提示词或流程参考。

### 2. 多工具链接脚本

`skills/link-client-skills` 是一个 Python 脚本，用于把本仓库中的 skill 和 Codex custom agents 以符号链接方式安装到目标项目的 AI 工具目录。

当前脚本支持的目标工具：

- `claude` → `.claude/skills`
- `codex` → `.codex/skills`
- `agent` → `.agent/skills`
- `codegenie` → `.codegenie/skills`
- `cursor` → `.cursor/skills`
- `lingma` → `.lingma/skills`
- `opencode` → `.opencode/skills`
- `trae` → `.trae/skills`

Codex custom agents 单独链接到：

- `.codex/agents`

安装为全局命令：

```bash
cd /Users/salton/codeGit/client-ai
./install-link-client-skills
```

脚本会执行等价于下面的安装流程：

```bash
mkdir -p ~/.local/bin
chmod +x /Users/salton/codeGit/client-ai/skills/link-client-skills
ln -sfn /Users/salton/codeGit/client-ai/skills/link-client-skills ~/.local/bin/link-client-skills
```

如果 `~/.local/bin` 不在 `PATH` 中，需要把下面内容加入 shell 配置：

```bash
export PATH="$HOME/.local/bin:$PATH"
```

常用命令：

```bash
# 在任意项目目录交互式选择目标工具和 skill
cd /path/to/project
link-client-skills

# 在 client-ai 仓库内直接调用脚本
python3 skills/link-client-skills

# 链接全部通用 Skill 到 Codex；未选择 CodeGenie 时自动排除 HarmonyOS Skill
link-client-skills --agents codex --skills all

# 链接全部通用 Skill 到 OpenCode
link-client-skills --agents opencode --skills all

# 将全部共享 Skill 链接到已确认的 HarmonyOS 项目，
# 同时显式安装四个 Codex custom agents
link-client-skills \
  --project-root /Users/salton/codeGit/optimizer_ohos \
  --agents codex,agent,codegenie \
  --skills all \
  --codex-agents all \
  --dry-run

# 链接多 Agent 协作能力；选中 multi-agent-collaboration 时会自动链接 Codex custom agents
link-client-skills --agents all \
  --skills multi-agent-collaboration,before-you-build,design-system-patterns,interaction-design,taste-quality-gate,error-handling-patterns

# 仅链接 Codex custom agents
link-client-skills --codex-agents all

# 只链接 skill，不自动链接 Codex custom agents
link-client-skills --agents all --skills multi-agent-collaboration --no-codex-agents

# 链接指定 skill 到多个工具
link-client-skills --agents codex,cursor --skills coding-standards-by-wilder,code-rewrite-similarity

# 重置已安装的 skill 软链接
link-client-skills --reset

# 查看将要执行的链接操作，不修改文件
link-client-skills --agents all --skills all --dry-run
```

OpenCode 只读取 `.opencode/skills`；CodeGenie 只读取 `.codegenie/skills`；Codex custom agent TOML 只安装到 `.codex/agents`。工具选择中的 `All` 和命令行 `--agents all` 默认包含 OpenCode，但不包含 CodeGenie。只有显式选择 `codegenie` 后，下一步才会显示 `harmonyos-dev`、`harmonyos-review`、`harmonyos-design`、`review-harmonyos-design` 和 `deveco-cli`；否则交互列表和 `--skills all` 都会自动排除这五项。

上面的三端安装命令显式包含 `codegenie`，只适用于 `optimizer_ohos` 等已确认的 HarmonyOS 项目。非 HarmonyOS 项目可以直接使用 `All`，无需手动避开鸿蒙 Skill。

脚本会在目标位置已存在普通文件、目录，或指向其他来源的符号链接时提示冲突路径。`--dry-run` 只报告冲突和计划操作，不询问也不写入；正式执行时用户取消则停止，确认后才覆盖目标。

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

五个 HarmonyOS Skill 位于共享仓库，但不是非 HarmonyOS 项目的默认安装或默认选择。只有目标工具包含 `codegenie` 时它们才进入 Skill 候选；未选择 CodeGenie 时，交互列表和 `--skills all` 会自动过滤它们。即使平台 Skill 已由旧版本脚本安装，Android、Flutter、iOS、Web 和服务端任务仍禁止调用。

固定版本、导入范围和完整性规则见 [HarmonyOS Skill 来源记录](docs/harmonyos-skills-provenance.md)，分发许可证见 [第三方通知](THIRD_PARTY_NOTICES.md)。项目专属的 `harmonyos-development` 和 `optimizer-parity` 不属于共享资产。

Android 设备和性能验证仍直接使用已存在的外部能力 `test-android-apps:android-emulator-qa` 与 `test-android-apps:android-performance`，两者归 Reviewer；不复制进本仓库，也不通过额外登记文件间接发现。

代码质量同样使用外部原生能力，不复制到 `skills/`：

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
| `agent-harness` | 为项目生成 `AGENTS.md` 入口和 `doc/` 协作文档体系。 |
| `multi-agent-collaboration` | Superpowers 决定委派后使用的轻量角色适配器，负责选择 Product、Designer、Coder 或 Reviewer 并传递有界上下文。 |
| `before-you-build` | 在新产品、MVP、Agent 工作流或重大功能开工前做产品风险预检。 |
| `page-route-book` | 扫描页面、生成页面路书，并维护页面中文定位注释。 |
| `reverse-doc-skill` | 从现有代码反向生成产品文档和技术文档。 |
| `skill-writer` | 创建、更新或排查 Agent Skill 的 `SKILL.md`、frontmatter 和目录结构。 |

`skill-writer` 来自 [PyTorch 上游 Skill](https://github.com/pytorch/pytorch/tree/main/.claude/skills/skill-writer)，按 BSD-3-Clause 许可保留原始 `SKILL.md`；本项目仅负责分发和角色路由。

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
| `code-rewrite-similarity` | 按功能重写项目并检查新旧代码相似度。 |

### 规划、架构与流程

| Skill | 用途 |
| --- | --- |
| `solution-architecture-by-wilder` | 设计或调整系统架构时，梳理职责、接口、数据流和权衡。 |
| `openspec-explore` | 进入 OpenSpec 探索模式，用于需求澄清、问题调查和方案讨论。 |
| `openspec-propose` | 创建 OpenSpec change，并生成 proposal、design、tasks 等提案文档。 |
| `openspec-apply-change` | 按 OpenSpec change 的任务清单实施变更。 |
| `openspec-archive-change` | 在变更完成后归档 OpenSpec change。 |

### UI、Stitch 与设计

| Skill | 用途 |
| --- | --- |
| `design-md` | 分析 Stitch 项目并生成语义化 `DESIGN.md`。 |
| `stitch-design-taste` | 为 Google Stitch 生成高质量视觉风格约束和设计系统提示。 |
| `stitch-ui-design` | 编写 Google Stitch UI/UX 设计提示词。 |
| `ui-pixel-replication-by-wilder` | 统一处理 Figma、截图、CSS 的 UI 像素级复刻和校验。 |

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
| `android_ui_verification` | legacy 兼容入口；默认优先由 Reviewer 使用外部 `test-android-apps:android-emulator-qa`，两者不同时加载。 |
| `android-reverse-engineering` | 对 APK、XAPK、JAR 或 AAR 做反编译、接口提取和调用链分析。 |
| `app-store-optimization` | App Store 和 Google Play 的 ASO 研究、优化与跟踪。 |
| `google-play-aso-stack` | Google Play 商店元数据、素材、实验、本地化和评价策略专项。 |
| `project-release` | 按项目事实编排版本检查、构建、发布和发布后验证。 |
| `touch-release` | 移动端发布流水线、Fastlane、签名、CI 和 beta 分发。 |

## 使用建议

1. 将本仓库作为中心仓库维护，通过 `install-link-client-skills` 安装全局命令。
2. 进入目标项目根目录后执行 `link-client-skills`，脚本会把当前工作目录作为目标项目目录。
3. 使用 `--dry-run` 预览链接结果，确认不会与已有 skill 冲突。
4. 将需要共享的 skill 链接到对应工具目录，例如 `.codex/skills`、`.cursor/skills`。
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
- OpenSpec 常用工作流 skill。
- 多 Agent 协作 skill、角色方法 skill 和 Codex custom agents。
- Codex plugin marketplace，以及 `architecture-visualization`、`design-review` 两个已转换插件。
- 面向多 AI 工具的 skill 链接脚本。
- 全局安装脚本 `install-link-client-skills`。

当前暂未体现：

- `commands/` 下的命令模板。
- `rules/` 下的通用规则文件。

后续补齐这些目录后，应同步更新本文档，保持 README 与仓库实际内容一致。

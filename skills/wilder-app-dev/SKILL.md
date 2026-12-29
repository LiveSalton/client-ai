---
name: wilder-app-dev
description: 用于新增或重做客户端功能、增加或调整交互动效、先出 Web 高保真交互稿并启动可访问的预览服务、按设计同步 Android/iOS/Flutter、移植 Flutter 液态玻璃胶囊/分段滑块/套餐流光与弹层（含 60/90/120 Hz 真机 FPS 验收），以及制作或更新应用商店图标、管理多端主题、组件、图标和设计变更验收。纯只读分析、无 UI 变化的缺陷修复或资源无损压缩不触发此流程。
metadata:
  version: "1.3.2"
---

# wilder-app-dev

**需求与范围 → Web 高保真稿 → 启动并验证 Web 预览服务 → 用户确认当前设计 → 各目标客户端实现 → 多端一致性与运行验收。**任何客户端不能抢在设计确认前开工；Android、iOS、Flutter之间没有强制实施顺序。

这是功能交付的约束层，不是第二套角色编排引擎。client-ai继续由Superpowers选择规划、执行、审查方式；默认当前agent内联推进，不因本Skill自动创建子agent。其他宿主沿用其现有编排方式。

## 商店图标任务

仅制作或更新商店图标时，目标按商店、应用条目和产品变体确定，按[商店图标制作](references/theme-and-icons.md#商店图标制作)完成预览、确认、导出与校验（图标视觉辨识度评分与单变量 TTR 实验设计可联动 `../app-icon-optimization/SKILL.md`）。在项目现有设计回执或资源清单记录证据。下文三端实施门禁适用于同时涉及客户端改动的部分。

## 先读事实

1. 读取命中的项目规范、当前需求/change、既有Web稿及客户端入口；有CodeGraph时先用它定位。保留脏工作区，不创建第二套需求台账。
2. 说明方案、具体改动和文件。复用原页面、导航、组件、状态源与资源，不另起孤立Demo代替系统集成。小改动保留其他布局和文案。
3. 建立目标矩阵：优先使用用户明确范围和项目权威规范。无已确认范围时，核实 Android 原生、iOS 原生、Flutter 三种交付端，缺工程或定义冲突时澄清交付范围。Flutter 在 Android/iOS 运行仍归 Flutter 行，其系统运行证据分别记录。排除端保留原因和范围依据。
4. 项目有OPSX/OpenSpec时沿用其artifact instructions；没有时在现有设计/任务目录放功能回执。不为本Skill改写AGENTS.md，不把另一项目的固定尺寸、签名、配色或Pro策略搬来。
5. 涉及新增/替换素材、清理或体积优化时，计量受影响资源及可再生产物；仅在任务涉及仓库体积时统计 Git 对象。普通功能调整不附带全仓扫描或清理。生成输出使用项目既有忽略目录；保留内容遵从用户位置约束，清理以引用、内容哈希和发布凭据为依据。

提炼既有项目经验时，先区分**当前要求、当前代码、已运行证据、历史/待办**。按明确的覆盖关系确认当前规则，不能仅凭文件日期或勾选任务认定已生效。代码与提案冲突时记录差异；未确认的产品选择不固化为通用默认值。只把可追溯的流程与边界写入 Skill，具体业务策略留在项目权威规格。

## Web 预览必须实际运行

每次制作或修改 Web 设计稿，必须按[预览服务交付](references/web-preview-delivery.md)启动或复用该项目的服务，确认最新页面与资源在浏览器正常加载，交付可直接点击的页面链接，并在用户看稿期间保持服务运行。仅生成 HTML、填写 URL 或给出启动命令均不算交付。用户已要求 Web 预览时，在其授权范围内直接完成本地服务启动；公网发布另按明确授权执行。无法启动时报告具体阻塞，不标记 G1 完成。

## 执行门禁

`<skill>`为本技能目录，`<receipt>`为功能回执；所有artifact路径相对`--root`，不是回执所在目录。

```bash
# 两份空模板，不生成业务代码、不覆盖已有文件。
python3 <skill>/scripts/feature_flow.py init --root <project> --manifest <receipt>
# 先启动并保持 Web 服务，验证用户可访问链接与浏览器效果，再检查记录。
python3 <skill>/scripts/feature_flow.py check --root <project> --manifest <receipt> --stage web
# 冻结本轮送审版本；清除旧批准。
python3 <skill>/scripts/feature_flow.py snapshot --root <project> --manifest <receipt>
# 用户确认后忠实记录批准来源、原话和digest；客户端开工前必须通过。
python3 <skill>/scripts/feature_flow.py check --root <project> --manifest <receipt> --stage design
# 三端源码/静态检查，不代表装机验收。
python3 <skill>/scripts/feature_flow.py check --root <project> --manifest <receipt> --stage implementation
# 所有目标运行及一致性证据完整后才能宣布验收。
python3 <skill>/scripts/feature_flow.py check --root <project> --manifest <receipt> --stage acceptance
```

| 节点 | 交付 | 缺失时 |
|---|---|---|
| G0范围 | 权威需求、验收ID、三端矩阵/排除依据 | 读取可得事实，仅询问影响实现的缺口 |
| G1 Web | 已运行的预览服务、可访问页面链接、实际浏览器检查、组件/主题/图标契约 | 服务未运行或页面不可访问即未交付，继续修复，不写客户端 |
| G2确认 | G1、内容快照、用户对该版本的明确批准 | 可整理方案/资源，不能写客户端功能代码 |
| G3源码 | 每目标实现文件、当前digest、静态检查与契约对应 | 报源码尚未完成 |
| G4运行 | 每目标运行证据、全部验收ID及一致性检查 | 报源码完成、待运行验收 |

失败只补缺口，不改状态绕过。会话中已有同版本批准可直接记录，不反复确认；从未批准就不能自行填写。需求、范围、Web、契约或图标发生变化须重新冻结/确认，旧客户端记录也须重查。

各概念只在其权威需求、契约或回执定义一次，其他位置引用。文案须简洁准确，合并含义重复或覆盖重叠的说明。迭代原地更新当前决定与状态，移除被替代的草稿、重复截图和过程记录；必要发布凭据与未解决问题证据按项目规则保留。

## 按需读取

- 启动服务、交付预览链接或修复无法访问：[预览服务交付](references/web-preview-delivery.md)。
- 制作/修改设计稿：[设计交付与交互一致性](references/design-delivery.md)。
- 涉及滚动/缩放、异步导航、原生资源或启动：[交互稳定性与业务闭环](references/interaction-and-lifecycle.md)。增加或调整动效时，从[交互动效](references/interaction-and-lifecycle.md#5-交互动效)进入设计、平台实现与验收。适用场景沿用原验收 ID。
- 涉及 iOS / iPad 真机安装、全量截屏视觉验收与大屏多端一致性排查：[iOS / iPad 真机交付与全量截屏视觉验收](references/ios-ipad-visual-acceptance.md)。
- 定义主题映射/导出资源：[主题与图标契约](references/theme-and-icons.md)。
- 在新项目接入、填写回执、恢复失败或交接：[门禁与集成](references/gates-and-integration.md)。
- **Flutter 液态玻璃组件移植与高刷真机验收**（USB Camera 同款 Apple 风格胶囊、分段滑动到位扫光、套餐 `borderBeam` 流光、浮动弹层 `showAppBottomSheetSurface`）：先检索工程现有 `LiquidGlassActionCapsule` / `LiquidGlassSelectionContainer`，首次接入按需取用随包无第三方依赖源码（[liquid_glass_selection_pill.dart](assets/flutter/liquid_glass_selection_pill.dart)、[app_bottom_sheet.dart](assets/flutter/app_bottom_sheet.dart)、[app_popup_size.dart](assets/flutter/app_popup_size.dart)、[app_pip_popup_observer.dart](assets/flutter/app_pip_popup_observer.dart)），排查提前闪光/双层白边/掉帧见 [Flutter 液态玻璃实现手册](references/flutter-liquid-glass-implementation.md)，60/90/120 Hz 呈现帧采样（`scripts/capture_present.py`、`scripts/frame_report.py`）见 [Flutter 液态玻璃性能验收](references/flutter-liquid-glass-performance.md)。
- 模板：[功能回执](assets/feature-flow.template.json)、[设计契约](assets/design-contract.template.json)。空模板不能通过门禁。

按需配合真实可用的 `design-system-patterns`、`impeccable`/`ui-ux-pro-max`、平台实现与设计 QA 技能，以及移动端专精技能（首日激活与系统权限时机 `../onboarding-optimization/SKILL.md`、内购闭环与付费墙转化 `../wilder-iap/SKILL.md` + `../paywall-optimization/SKILL.md`、iOS 免安装即时体验 `../app-clips/SKILL.md`、提审前合规扫描 `../app-store-compliance/SKILL.md`）；不强制安装依赖或复制原生插件。

## Agent职责与真实性

- Main管理同一回执与批准；已合法委派的Product核实范围，Designer在权限内评估设计，Coder核对G2后在所派目标内实施，Reviewer检查实际差异/证据。只读角色不写Web/回执，不代签批准，不自动获得权限。
- 委派携带精确回执/设计文件及同一digest，不转发全聊天或全仓。角色创建仍由现有编排决定。
- Skill不额外授权客户端构建、安装、测试变更、公网发布、发消息或Git提交；Web 预览服务按本次设计预览任务的授权执行，显式限制仍优先。未获运行授权时完成可做源码/静态工作，保留G4待验收。
- 检查器验证结构、文件和快照，不能认证用户原话、截图真实性或功能正确性，也不是宿主写入拦截hook。仅链接目录不能保证所有活动会话立刻执行；须重载，必要时显式调用`$wilder-app-dev`。
- 用户明确改变标准流程时记录偏离及原话，不谎报标准门禁PASS；不能把“赶时间”推断为跳过设计的授权。

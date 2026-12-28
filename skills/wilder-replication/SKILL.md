---
name: wilder-replication
description: 证据闭环复刻总入口，合并视觉像素级复刻（Figma / 截图 / CSS -> opsx 提案、ASCII 1:1 线稿、UI Blueprint、置信度门禁）与参考工程全链路复刻（参照项目 / 参照 Flutter / 按旧版实现 -> Reference Packet v3、交互图谱、双校验脚本与截图差异比对）。当用户要求像素级复刻、还原设计稿、参照既有项目/Flutter/旧版实现或跨平台视觉与行为对齐时使用。
---

# Wilder Replication（视觉像素复刻 + 参考工程全链路复刻）

本技能统一承载所有**「有明确参考物做 1:1 还原」**的任务（无需先另造一套独立 Web 原型服务），按输入源自动分流，严守提案确认与证据完整性门禁，不维护仓库外第二套进度台账。

## 入口分流

| 输入与目标 | 启用分支 | 权威证据产物与门禁 |
| --- | --- | --- |
| **Figma / 截图 / CSS 纯视觉或单页 UI 像素还原**（含 Flutter → Android Kotlin/XML 视觉迁移） | **分支 A：视觉像素级复刻**（`references/pixel/`） | 当前 `opsx`/OpenSpec change + `ASCII 1:1 复刻稿` + `ASCII 层级线稿` + 统一 UI Blueprint + 置信度门禁（整体 `>= 0.85`、关键区 `>= 0.90`） |
| **既有项目 / Flutter 实现 / 旧版仓库的跨端视觉 + 行为 + 状态 + 网络 + 生命周期对齐** | **分支 B：参考工程全链路复刻**（`references/project/`） | Reference Contract + Schema-v3 Reference Packet（`verified/unknown/conflict/not_applicable` 闭合，双校验脚本通过）+ 场景与偏差台账；若同时要求视觉像素对齐，在 Reference Packet 内嵌套分支 A 的 UI Blueprint |

---

## 分支 A：视觉像素级复刻（Figma / 截图 / CSS）

### 硬门禁
1. 必须先绑定当前 `opsx` / OpenSpec change（唯一状态源），先输出提案并**等用户确认后**才允许进入编码。
2. 提案必须包含 `ASCII 1:1 复刻稿`、`ASCII 层级线稿`、统一 UI Blueprint 和置信度表；整体置信度 `< 0.85`、关键区域 `< 0.90` 或存在未解释的低置信度项时，禁止编码。
3. 默认由 Main 独立完成分析、最小实现和审查；任何新发现、冲突、资源决策须回写当前 change。
4. 存在项目 Figma MCP 时，设计稿数据必须通过既有 Figma MCP 获取与解析，不跑无关官方节点拉取流。

### 按需读取（`references/pixel/`）
- 每次必读：[00-opsx-governance.md](references/pixel/00-opsx-governance.md)
- Figma / 截图 / CSS 输入缓存与视觉拆解：[10-input-cache.md](references/pixel/10-input-cache.md)、[20-visual-analysis.md](references/pixel/20-visual-analysis.md)
- Flutter → Android Kotlin/XML 映射：[22-flutter-to-android-mapping.md](references/pixel/22-flutter-to-android-mapping.md)
- ASCII 证据与置信度门禁 / 低阶模型补证循环：[25-ascii-confidence.md](references/pixel/25-ascii-confidence.md)、[35-low-tier-loop.md](references/pixel/35-low-tier-loop.md)
- OpenSpec 规格模板、资源图标与实现审查：[30-spec-template.md](references/pixel/30-spec-template.md)、[50-assets-icons.md](references/pixel/50-assets-icons.md)、[60-implementation-review.md](references/pixel/60-implementation-review.md)
- Figma MCP 增强：[70-figma-mcp-enhancement.md](references/pixel/70-figma-mcp-enhancement.md)

---

## 分支 B：参考工程全链路复刻（参照项目 / 参照 Flutter / 旧版对齐）

以源码、布局、资源、配置与静态资产为默认权威；**除非用户明确授权 `runtime_opt_in`，否则绝不自行启动模拟器、构建安装或触碰设备**（源码无法决断视觉细节时向用户索取截图）。

### 硬门禁与 R0–R8 流程
1. **R0–R1 契约与冻结**：先明确复刻维度（视觉/行为/状态/数据/路由/生命周期/配置/资源/文案/无障碍/平台差异），冻结参考仓库路径、版本、入口、平台、语言主题假设与检查时间；有歧义先停下确认。
2. **R2 盘点与交互图谱**：追踪从入口到渲染、动作、状态持有者、网络完整 Host/BaseURL/签名客户端、动效完整时间轴/缓动/启停生命周期及清理路径；闭合每个可交互元素的子弹窗/跳页/系统选择器/返回清理图谱。
3. **R3 Schema-v3 完整性校验（未通过禁止写代码）**：
   ```bash
   python3 <this-skill>/scripts/validate_reference_packet.py <reference-packet.json>
   python3 <this-skill>/scripts/validate_traceability.py <reference-packet.json>
   ```
   所有必填项只能标 `verified`、`unknown`、`conflict` 或 `not_applicable`；任何关键项为 `unknown` 或 `conflict`（含用户提供的运行日志/视频与静态推断冲突）立即阻断实现。
4. **R4–R6 双向映射、确认与分片实现**：执行 Reference → Target 与 Target → Reference 双向核查，任何无参考依据的新增必须登记为已批准偏差（回写活跃 OpenSpec change），再按区域/场景小步实现。
5. **R7–R8 分层比对与修复验收**：`source_only` 核源码链路；`source_plus_user_visual` 对用户提供截图运行像素比对；`runtime_opt_in` 按授权采集对照。源码、用户截图、构建、运行与用户验收五层状态必须分开汇报，严禁越级冒充：
   ```bash
   python3 <this-skill>/scripts/compare_screenshots.py reference.png target.png --output-dir <dir>
   ```

### 按需读取（`references/project/`）
- 治理与契约（必读）：[00-governance.md](references/project/00-governance.md)、[10-reference-contract.md](references/project/10-reference-contract.md)
- 代码行为追踪与视觉/运行采集：[20-code-behavior-tracing.md](references/project/20-code-behavior-tracing.md)、[30-runtime-visual-capture.md](references/project/30-runtime-visual-capture.md)
- 完整性门禁、目标映射与差异验收：[40-completeness-gate.md](references/project/40-completeness-gate.md)、[50-target-mapping.md](references/project/50-target-mapping.md)、[60-diff-acceptance.md](references/project/60-diff-acceptance.md)
- Schema 样例：[reference-packet.example.json](references/project/reference-packet.example.json)

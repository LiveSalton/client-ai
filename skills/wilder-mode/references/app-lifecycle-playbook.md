# App 研发与营收全生命周期闭环手册（L0 → L1 主干 → L2 移动专精）

`client-ai` 以**移动 App 研发交付与全球化商业营收**为核心，采用三级技能协同架构，避免通用 Web/SaaS 噪声与第三方付费 MCP 锁定：

1. **L0 根路由与进化总控（`wilder-mode`）**：识别当前阶段、技术栈（Android / iOS / Flutter）与交付门禁，按最小集合调度 L1 主干与 L2 战术卡，并在阶段结束执行 Phase-Boundary Reflex。
2. **L1 实证主干引擎（`wilder-*` + `app-store-compliance` + `project-release`）**：持有本地只读探测/分析脚本、状态机回执、生产价格零硬编码门禁与发布前后独立回读校验。**凡涉及实测数据采集、多端功能改动、内购账单/调价、商店写入或真机性能/泄漏诊断，必须以 L1 主干为入口。**
3. **L2 移动专精战术卡**：聚焦单一战术切面（关键词/元数据、图标/截图/视频/PPO/CPP、ASA/UAC/达人/MMP 归因、付费墙/订阅生命周期/Web-to-App、拒审申诉/差评模板/好评时机），由 L1 主干按需引用，或在纯局部咨询任务中单独调用。

---

## 一、6 阶段研发—营收闭环矩阵

| 阶段 | 核心目标与交付门禁 | L1 主干引擎（必选底座） | L2 移动专精战术卡（按需挂载） |
|---|---|---|---|
| **1. 立项调研与赛道定位**<br>*(Discover & Position)* | 双端（GP + iOS）公开实测、新包日均增速、SAM/SOM 三角测算、Go/Fix/Kill 判型与定位建档 | `wilder-market-research` | `before-you-build`、`app-marketing-context`、`category-positioning`、`competitor-analysis`、`competitor-tracking`、`market-movers`、`market-pulse` |
| **2. 设计先行与多端研发**<br>*(Design & Build)* | G0–G4：Web 高保真可访问预览确认 → 视觉质量门禁 → Android / iOS / Flutter 实现、架构评审、TDD 与代码质量 | `wilder-app-dev`、`wilder-replication` | **设计**：`design-system-patterns`、`design-md`、`frontend-design`、`taste-quality-gate`、`ui-ux-pro-max`、`impeccable`、`apple-design`、`onboarding-optimization`、`app-icon-optimization`、`app-clips`<br>**研发子树**：`design/systems-tokens`、`engineering/architecture-design`、`engineering/code-quality-review`、`engineering/android`、`engineering/ios`、`engineering/flutter-dart` |
| **3. 内购定价与订阅漏斗**<br>*(Monetize & Convert)* | 五大原型定价、192 区官方转换审查表、生产价格零硬编码、幂等交易/恢复、Apple 订单/退单核查 | `wilder-iap` | `monetization-strategy`、`paywall-optimization`、`subscription-lifecycle`、`web-to-app-funnel`、`asc-metrics` |
| **4. 合规提审与新包首发**<br>*(Comply & Launch)* | 双端隐私/政策/代码合规扫描、Fastlane 签名与轨道分发、首发节奏与拒审快速恢复 | `app-store-compliance`、`project-release` | `app-store-review-compliance`、`touch-release`、`app-launch`、`app-rejection-recovery`、`funup-work-flow` |
| **5. 商店增长、买量与出海**<br>*(Acquire & Scale)* | 日常四源静默查数、多应用诊断复盘、四技能文案门禁、CSL/PPO 实验、MMP 归因与多渠道买量 | `wilder-store-aso` | **ASO/多语言**：`aso`、`aso-audit`、`app-store-optimization`、`keyword-research`、`metadata-optimization`、`android-aso`、`localization`、`seasonal-aso`<br>**视觉/商店面**：`screenshot-optimization`、`app-preview-video`、`ab-test-store-listing`、`custom-product-pages`、`in-app-events`、`app-store-featured`、`image`<br>**买量/埋点/裂变**：`apple-search-ads`、`ua-campaign`、`creator-ugc-marketing`、`attribution-setup`、`app-analytics`、`referral-program`、`press-and-pr` |
| **6. 稳定性×评分联动与留存**<br>*(Stabilize, Retain & Evolve)* | Play Vitals / ASC 崩溃率 × 版本 1★ 差评交叉归因、灰度熔断、真机帧率/HPROF/Flutter 掉帧断链、差评回复与评分回血 | `wilder-android-perf`、`wilder-store-aso` | `crash-analytics`、`review-management`、`rating-prompt-strategy`、`retention-optimization`；平台性能子树 `engineering/android`、`engineering/ios`、`engineering/flutter-dart` → 阶段复盘回流 `wilder-mode` / `reflect` |

---

## 二、高频跨阶段复合任务编排链（最多同时加载 3 个核心技能，按序递进）

| 用户复合诉求 | 标准递进编排链 |
|---|---|
| **“想做一个新赛道 App / 评估某竞品能不能切”** | `wilder-market-research`（双端实测 + SAM/SOM）→ `before-you-build`（高风险假设止损线）→ `app-marketing-context` + `category-positioning`（锁定类目与种子词）→ 进入 `wilder-app-dev` |
| **“给 App 加内购 / 重新设计订阅页与全球价格”** | `wilder-iap`（原型诊断 + 官方地区价契约 + 幂等支付）→ `wilder-app-dev`（Web 预览确认后落多端）→ `paywall-optimization` + `subscription-lifecycle`（转化钩子与续费挽留） |
| **“下载涨了但收入不涨 / 转化漏斗掉点”** | `wilder-store-aso` / `asc-metrics`（定位曝光→安装→首开→试用→付费→退单断层）→ 首日流失走 `onboarding-optimization`；付费墙转化走 `wilder-iap` + `paywall-optimization`；试用退订走 `subscription-lifecycle` |
| **“新包首次提审上线 + 冷启动推广”** | `app-store-compliance`（提审前红线扫描）→ `project-release`（签名与轨道发布）→ `app-launch` + `attribution-setup`（首发清单与 MMP/SKAN 归因）→ `aso-audit` + `apple-search-ads` / `ua-campaign` |
| **“App 提审被拒（如 4.3 / 5.1.1 / Play 政策）”** | `app-rejection-recovery`（拆解拒审条款与申诉/整改分支）+ `app-store-compliance`（全量排雷防二次被拒）→ 客户端改动走 `wilder-app-dev` / `project-release` |
| **“发版后评分突然下跌 / 1 星闪退卡死差评变多”** | `wilder-store-aso`（拉取分版本原始差评）+ `crash-analytics` + `wilder-android-perf`（导出 Vitals 堆栈、核对 `>0.2%` 灰度熔断、真机 HPROF/帧率根因修复）→ 热修发版后用 `wilder-store-aso` + `review-management` 定点回复 `"已在 vX.Y 修复"` → 稳定 48–72h（`>=99.5%` 无崩溃）后用 `rating-prompt-strategy` 回血评分 |
| **“把现有 App 推向多国海外市场”** | `wilder-store-aso` / `asc-metrics`（筛高 ARPD 或高下载低变现国家）→ `localization` + `keyword-research` + `metadata-optimization`（本土词重构而非机翻）→ `wilder-store-aso`（四技能门禁 + 快照回读）+ `wilder-iap`（重点新兴市场税后净收入核对） |
| **“做付费买量 + 定制落地页 / Web-to-App 漏斗”** | `attribution-setup`（SKAN/AdAttributionKit + MMP 深链）→ 商店内闭环走 `custom-product-pages` + `apple-search-ads` / `ua-campaign` / `creator-ugc-marketing`；网页问卷先付走 `web-to-app-funnel` + `wilder-iap` |

---

## 三、闭环执行铁律

1. **实测脚本优先于空泛建议**：有本地脚本可拉取真实商店/GA4/Vitals/订单数据时，先跑只读实测再套用 L2 战术框架；禁止引用任何第三方私有付费 MCP。
2. **静默落盘、禁止擅自弹窗**：查数与报表脚本默认静默写入文件并在对话内给出人话结论，未经用户明确要求不启动本地网页或自动打开浏览器。
3. **写线上必经快照与独立回读**：任何商店元数据、评论回复、内购价格写入或发版提审，必须先获用户明确确认，并保留发布前快照与提交后只读回读证据。

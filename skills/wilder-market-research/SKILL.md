---
name: wilder-market-research
description: Dual-store (Google Play + App Store) mobile app market intelligence, category demand & newcomer velocity sizing, competitor & monetization teardowns, multi-method SAM/SOM triangulation, and Go/Fix/Kill validation plans. Use whenever the user asks for market research ("市场调研", "市场情报调研", "赛道调研", "行业调研", "立项调研", "行业规模", "行业变化", "海外市场调研", "双端竞品调研", "分析某个赛道/App能不能做") or drops an App Store / Google Play URL to evaluate a niche before building or pivoting.
---

# wilder-market-research

双端（**Google Play + App Store**）移动应用市场情报与立项调研标准工作流。融合实时商店公开实测、关键词热度、宏观/订阅变现基准、多方法三角测算（SAM/SOM）与 Go / Fix / Kill 决策门禁，防止单端偏见或拍脑袋估算导致立项误判。

## 核心硬门禁

1. **默认双端并行（严禁单端下结论）**：除非用户明确限定单端（如“只看 iOS”或“只看 Google Play”），每次调研**必须同时实测 Google Play 与 App Store**。两端的供给格局、新包增速、审核尺度与付费能力经常完全相反；出现分歧时必须单独标出并解释。
2. **禁止粗分类与单点词误判**：严禁用商店原生大类（如 `Utilities`、`Entertainment`）当作行业边界；每次调研必须配齐「头部泛词 + 细分长尾词 + 至少 1 个非英语大区词」查询矩阵。
3. **脚本实测优先 + 原始快照落盘**：商店公开数据必须通过只读探测脚本实测获取，禁止凭印象编造下载量、评分数或上线日期；原始 JSON 落盘到 `<project>/temp/market-research/<slug>/<YYYY-MM-DD>/`（不污染业务代码目录）。
4. **三层证据严格隔离**：报告中必须将 **公开实测（Observed）**、**第三方估算（Estimated）**、**推断与盲区（Inferred / Web-to-App / Category Arbitrage）** 分开列示，禁止把未核实或估算数值写成既定事实。
5. **多方法三角校验（禁止单一拍脑袋数字）**：估算市场规模必须至少运行 **2 种方法**（Bottom-Up 与 Competitor-led / Search-led 交叉核对），只给区间与置信度（`High / Medium / Low / Unknown`）；若两种方法偏差 `> 3×`，必须先排查假设冲突再输出。
6. **只读安全边界**：本技能全程只读，绝不改动商店后台、不提交代码、不发起付费投放。

## 标准 6 步执行流程

完整执行细节与判型标准见 [references/research-sop.md](references/research-sop.md)，最终交付严格按 [references/report-template.md](references/report-template.md) 输出。

### Step 1: 锁定市场定义与调研范围
- 一句话写清：目标子赛道（Sub-genre）、平台（默认 `Google Play + App Store`）、区域矩阵（默认 `US` + 至少 1 个 Tier-1 或新兴大区如 `GB/DE/JP/BR/MX/IN`）、目标人群、变现模式，以及 **Out of Scope**。
- 若用户丢了一个具体 App 链接（单品切入），先拉取该单品元数据并反推其真实子赛道与主意图词，再展开竞品矩阵。

### Step 2: 构造多区查询矩阵
至少准备 3 类词（每类 2–3 个，去除无关品噪声词）：
1. **头部泛词（US）**：测赛道总盘子上限、头部评分防线与变现天花板。
2. **细分长尾词（US）**：验“低竞争”究竟是真缺口还是无需求的假蓝海。
3. **非英语大区本土词（BR / MX / IN / DE / JP 等）**：验跨区空档与本地化门槛。

### Step 3: 双端自动化实测采集（并行执行）
从技能真实目录定位脚本（复用同级 `wilder-store-aso` 的 Google Play 与 ASO World 脚本，配合本技能的 iOS 脚本）：

```bash
# 1) Google Play 双区/多区精确安装量、折合日均下载、重上架过滤与近24月新包增速
python3 ~/.agents/skills/wilder-store-aso/scripts/category_demand_probe.py \
  --queries "head kw:US:en_US,niche kw:US:en_US,local kw:BR:pt_BR" \
  --top 8 --json --out temp/market-research/<slug>/<YYYY-MM-DD>/gp_probe.json

# 2) App Store (iOS) 多区搜索、Apple RSS 榜单快照、评分增速与活跃/僵尸分层
python3 ~/.agents/skills/wilder-market-research/scripts/ios_market_probe.py \
  --queries "head kw:US,niche kw:US,local kw:BR" \
  --rss "US:top-free:25,US:top-paid:25" \
  --must-match "core_token_1,core_token_2" \
  --top 10 --json --out temp/market-research/<slug>/<YYYY-MM-DD>/ios_probe.json

# 3) （可选）若已配置 ASOWORLD_TOKEN，补充关键词热度 hot 与 Top 竞品词缺口
python3 ~/.agents/skills/wilder-store-aso/scripts/asoworld_keyword_intel.py rank \
  --app-id <top_gp_pkg> --region US --words "head kw,niche kw" \
  --output temp/market-research/<slug>/<YYYY-MM-DD>/asoworld_rank.json
```

### Step 4: 双端格局、增长驱动与产品/变现拆解
- 对比 **Google Play vs. App Store** 的核心差异：头部体量、新包存活率（近 24 个月新包折合日均 vs. iOS 评分增速）、僵尸老品占比（`> 365` 天未更新）、评分短板（`< 4.2★` 漏洞）。
- 归因头部产品增长驱动：**Organic / 裂变**（邀请制、长尾搜索）vs. **Paid UA**（高频发版 + Meta/TikTok 买量）vs. **季节性 / 硬件配套**（节日脉冲、实体商品附带 App），并标记 **Category Arbitrage（分类错配）**。
- 拆解主流变现模式（免费+广告 / 一次性解锁 / 周月年订阅 / Hybrid 混合）及公开广告库/评论区高频痛点。

### Step 5: 宏观行业变化、变现基准与三角规模测算
- 实时网页检索最新年份报告（**不硬编码旧年数据**）：
  - **Sensor Tower *State of Mobile***：大盘与非游戏/对应品类 Consumer Spend (IAP) 及下载同比变化。
  - **RevenueCat *State of Subscription Apps***：对应品类的试用转付费率、留存、Hybrid 占比及 Median / P90 **RPI**（Revenue per Install）参考锚点。
  - 若涉及中国大陆市场，补充检索 **QuestMobile / 艾瑞 / 月狐** 最新公开赛道报告。
- 按 [references/research-sop.md](references/research-sop.md) 做**至少 2 种方法三角校验**（Bottom-Up 代理下载 × RPI 对照 Competitor-led 可见竞品营收汇总），标注置信度、最大敏感假设及 **Web-to-App / 广告变现漏算风险**。

### Step 6: 市场吸引力评分、Go / Fix / Kill 判型与最小验证计划
- 结合 Google Play 新包日均阈值（`< 1–5/天` 假蓝海、`10–25/天` 浅天花板、`30–500+/天` 高天花板可切入）与 iOS 商业化/留存信号，给出双端分平台判型。
- 输出 **核心风险假设**、**先切哪一端（Android 优先 / iOS 优先 / 双端 / 放弃）**、**2–4 周最小 MVP 验证动作与止损标准**。

## 跨技能协作路由（L1 主干 → L2 专精战术卡）

- **Google Play 实测脚本与异常过滤规则**：复用 `../wilder-store-aso/scripts/category_demand_probe.py` 与 `../wilder-store-aso/reference/category-demand-sizing.md`。
- **App 定位与基础上下文建档（`app-marketing-context.md`）**：联动 `../app-marketing-context/SKILL.md`。
- **商店主/副类目选择与冲榜日均门槛**：联动 `../category-positioning/SKILL.md`。
- **竞品元数据/关键词缺口深拆与周度异动监控**：单次深拆走 `../competitor-analysis/SKILL.md`，周期追踪走 `../competitor-tracking/SKILL.md`。
- **榜单升降异动与日常市场脉搏简报**：联动 `../market-movers/SKILL.md` 与 `../market-pulse/SKILL.md`。
- **立项前风险预演（Pre-mortem）**：联动 `../before-you-build/SKILL.md`。
- **上线后日常查数与 ASO 执行**：转交 `../wilder-store-aso/SKILL.md`。

## 渐进式参考文档

- 完整 6 阶段调研方法论、双端判型阈值、三角测算公式与防踩坑清单：[references/research-sop.md](references/research-sop.md)
- 标准化调研交付报告模板：[references/report-template.md](references/report-template.md)

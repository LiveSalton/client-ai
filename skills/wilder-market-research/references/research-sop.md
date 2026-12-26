# 双端 App 市场情报调研规范（SOP）

本规范定义「立项前 / 转型前 / 竞品拆解」的 6 阶段标准化操作细则，覆盖 **Google Play + App Store 双端实测**、**宏观与变现基准**、**多方法三角测算**与**决策门禁**。

---

## 1. 市场边界定义规范（禁止泛化）

开跑脚本前，必须先写清以下 6 要素：
- **子赛道（Sub-genre）**：用真实场景/玩法词（如 `couples intimacy games`、`portable printer companion`、`offline PDF scanner`），**不得**使用 `Utilities`、`Lifestyle` 等商店粗分类。
- **目标平台**：默认 `Google Play + App Store` 双端；若用户明确单端，在报告首行显式标注「单端范围，另一端未验证」。
- **区域矩阵**：默认 `US`（核心高 ARPU 锚点）+ 至少 1 个 Tier-1 英语/欧日市场（`GB`/`DE`/`JP`）或高增量新兴大区（`BR`/`MX`/`IN`）。
- **变现模型**：区分 `IAP 订阅`、`一次性内购包`、`广告变现（IAA）`、`Hybrid 混合`、`Web-to-App 网页付费`、`硬件+耗材配套`。
- **Out of Scope**：明确排除哪些相邻大盘（例如测“轻量情侣小游戏”时排除严肃婚姻咨询大盘）。

---

## 2. 双端实测脚本与指标口径

### 2.1 Google Play 侧（复用 `wilder-store-aso-work-flow/scripts/category_demand_probe.py`）
- **核心指标**：`exact_installs`（详情页内嵌下载计数）、`released_on`、`updated_on`、`rating`、`reviews_label`、`daily_avg = exact_installs / max(1, age_days)`、`newcomers`（近 24 个月上线新包）。
- **必须保留的两条异常过滤规则**：
  1. `relist_or_date_reset`：`released_on == updated_on` 且 `age_days <= 180` 且 `exact_installs >= 100,000` → 视为老包重上架/日期重置，剔除出新包增速榜。
  2. `high_installs_short_age_verify_relist_or_ua`：`age_days <= 540` 且 `exact_installs >= 1,000,000` → 保留展示并标 `⚠️`，必须人工复核是否属品牌溢出或重度买量。

### 2.2 App Store (iOS) 侧（使用本技能 `scripts/ios_market_probe.py`）
- **为什么需要独立口径**：App Store 公开页面与 iTunes API **不提供**内嵌总安装量，因此必须用代理指标组合交叉判断：
  - `rating_count`（累计评分数）与 `rating_per_day = rating_count / max(1, age_days)`（评分增速代理，**严禁直接等同于日下载量**）。
  - `activity_status`：
    - `active`：`days_since_update <= 90`（仍在积极迭代/投放）
    - `slow`：`91 <= days_since_update <= 365`（低频维护）
    - `zombie`：`days_since_update > 365`（僵尸老品，通常仅靠历史权重吃自然长尾）
  - `is_newcomer`：`age_days <= newcomer_months * 30`（默认 24 个月）。
  - `rss_charts`：若命中 Apple RSS `top-free` / `top-paid` 榜单，记录当前榜位与抓取时间。
  - `primary_genre` & `age_rating`：识别 **Category Arbitrage（分类错配）**（如社交或硬件 App 挂在 `Utilities`）及 `17+` 审核/投放限制。
- **噪声过滤门禁**：搜索结果中常混入字面重合但意图无关的 App（如查 `sex dice` 混入普通桌游 `Farkle Dice`），必须用 `--must-match` 过滤并如实报告 `total_fetched / kept / filtered_out` 数量。
- **抓取稳定性**：优先用 `curl -sL --max-time 12` 拉取 `itunes.apple.com` 与 `rss.marketingtools.apple.com`，避免 Python `urllib` 遇到 Apple chunked 响应报 `IncompleteRead`。

### 2.3 关键词热度补充（可选）
- 若环境或项目已配置 `ASOWORLD_TOKEN`，调用 `wilder-store-aso-work-flow/scripts/asoworld_keyword_intel.py rank` 补查核心词 `hot` 热度；未配置时在报告中标为「未配置（跳过）」，不填零。

### 2.4 原始快照落盘
- 每次正式调研将脚本 JSON 原始输出落盘至：
  `temp/market-research/<slug>/<YYYY-MM-DD>/{gp_probe.json,ios_probe.json,asoworld_rank.json}`
- 禁止覆盖历史日期目录，方便后续对比排名与增速变化。

---

## 3. 增长驱动与双端生态差异拆解

逐一给头部竞品打驱动标签（可多选，但须注明证据）：
1. **Organic / 病毒裂变**：邀请制、通讯录匹配、社交分享打卡，或老牌高权重词自然搜索。
2. **Paid UA（买量驱动）**：近 90 天高频发版 + 订阅/合集包装 + Meta Ad Library / TikTok Creative Center 存在持续投放素材。
3. **季节性 / 硬件配套**：实体商品/礼盒附带 App（如圣诞玩具拆箱冲榜）或强节日脉冲（情人节、黑五、开学季、跨年）。

**双端生态差异必查项**：
- Google Play 往往下载基数大、新兴市场占比高、新包买量/自然起量快，但平均 RPI 偏低、广告变现（IAA）占比高；
- App Store (iOS) 往往总下载偏小、高龄/17+ 审核与隐私合规更严，但美区订阅 RPI 与客单价显著更高。
- 若**一端活跃高增长、另一端老化停更**，必须显式写出结构原因与「先切哪一端」建议，严禁混为一谈。

---

## 4. 宏观趋势与变现基准（实时检索，不硬编码旧数据）

每次调研用网页搜索拉取最新公开版本，并记录来源年份与口径：
1. **Sensor Tower *State of Mobile***：查看全球及对应大类的 Consumer Spend (IAP) 与 Downloads 同比变化、非游戏 vs 游戏占比变化。
2. **RevenueCat *State of Subscription Apps***：查看对应品类的：
   - 试用转付费率中位数（Trial-to-Paid Conversion）
   - 短期订阅（周/月）留存衰减特征
   - Hybrid 混合变现（订阅 + 一次性内购）占比与 No-Trial 占比
   - **Median / P90 RPI（Revenue per Install）** 参考锚点（严禁拿平均值代替中位数）
3. **中国大陆市场（仅在用户需求包含国内时）**：补充 QuestMobile、艾瑞咨询、月狐数据最新公开报告。
4. **Google Trends**：必要时核查核心品类词 1–5 年搜索热度曲线（看结构增长、周期脉冲还是长期下滑）。

---

## 5. 多方法三角测算（SAM / SOM）与三层证据边界

### 5.1 三层证据隔离（强制）
| 层级 | 定义 | 示例 |
| :--- | :--- | :--- |
| **公开实测（Observed）** | 脚本直接从商店 API/页面抓取的客观字段，附抓取日期 | GP 内嵌安装数、上线/更新日、iOS 评分数、定价、RSS 实时榜位 |
| **第三方估算（Estimated）** | 外部报告或模型估算，非商店官方财务账本 | Sensor Tower 大盘流水、RevenueCat 品类 RPI、媒体披露的竞品月流水 |
| **推断与漏算盲区（Inferred & Blind Spots）** | 基于实测与基准的推演，以及商店口径覆盖不到的收入 | **Web-to-App 网页端订阅**（绕开 30% 抽成和审核）、**IAA 广告变现收入**、**硬件/线下变现**、非付费墙归因推测 |

### 5.2 至少 2 种方法三角校验（遵循 `marketing-plan/references/market-sizing.md`）
对同一层级（通常是目标区域的年度 **SAM** 或 **Year-1 SOM**），至少并列运行 2 种方法：
1. **Bottom-Up（自下而上）**：`（GP 实测年新增下载区间 + iOS 代理折算年新增下载区间） × 分端保守 RPI 区间（Consumer Spend 口径，抽成前）`。
   - 注：估算开发商实得（Proceeds）时需明确扣除 15%–30% 商店佣金与税费。
2. **Competitor-led（竞品倒推）**：汇总赛道可见 Top 竞品的公开/第三方估算年营收，除以头部集中度（如 Top 10 占 60%–80%）反推赛道天花板。
3. **Search-led / Channel-led（有词热度或预算时补充）**：结合 ASO World `hot` 或搜索量 × 点击份额 × 转化率 × ARPU，校验渠道可达上限。

**交叉校验规则**：
- 两种方法区间重叠 → 取重叠区间作为工作区间。
- 两种方法偏差 **`> 3×`** → 禁止强行折中，必须指出哪条假设冲突（例如存在大量 Web-to-App 收入或跨品类重叠）。
- 每条规模结论必须附：**置信度标签**（`High` / `Medium` / `Low` / `Unknown`）+ **最影响结果的 1 个核心敏感假设**及验证方法。

---

## 6. 决策判型（Go / Fix / Kill）与吸引力评分

### 6.1 分端判型标准
| 判型 | Google Play 实测特征 | App Store (iOS) 实测特征 | 正确动作 |
| :--- | :--- | :--- | :--- |
| **假蓝海（Kill / 勿作主词）** | Top 5 竞争弱，但上线数月到数年日均 **`< 1–5/天`** | 搜索头部评论仅几十且长期无新包起量 | **不立项**；仅可作大产品的子场景/副词 |
| **浅天花板（Fix / 轻投入保活）** | #1 老牌 `≥ 4.6★` 垄断，新包排到前 3 日均也仅 **`10–25/天`** | 头部被老牌垄断且更新慢，但纯单品 RPI 低 | **不重投入**；需升级为合集/订阅或仅低成本保活 |
| **高天花板 + 可切入（Go / MVP 验证）** | 头部有明显评分/体验短板，或近 24 月多个新包跑出 **`30–500+/天`** | 活跃迭代头部存在清晰变现路径（订阅/Hybrid）且评论痛点集中 | **立项最小 MVP**：明确先切哪一端，2–4 周上线看 30 天自然流 + 小预算测 LTV/RPI |

### 6.2 简版市场吸引力评分（10 项 × 5 分 = 50 分，源自 `market-sizing.md`）
按需评估：需求清晰度、付费意愿、竞品弱点、用户可达性、渠道可行性、使用紧迫度、价值可证性、合规/审核风险、拿到信号的速度、团队契合度。
- `40–50`：立即切入；`30–39`：收窄切口（选单一平台或细分人群）；`20–29`：先做最小验证实验（设止损线）；`< 20`：暂缓放弃。

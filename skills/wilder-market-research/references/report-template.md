# 双端市场情报调研报告模板

输出报告时严格遵循以下 6 个章节，不省略「证据边界」与「双端差异」。

```markdown
# <子赛道名称> 双端市场情报调研报告（YYYY-MM-DD）

## 一、调研范围与一句话结论
- **市场定义**：<子赛道> | <目标平台：Google Play + App Store> | <区域矩阵> | <主要变现形态>
- **排除范围（Out of Scope）**：<明确不计入的相邻大盘>
- **一句话结论**：<直接给出 Go / Fix / Kill 判型、先切 Android 还是 iOS、以及最核心依据>

---

## 二、双端公开实测数据（Observed）

### 2.1 Google Play 实测（`category_demand_probe.py`）
- **查询矩阵**：`<head kw:US:en_US>`, `<niche kw:US:en_US>`, `<local kw:BR:pt_BR>`
- **原始快照**：`temp/market-research/<slug>/<YYYY-MM-DD>/gp_probe.json`

| 排名/词 | 应用名 | 包名 | 估算总下载 | 折合日均 | 评分(评数) | 上线日 | 更新日 | 新包/异常标记 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |

- **近 24 个月新包增速与异常过滤摘要**：<列出真实跑出日均的新包，以及被 `relist_or_date_reset` 剔除的老包>

### 2.2 App Store (iOS) 实测（`ios_market_probe.py`）
- **查询矩阵与过滤**：`<queries>`（`fetched=X, kept=Y, filtered_out=Z`）
- **原始快照**：`temp/market-research/<slug>/<YYYY-MM-DD>/ios_probe.json`

| 应用名 | 开发者 | 主分类 / 年龄 | 上架 / 最近更新 | 活跃状态 | 评分(评数) | 评分增速(条/天) | 定价 / 榜位 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |

### 2.3 双端核心对比与增长驱动拆解
- **Google Play vs. App Store 结构差异**：<明确指出两端在体量、新包存活率、活跃度、审核与变现上的核心反差>
- **增长驱动分类**：<Organic/裂变 vs. Paid UA vs. 季节性/硬件配套，并标出 Category Arbitrage 分类错配案例>
- **关键词热度补充（ASO World）**：<有 token 填实测 `hot`；未配置写「未配置（跳过）」>

---

## 三、宏观趋势与变现基准（Estimated）
- **Sensor Tower *State of Mobile*（<年份>）**：<大盘与对应品类 IAP / 下载 YoY 趋势>
- **RevenueCat *State of Subscription Apps*（<年份>）**：<对应品类试用转化、续费留存、Hybrid 占比、Median / P90 RPI 锚点>
- **变现形态对比**：<单品一次性解锁 vs. 合集订阅 vs. 广告变现 / Web-to-App>

---

## 四、三层证据边界与漏算盲区（必读）

| 层级 | 具体项 | 说明与局限 |
| :--- | :--- | :--- |
| **公开实测（Observed）** | GP 内嵌安装数/日期、iOS 评分数/更新日/定价/RSS 榜位 | 抓取日期 `YYYY-MM-DD`；GP 计数值非 Play Console 官方报表；iOS 评分增速≠下载量 |
| **第三方估算（Estimated）** | Sensor Tower / RevenueCat 基准、公开披露竞品营收 | 行业样本估算，存在品类与区域偏差 |
| **推断与漏算盲区（Inferred / Blind Spots）** | Web-to-App 网页付费、IAA 广告收入、线下硬件收入、Paid vs. Organic 占比 | 商店口径会系统性低估重 Web2App 或重广告变现产品的真实流水 |

---

## 五、多方法三角测算（SAM / SOM）

| 测算方法 | 目标层级（SAM / SOM） | 估算区间（年 Consumer Spend） | 核心假设 | 置信度 |
| :--- | :--- | :--- | :--- | :--- |
| **Bottom-Up** | <区域双端 SAM> | \$X – \$Y | <分端年新增下载区间 × 分端保守 RPI> | Low / Medium |
| **Competitor-led** | <区域双端 SAM> | \$X – \$Y | <头部可见竞品年营收汇总 ÷ 集中度> | Low / Medium |

- **交叉校验结论**：<说明两组区间是否重叠；若偏差 >3×，明确写出冲突假设>
- **开发者实得（Proceeds）提示**：扣除 15%–30% 商店佣金与税费后约为上述区间的 70%–85%。
- **最敏感假设与验证方式**：<指出最能改变结论的 1 个假设，以及如何低成本验证>

---

## 六、判型、风险与下一步验证计划
- **分端判型**：Google Play：`假蓝海 / 浅天花板 / 高天花板可切入`；App Store：`...`
- **市场吸引力评分**：`XX / 50`（列出得分最高与最低的 2 项）
- **头号风险假设（Pre-mortem）**：<最可能导致项目失败的单点假设>
- **最小验证动作（Do Next）**：<先做哪一端、2–4 周 MVP 范围、核心验收/止损指标>
- **暂缓事项（Delay）**：<现阶段明确不要提前开发的功能>
```

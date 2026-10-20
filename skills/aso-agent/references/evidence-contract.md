# 运行与证据契约

## 本次运行上下文

JSON字段：target={platform:"android",store:"google_play",package_name,country,language}；seeds=[{keyword,cluster,relevance,basis}]；policy={rank_max_age_days:7,metric_max_age_days:30,conversion_min_visitors:100}。relevance是功能初筛人工判断，必须有basis，不是供应商指标。provider_aliases合并同源CLI/MCP，listing_locales限定既有语言集合，default_brand/brands限定标题品牌前缀（locale映射优先）。可附requirements_document、feature_sources、listing_source、claims_constraints、copy_review_patterns，资料路径由本次任务明确提供；不约定配置文件位置，不继承其他运行内容。

## 观测契约

顶层schema_version=1、与本次context完全一致的target、sources、keywords。每个keyword含keyword、feature={score,basis}（可null）、cluster、evidence数组。

每条观测必须含acquisition="network"、query_ref（对应实际渠道查询记录）、provider、source_type(FIRST_PARTY/ESTIMATED/LIVE_SERP/EXTERNAL_TREND)、source_ref（网络原响应URL或本次原始结果文件）、collected_at（含时区ISO时间）、metric_date（YYYY-MM-DD）、country、language、subject={role:target/competitor/query/unknown,package_name}、metric、value、unit、definition_verified、model_version。未知value/语言/包名/版本保持null。仅核实官方定义及实际响应后设置definition_verified=true。缺少市场/语言/时区/引用/日期/定义时不能评分。

| metric | 要求 |
|---|---|
| rank | 正整数，unit=position；目标role/package必须精确匹配；确认未排名才用null+checked_depth≥100 |
| serp | LIVE_SERP、unit=play_top10；value为明确1–10排名、十个不同package_name、人工intent_match布尔值；可附strength=strong |
| demand | ESTIMATED/FIRST_PARTY，unit为volume_index/traffic_index/searches_per_month，数值有限且非负 |
| difficulty | ESTIMATED、unit=score_0_100；按核实的提供商定义转换，留原值/依据，不猜分 |
| trend_7d/30d/90d | unit=growth_ratio；0.10表示10%；同提供商/指标日期/模型，保存原序列及计算依据 |
| visitors/acquisitions | FIRST_PARTY、目标精确匹配、unit=organic_search_count；同provider/period_start/end/model_version，获取≤访问，缺失不补零 |
| autocomplete | 实际来源、value=true/false，不由模型补true |

## 渠道状态契约

plan 输出 schema_version=2、target、baseline_url、channels。每条渠道含 provider、priority、docs_url、entry_url、requested_keywords、query_urls、queries、status、reason。plan 的 network_executed=false，不能当已执行结果。

状态：PLANNED / DOCUMENTATION_CHECKED / QUERY_SUCCEEDED / QUERY_EMPTY / QUERY_FAILED / PENDING / BLOCKED_AUTH / BLOCKED_BUDGET / BLOCKED_ACCESS / UNSUPPORTED / NOT_APPLICABLE。最后一项仅用于发布专用 API；研究渠道不能借此省略。阻碍、失败和不适用必须有具体原因。

成功或空结果的 queries 必须包含：kind="keyword_data"、network_executed=true、requested_context（完全匹配target）、query_url、collected_at（带时区）、observed_language（未知null）、requested_keywords、returned_keywords、returned_metrics、raw_ref（本次本地原结果）、raw_sha256。文档访问 kind="documentation" 不能计为查询成功。取得非空关键词/指标才是 QUERY_SUCCEEDED；实际查询为空用 QUERY_EMPTY。部分渠道成功时整体 PARTIAL_RESEARCH；全渠道核对器只检查记录完整性，不认证指标或意图。

上下文中的 seeds 是功能候选；它们没有网络需求证据时总分为空。evaluate 仅接受 acquisition=network 且具有 query_ref/source_ref 的观测。网络取得的实际原数据先按当前响应 schema 核对，再转换此契约，不将演示响应或过往运行当新查询。

## 评分（透明启发式，不是排名预测）

- R：Top10匹配≥5保留功能初筛分，3–4最高79，≤2最高60；缺SERP为null。<70 REMOVE。
- D：同provider/country/language/metric_date/metric/unit/model_version内至少五个不同词的midrank百分位。相同值取平均位置，真实零需求为0。群体不足null，不跨供应商比较。
- C：100−核实的0–100难度。Top10≥7强竞品且目标明确small时K扣20。
- K：目标1–10/11–30/31–60/61–100/>100映射60/95/75/50/25。确认未排名且R≥80/C≥50给30，未知null。Top10未出现不能断言未排名。
- T：完整7/30/90增长，clamp(50+100×(.2g7+.4g30+.4g90),0,100)。30/90平均>5% RISING，≥30% STRONGLY_RISING；下降阈值−5%/−30%。未验证完整窗口null。
- V：有效首方访问≥100，.4×min(100,visitors/10)+.3×min(100,acquisitions/3)+.3×min(100,CVR×200)。保守启发式，饱和参考1000访问/300获取/CVR50%，不是行业标准；小样本只展示CVR。
- 有V：.25R+.15D+.15C+.15K+.10T+.20V；否则.30R+.25D+.20C+.15K+.10T。任一必需项缺失/未裁决冲突则总分null，不重配权重。

HIGH=有效SERP+有效首方，或SERP+两家独立指标；MEDIUM=SERP+一家；其他LOW。同口径rank差异或同指标超过25%差异为DATA_CONFLICT。非等价供应商单位不可比；核实可比的跨供应商观测设置comparison_group。已知争议可标keyword.data_conflict=true，裁决原数据后再移除。

积极趋势证据要求30日增长>5%且90日不低于−5%，避免短期异常。P0需要分≥80、R≥80、STRONG、置信度≥MEDIUM，且需求≥75/C≥50/目标11–60/积极趋势/真实自然访问/V≥70中至少两项；分≥70 P1、≥60 P2；低相关移除。LOW不得强改。

QUICK_WIN：目标11–30且R≥80/D≥50/C≥50；GROWTH：31–100且相同门槛；DEFENSIVE：Top10且有效自然获取；DISCOVERY：确认未排名+autocomplete+竞品排名+上述门槛。缺证据type=IGNORE、action=补证，和REMOVE区分。长尾为已验证池至少三单词的候选，非英语由agent语义判断，不机械凑池。

## 文案与快照

文案JSON：variants=[{name,app_name,short_description,full_description}]。Unicode字符长度30/80/4000；提示不代表政策裁决。

快照：target、provider、model_version、window_days(7/14/30)、traffic_source=organic_search、period_start/end、keywords[{keyword,rank,visitors,acquisitions}]。after另含已核实public_effective_date；同长度、不重叠，before截止在生效前，after起点在生效日或之后。分母零CVR=null，rank_delta<0为改善。对比不作因果承诺。

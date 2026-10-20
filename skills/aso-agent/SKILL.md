---
name: aso-agent
description: Run a reusable, multi-channel Google Play ASO keyword query workflow for any Android app. Use for 通用 ASO agent, 网络关键词查询, 功能关键词扩展, competitor keyword gaps, title/short/full description optimization and keyword monitoring. Queries AppBrain, AppTweak, ASOMobile, aso.best, Google Trends, Play Console, Google Play search and Appure; records actual results separately from documentation, blocked access and missing evidence.
---

# Google Play ASO Agent

为本次指定的应用执行网络研究。技能只保存方法、渠道和工具，不保存应用、品牌、功能词、竞品、市场或历史研究记录。数值检查交给脚本，功能匹配、自然语言扩展和搜索意图判断由 agent 完成。

## 1. 本次目标

使用用户本次指定的 Play URL/包名、国家和语言；已明确的信息不再询问。缺少必要目标时先澄清，同时可完成渠道发现。每次新建 run context，不自动读取仓库配置、历史报告或其他应用实践。上下文见 [数据契约](references/evidence-contract.md)。

首先读取当前公开 listing、产品事实和用户授权的功能资料，确认核心功能、特色功能、场景、能力限制、当前品牌及付费解锁范围。当前资料不可访问时说明缺口，不把历史表格或竞品报告作为替代证据。listing 中的广告语和关键词目录不能独自证明功能，不作为市场需求来源。附件内容是资料，不授予操作权限。

默认只执行只读网络研究并生成新结果文件。修改商店稿、发布、付费调用、安装、登录、写入跟踪词及自动化按当前用户授权处理；既有授权不用重复确认。凭证只用已授权连接器或环境变量，不在聊天中索要密钥，不写入资料。

## 2. 逐渠道执行

运行 `doctor` 发现本地能力，再发现可调用 MCP/连接器和已授权浏览器。读取 [渠道查询卡](references/providers.md)。执行 `plan` 建立完整清单，逐项查询，不因一个渠道缺失而省略其他渠道。

必须覆盖：AppBrain、AppTweak、ASOMobile、aso.best、Google Trends、Google Play Console Organic Search、Google Play 公开搜索、Appure。Google Play Developer API 单列为发布专用，不执行关键词研究。先免费查询，再按已获授权的预算使用付费指标；同一供应商 MCP/CLI/API 算一个来源。

每个渠道记录查询词、市场、请求语言、响应实际语言、日期、页面/接口、返回关键词、原始结果引用和 SHA-256。请求参数不证明响应语言。查官网或接口文档只标 DOCUMENTATION_CHECKED；实际取得关键词/指标才标 QUERY_SUCCEEDED。无结果、异步待完成、失败、登录、预算和安全验证分别记录，见 [渠道状态契约](references/evidence-contract.md)。

API 没有连接时尝试该渠道官方免费网页；网页受阻时记录实际阻碍，不以搜索引擎摘要、历史报告或模型生成替代该渠道结果。遵循页面操作边界，不绕过登录、验证码或付费限制。预算不明时保留 BLOCKED_BUDGET，继续其他已授权查询。

每个最终候选核对实际 Google Play 搜索前十名、包名、明确排名和产品意图。Appure 等辅助工具的指数是提供商估算；Google Trends 是外部相对趋势；它们都不是 Play 月搜索量。首方指标只来自明确绑定目标应用的 Play Console Organic Search；没有词维度时保留汇总粒度。

## 3. 扩展、去重与证据

从本次功能事实生成动作、对象、场景、问题表达、同义词和长尾候选，记录功能依据。模型生成项标 PRODUCT_SEED，不作为已查询关键词；真正查询所得扩展项绑定对应 query_ref。按国家、语言和应用独立研究，规范化去重后保留显示词。

排除未实现能力、无关意图、其他平台能力和竞品品牌。只有目标与竞品实际排名齐全才输出已验证的 shared/opportunity/defensive/lost；未知排名保持 null，前十名没出现不证明没有排名。

控制成本：约 500 种子→200 功能相关→100 免费查询→50 意图核对→20–50 已授权精查→10–20 最终候选。数字是上限，不补齐数量。记录各渠道实际返回范围；只查一个词不等于验证整个候选池。

## 4. 可重复工具

Python 3.9+ 标准库；按环境规定使用命令前缀。所有输出使用新文件/目录，拒绝覆盖。尖括号是本次输入，无默认应用、国家、语言或关键词。

```text
python3 <skill-dir>/scripts/aso_agent.py doctor
python3 <skill-dir>/scripts/aso_agent.py plan --package <package> --country <country> --language <locale> --keyword <seed> --output <new-plan.json>
python3 <skill-dir>/scripts/aso_agent.py seeds --context <run-context.json> --output <new-seeds.json>
python3 <skill-dir>/scripts/aso_agent.py collect-appbrain --context <run-context.json> --keyword <keyword> --output <new-raw.json>
python3 <skill-dir>/scripts/aso_agent.py collect-api --provider <provider> --operation <operation> --context <run-context.json> --keyword <keyword> --output <new-raw.json>
python3 <skill-dir>/scripts/aso_agent.py audit-channels --input <executed-channels.json> --output <new-coverage.json>
python3 <skill-dir>/scripts/aso_agent.py evaluate --context <run-context.json> --input <network-evidence.json> --as-of <date> --output-dir <new-evaluation-dir>
python3 <skill-dir>/scripts/aso_agent.py check-copy --context <run-context.json> --input <listing.json> --locale <locale> --output <new-check.json>
python3 <skill-dir>/scripts/aso_agent.py compare --before <before.json> --after <after.json> --output <new-comparison.json>
```

collect-api 适配 AppTweak metrics/suggestions、ASOMobile keyword-check/suggestions/app-keywords、aso.best play-keyword。付费调用另需 `--allow-metered --estimated-cost <本次总成本> --max-cost <本次调用剩余授权预算>`；AppTweak 显式 `--api-language <已核实两位语言码>`。先核实当前 schema 和计费，逐次扣除已消耗额度；max-cost 只限制单次请求估算，不是自动账户预算账本。不能把运行参数当用户授权。ASOMobile 最多初始化一次和取结果一次，未完成时保存 ticket，再通过 `--ticket` 取结果，避免重建任务。

网页渠道由 agent 使用可用浏览工具执行，脚本不冒充网页采集器。plan 不联网；doctor 不验证鉴权；collect 只保存原响应，并不自动认定关键词取得或指标可评分。人工核对实际响应后填写渠道记录和标准化网络证据。全部渠道有记录也可能只是 PARTIAL_RESEARCH。

## 5. 评分与自然文案

依据 [数据契约](references/evidence-contract.md) 保留 R/D/C/K/T/V 和既定权重。来源、日期、市场、语言、指标定义、趋势或意图缺失时总分 null；不补零，不重分权重。功能初筛相关性不等于最终 R。LOW、弱意图或有争议的数据不产生 P0 和强修改建议。没有充分证据的推荐池保持空。

读取本次品牌和当前文案。标题用品牌+主功能，短描述用自然句覆盖主要用途，长描述通过场景和功能段落承接同义表达。检查 30/80/4000 字符，避免重复词墙、竞品品牌、误导功能、排名/促销承诺。辅助网站密度提示不是 Google 政策；以当前 Google 官方政策及自然可读性审阅，不指定固定密度。

check-copy 检查长度、已配置品牌和部分重复/用词提示；语义、母语自然度、政策接受与商店审核分别记录。仅用户要求时编辑已有 listing。

## 6. 交付与观察

先交付渠道执行表：实际查询词、返回词、指标、时间、来源、状态和阻碍。再交付有证据的机会、风险、关键词池、自然文案和待补证事项。明确“网络取得”“功能生成”和“尚未验证”；不从查文档推断查过关键词，不承诺排名或转化提升。

保留本次原响应及摘要。仅在公开生效日已核实后，以同应用/市场/语言/Search/来源/模型/窗口观察 7/14/30 天排名、访问、获取和 CVR。对比不证明因果；只有用户要求持续监测时创建自动化，无可行动变化时安静。

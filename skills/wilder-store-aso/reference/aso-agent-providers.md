# 渠道查询卡

目录：渠道清单；AppBrain；AppTweak；ASOMobile；aso.best；Google Trends；Play Console；Google Play；Appure；发布 API；执行记录。

## 必须逐项处理的渠道

| 渠道 | 查询任务 | 优先级 | 可执行路径 |
|---|---|---|---|
| AppBrain | 排名、建议、竞品及 keyword gap | P0 | 已发现 MCP → CLI → 官方网页 |
| AppTweak | Volume/Difficulty、排名、建议、实时搜索、Chance/KEI（实际接口支持时） | P1 | 已授权 MCP/REST → 已授权网页 |
| ASOMobile | Keyword Check/Suggest/App Keywords；traffic/CI/KEI/rank | P1 | REST → 官方免费工具（可能需账号） |
| aso.best | Google Play 关键词搜索前页、难度及目标位置 | P2 | 免费网页 → 已授权 MCP/REST |
| Google Trends | 同市场 7/30/90 天趋势与相关查询 | P2 | 官方网页或已授权官方 API |
| Play Console | 目标应用 Organic Search 访问/获取和实际搜索词（有该维度时） | P0 | 已授权连接器/集成或只读网页 |
| Google Play 公开搜索 | 当前目标 listing、搜索建议、前十名意图 | P0 | 官方 Play 网页/已授权搜索接口 |
| Appure 等网页辅助 | 搜索建议、相对需求、难度与交叉核对 | P3 | 官方免费查询工具 |
| Google Play Developer API | 发布专用 | 不适用 | 关键词研究不调用 |

每次确认当前官方 schema、支持平台、市场/语言和预算。文档查看、工具发现、接口调用、成功返回数据是不同阶段。原始输出不会自动变成可评分证据。以下接口核对日期为 2026-09-30，运行时应复核。

## AppBrain

[CLI 文档](https://www.appbrain.com/docs/api/cli)、[MCP 文档](https://www.appbrain.com/docs/api/mcp)。优先实际发现的只读 rankings/overview/history、competitors list/discover/keywords。CLI 用 --help 核实当前命令。免费资格、额度及鉴权按当前账户确认。

内置 collect-appbrain 只请求 `appbrain --json keyword rankings <keyword> --country <country>`，保留原 JSON。本命令未指定语言；requested_context.language 不能填进响应 observed_language。核对明确 rank，不把数组下标当排名。CLI 缺失时打开官方站点搜索 UI，提交本次候选，保存真实结果或访问阻碍。网页版搜索市场可能无法精确控制，记录该限制。

tracked add/remove、安装、登录及报告生成的资源消耗按用户授权处理。CLI/MCP/API 算同源，安全验证受阻不能绕过或当成已查询。

## AppTweak

[当前指标](https://developers.apptweak.com/reference/keyword-metrics-current)、[应用建议](https://developers.apptweak.com/reference/keyword-suggestions-app)、[文档索引](https://developers.apptweak.com/llms.txt)、[接入指导](https://developers.apptweak.com/reference/build-with-apptweak-data)。鉴权环境 APPTWEAK_KEY；请求头 x-apptweak-key 不保存。

内置 collect-api：
- operation=metrics：GET /api/public/store/keywords/metrics/current.json，keywords（1–10）、metrics=volume,difficulty、device=android、country、language。
- operation=suggestions：GET /api/public/store/keywords/suggestions/app.json，apps=本次包名、limit=10、device=android、country、language。

API language 是当前文档核实的两位代码，通过 --api-language 明确传入；不直接将 listing locale 当 API 参数。当前 volume+difficulty 为每词合计 20 credits；建议最多十条按每条 1 credit 估算。执行前复核官方价格及用户已授权总预算，不能只看令牌存在就消费。

其他排名、实时 SERP、历史、Chance/KEI/relevancy 通过已发现 MCP/当前 OpenAPI 选择实际支持端点；不得暗示内置脚本已实现这些端点。不能将 Apple search_popularity 用于 Android。volume 等是 ESTIMATED；仅明确连接目标 Play Console Organic Search 的指标可标 FIRST_PARTY。升级后的模型及日期单独记录。

## ASOMobile

[API 总览](https://api.asomobile.net/)、[Keyword Check](https://api.asomobile.net/keyword-check-request-20886130e0)、[Check 结果](https://api.asomobile.net/keyword-check-result-20886131e0)、[Suggest](https://api.asomobile.net/keyword-suggest-request-27076703e0)、[App Keywords](https://api.asomobile.net/app-keywords-request-20886138e0)、[免费工具](https://asomobile.net/en/free-tools/)。鉴权 ASOMOBILE_TOKEN，经 Bearer 头传入。

内置 collect-api：
- keyword-check：GET https://app.asomobile.net/asomobile-public-api/keyword-check/，platform=ANDROID、country、keyword。
- suggestions：POST 同前缀 /keyword-suggest，JSON 为 platform=ANDROID、country、keywords。
- app-keywords：GET 同前缀 /app-keywords/，platform=ANDROID、country、app_id=本次包名。

初始化取得 data.ticket_id；GET 对应 /result?ticket_id=… 取结果。脚本只初始化一次、最多取结果一次；响应尚未完成时标 PENDING 并保留 ticket，下次 --ticket 取结果，禁止无限轮询/重复初始化。request cost 必须覆盖本次初始化和结果读取，计费按账户/当前文档核实。

原始响应 code 可能是数值（示例 201/200），不能只假设 SUCCESS 字符串。核对真实 traffic/ci/kei/rank、日期和量纲，指标为 ESTIMATED，实际搜索结果另标 LIVE_SERP。接口没有语言参数时保留 observed_language=null。网页通过 Keyword Check/Suggest 进入工具；注册/登录页不是取得关键词结果。

## aso.best

[REST 文档](https://aso.best/docs/api)、[MCP 文档](https://aso.best/docs/mcp)、[免费关键词页](https://aso.best/tools/keywords)。网页先明确选择 Google Play、国家，再输入词并 Look up；异步页面等待真实结果，不以进度完成或旧的热门词作为本次查询证据。

内置 operation=play-keyword：POST https://aso.best/api/v1/tools/play_keyword，body={phrase,country,app}。ASOBEST_TOKEN 用 Bearer 头传入。API/MCP 套餐、次数与工具 schema 在授权账户核实；GET /api/v1/tools 可发现当前 schema。

Play 结果含首屏排名、评分数量和 difficulty，不提供官方 Play 月搜索量。其它 competitor_finder/read_competitor/compare_apps/niche_analysis 只有当前 schema 和实际输入支持 Google Play 才调用，不能搬用 Apple 隐藏关键词字段逻辑。追踪、分享、邮件和 listing 更新工具不属于只读查询。

## Google Trends

[官方入口](https://trends.google.com/trends/explore)、[数据说明](https://support.google.com/trends/answer/4365533)。按本次国家、查询词、时间范围查询，保存实际序列、相关查询和查询类型。一次最多五个词；分批归一化口径不同，不能直接比较相对数值。用同一 90 天序列计算 7/30/90 天变化时保存明确算法和端点；窗口不完整则保持 null。

来源类型 EXTERNAL_TREND；相对指数不是 Google Play 搜索量。网页、API 不可访问或样本不足如实记录，不将外部网页热度用于证明 Play 需求。

## Google Play Console

[官方入口](https://play.google.com/console/)、[获取报告说明](https://support.google.com/googleplay/android-developer/answer/9859173)。核对账号权限、目标包名、Organic Search、国家/语言及起止日期。保存实际展示维度和访问/获取定义；无词维度则保留汇总，不能分摊到候选词。没有授权的第一方连接时标 BLOCKED_AUTH，继续其他渠道。

经多个平台转送同一 Play Console 数据只计一个 FIRST_PARTY 来源。AppTweak 估算 installs、ASOMobile organic estimates 不是此来源的替代品。

## Google Play 公开搜索

打开 plan 的 baseline_url 核对当前资料，再逐词打开 query_urls 或商店搜索 UI。明确 gl/hl、实际选择的市场/语言和观察时间。保存前十名包名、显示排名及人工 intent_match；网页分区、个性化或缓存不能假装 Android 客户端统一排名。缺深度不能断言目标无排名。网页未暴露 autocomplete 时只记录实际可见内容。

## Appure 与其他网页辅助

[Appure 关键词工具](https://appure.io/tools/aso-keyword-research)。选择 Google Play、Market，输入本次 seed，点击 Research，读取真实结果表；分别保存 keyword、traffic、difficulty、opportunity 和公开 Top Apps 链接。无明确语言选择时响应语言保持未知，不由国家推断。

工具说明中的 traffic 是相对 0–100 指数，difficulty/opportunity 是其规则估算；标 ESTIMATED，不冒充第一方流量。其他辅助网站仅在确认真实入口、平台、量纲后补充，并保持来源独立。辅助网站关于字符上限或密度的说法不取代 Google 官方政策。

## 发布 API 与内容政策

[Developer API](https://developers.google.com/android-publisher) 单列 NOT_APPLICABLE：负责发布管理，不提供所需关键词搜索量。研究任务不执行 edits/listings 更新。

[Google 字段上限和重复关键词](https://support.google.com/googleplay/android-developer/answer/9859152?hl=en)、[Metadata 政策](https://support.google.com/googleplay/android-developer/answer/9898842?hl=en)。标题/短描述/长描述上限为 30/80/4000；政策语义检查与审核结果分开。第三方密度阈值不是官方排名规则。

## 执行记录

逐渠道按实际证据填写状态，不省略付费/登录渠道。CLI 仅适配表述明确的操作；网页工具由 agent 执行，不能声称自动网页接口存在。audit-channels 拒绝缺渠道、以文档访问冒充成功和原结果缺失/摘要改变。输出必须写明当前成功查询的词与指标范围，其他仍待补证。

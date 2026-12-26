# 共用上报协议

- 业务起止与计算见 [指标要求](metrics.md)；本文件只定义共用采集和上报。

## 1. 适用范围

- 第 1/5/7/8 项适用；第 2/3/4/6 项取火山原生数据，不新增业务事件、不裁剪 SDK 内部事件，不删取数所需记录或分母。
- 原生字段见 [核实要求](metrics.md#apm-fields)。

### 上报去向

- 按业务/场景确认平台或接收服务、应用/项目、测试/生产环境、现有 SDK/封装/接口及代码/配置位置；不同去向分开记录。
- 先查源码、配置和数据约定；未明确或冲突先澄清，不新增/切换通道、不照搬其他项目链路。沿用现有缓存、补报和发送能力，不因接入重建队列、重试或原始 JSON 通道；字段缺失或被覆盖时按下文仅补必要信息。
- 结果写项目提案，清单引用，不新增事件字段；发送、接收和入库分别核对。

## 2. 唯一事件

- 开始仅本地记录时间/身份；首次结果只发一次结束事件，多个指标复用同次结果。
- 不发开始、迟到诊断或独立排除事件。
- 尝试按应用/环境/attempt_id 唯一，对应同场景和本地起点；普通日志 ID 不替代 attempt_id。
- 重传沿用原 ID/事实，平台去重结果，不依赖开始事件配对。

| event_name | 含义与触发时机 | 稳定事件 ID 后缀 | 保留原因 |
| --- | --- | --- | --- |
| ux_attempt_end | 首次判定五类业务结果之一，或确认合法排除时，记录唯一关闭结果 | :end | 提供耗时/P75、失败率及取消/未知/排除数量所需的结果 |

## 3. 字段

- 按结果选用；字符串非空，耗时使用非负 JSON 整数，单位毫秒，按实际时差向下取整。禁止用字符串或布尔值代替数值。

| key | 类型 / 单位 | 何时传 | 为什么保留 |
| --- | --- | --- | --- |
| attempt_id | string / 无 | 所有事件 | 标识一次尝试，区分并发和用户重试，保证重传去重；公共日志 ID 通常只能识别单条事件 |
| outcome | string / 无 | 所有 end：success、failure、timeout、cancelled、unknown，或合法排除标记 excluded | 区分五类业务结果与范围排除，计算分母、失败率、耗时惩罚样本及单列数量 |
| elapsed_ms | integer / ms | 成功、失败、超时、取消、excluded 必传；unknown 仅同域耗时可知时传 | 保存实际经过时间；超时固定记录判定边界，用于耗时统计与时间线核对 |
| reason | string / 无 | unknown、excluded 必传；其他 end 可省略 | 解释为何无法判定或排除，防止丢失原因；其余结果的固定原因可由 outcome 得到 |
| error_code | string / 无 | 仅 failure，必传真实错误码 | 核对明确失败的依据，区分不可恢复错误和普通告警；不编造厂商码 |

- 不适用字段省略，不强制 null；未知耗时省略 elapsed_ms，不补0或10秒。
- 必填缺失属异常，成功不重复上报完成耗时。
- event_name/scene_id 映射到现有通道参数，缺项才补，不在正文重复传；场景用 [固定登记](metrics.md#scene-config)，不含动态用户/房间ID。
- 这是团队协议，非火山原生事件。

### 通道公共信息

| 通道应提供的信息 | 必要性与核对要求 |
| --- | --- |
| 应用、平台、环境 | 区分 App、Android/iOS 和测试/生产，防止混算 |
| 尝试开始时的 App 版本 | 保持同一尝试的统计归属；延迟补报不能改为当前版本 |
| 原始时间信息 | 本地保存开始 UTC 和结果原观测时间，映射到通道公共信息；平台按原开始时刻归属统计窗口，结果时间用于时间线核对，不使用上传时间 |
| 稳定事件 ID（如已核实的 log_id） | 按应用/环境去重；可用 attempt_id 加事件表后缀映射到现有字段，同一事件重传不变 |

- 逐项目核实真实字段及值来源并写提案（P09）；缺项或覆盖原值时由统一适配器只补必要信息，页面/RTC调用方不重复填。
- 保留开始UTC、结果原观测时间及开始时版本；仍按原开始时刻归窗，不用结束/上传时刻或 elapsed_ms 倒推起点。

## 4. 结果判定

- T=10000 ms（10秒）；恰好T成功有效，严格大于T且有持续pending证据才超时。
- 先捕获事实时刻再串行裁决，定时器不能覆盖更早结果。

| outcome | elapsed_ms | reason |
| --- | --- | --- |
| success | 真实完成时差，≤T | 可省略；若传固定 ready |
| failure | 真实失败时差，≤T | 可省略；若传固定 terminal_error |
| timeout | 固定 T；实际检查时刻留本地 | 可省略；若传固定 deadline_exceeded |
| cancelled | 明确撤销的真实时差，≤T | 可省略；若传固定 user_cancelled |
| unknown | 同一时钟域内可知的观测时差；不可知则省略，不跨重启推算 | 必传下列统一原因之一 |

- unknown 原因仅限：
  - background_interrupted：后台中断。
  - observation_lost：观测丢失。
  - process_interrupted：进程中断。
  - undefined_completion_rule：已确认空首页/资料无昵称、尚无合法完成规则。

- 未取数据不当空内容；missing_terminal不是客户端原因。
- 后台中断/完成规则未定义的已知时差≤T；观测丢失保留可知同域时差，过T也不能反推持续pending；进程中断不跨重启算耗时。
- failure仅用真实终止错误码；普通告警不直接失败，缺码留证据缺口，不造码通过验收。

- excluded 仅限第1项 apm_page_voice_room：
  - end携 outcome=excluded、reason=no_occupied_seat；elapsed_ms为≤T的实际确认时差，不携错误码，不当成功耗时。
  - 须本次有效数据确认占麦数和可见昵称数均为0、观测完整；数据未知、已失败或超时均不可排除。
  - 属范围排除，非第六类业务结果；单列且不入第1项P75，不自动迁入第5项（P07），其他场景不得自用。

- 超时后首次匹配成功仅留本地诊断和真实完成时刻，不再上报、不覆盖timeout、不增成功样本；重复/冲突回调同样仅留诊断，不覆盖首次事实。

### 本地状态

- 业务全量 sample_rate=1，页面/RTC采集超时10秒；场景入口、起点、范围按指标登记，项目不得自增减过滤。
- 评分零分线不能替代采集超时。

| 信息 | 保存位置与用途 |
| --- | --- |
| kind、cohort、entry_type、start_profile、page_id、readiness_rule_id、超时和采样配置 | 场景配置；确定采集对象与统一规则，可由 scene_id 查得 |
| 口径/场景/采集实现版本、文档指纹、APM/RTC 厂商及 SDK 版本 | 项目提案、发布配置或诊断记录；用于版本追溯和信号核实 |
| 开始 UTC、时钟域、开始/观测单调时间、入口序号、owner_generation、join_generation | 本地状态；正确计时、保留窗口归属、排序和排除旧回调 |
| coverage、deadline_pending_confirmed、end_source、error_domain | 本地判定与诊断依据；确认观测连续性、信号来源和错误分类 |
| parent_attempt_id、join_type | 本地重试关系；用户明确重试新建尝试，SDK 内部重试沿用原起点 |

- 按恢复需要持久化未结算尝试的身份/场景/开始UTC/开始时版本；诊断留证，不整包上传本地状态。

- 页面本地数量、启动分类和呈现职责见 [页面判断](metrics.md#page-local)。

- RTC代次、重试与回调归属见 [RTC判断](metrics.md#rtc-ownership)。

### 计时、恢复与传输

- 用包含休眠的连续单调时钟，核实各端的采时 API 和单位换算。
- 墙钟仅归窗，SDK elapsed、墙钟或跨重启时钟不得直接相减。
- 调用/回调入口同步采时和递增序号，再串行裁决；同一采样时刻按序号，不按队列或上传顺序。
- 9秒捕获成功、12秒处理仍算9秒。
- 后台中断未结算→unknown；此前已可靠越T→保留timeout；仅失焦不视后台。
- 已持久化终态原样补报；仅可靠未结算记录→原attempt_id报unknown/process_interrupted且无耗时；无可靠记录留覆盖缺口，不补造。
- 异步发送保持快照；重传用稳定事件ID，不能每次重新生成log_id。
- 用原精度判断结果和超时，确定终态后再换算为 `elapsed_ms`。以毫秒表示实际时差，向下取整后上报，例如 386.875 ms 上报 386。
- 核对原参数、传输还原与入库的字段覆盖/精度/时间/身份/去重；无开始事件不算缺报，结果缺失结合独立操作与本地记录核对，不凭结果流宣称完整、不扩分母。
- 冲突隔离、不最后写覆盖；沿用已有授权，不增设备指纹。
- 按需省略null，不为此新增原始JSON通道。

### 格式兼容

- 切换前在提案说明数据侧映射、格式兼容及App版本；历史事实/格式保留，不冒充未经更新的原完整协议。
- 新结果只使用 `elapsed_ms`。历史结果按字段及版本归一到毫秒后再参与统计。
- 新旧按应用/环境/attempt_id去重；历史独立排除映射为excluded，不改原数据、不重复计数，冲突隔离。
- 历史开始/诊断不入分母；字段精简不得改变过滤、分母或计分。

## 5. 上报示例

- 仅列业务参数，事件名/场景和公参走通道；每行独立合成示例，不能替代真实验收。
- excluded仅第1项语音房。

| 情况 | 通道事件 | 业务参数 |
| --- | --- | --- |
| 成功 800.001 ms | ux_attempt_end | `{"attempt_id":"demo_1","outcome":"success","elapsed_ms":800}` |
| 明确失败 50 ms | ux_attempt_end | `{"attempt_id":"demo_1","outcome":"failure","elapsed_ms":50,"error_code":"DEMO_TERMINAL_ERROR"}` |
| 超过 10 秒仍 pending | ux_attempt_end | `{"attempt_id":"demo_1","outcome":"timeout","elapsed_ms":10000}` |
| 用户 200 ms 主动取消 | ux_attempt_end | `{"attempt_id":"demo_1","outcome":"cancelled","elapsed_ms":200}` |
| 250 ms 观测丢失 | ux_attempt_end | `{"attempt_id":"demo_1","outcome":"unknown","reason":"observation_lost","elapsed_ms":250}` |
| 250 ms 转后台 | ux_attempt_end | `{"attempt_id":"demo_1","outcome":"unknown","reason":"background_interrupted","elapsed_ms":250}` |
| 重启只恢复到本地未结算尝试 | ux_attempt_end | `{"attempt_id":"demo_1","outcome":"unknown","reason":"process_interrupted"}` |
| 250 ms 确认空首页/资料无昵称且无完成规则 | ux_attempt_end | `{"attempt_id":"demo_1","outcome":"unknown","reason":"undefined_completion_rule","elapsed_ms":250}` |
| 200 ms 确认空麦 | ux_attempt_end | `{"attempt_id":"demo_1","outcome":"excluded","reason":"no_occupied_seat","elapsed_ms":200}` |

- DEMO_TERMINAL_ERROR是示意码，非厂商码。
- 业务案例见 [页面](metrics.md#page-cases)/[RTC](metrics.md#rtc-cases)，验收见 [真实信号](acceptance.md#signals)。

# 八项指标接入要求

- 按指标查起止点和排除条件；共用事件/字段见 [上报协议](reporting.md)，验收及 P01–P10 见 [接入验收](acceptance.md)。

| 编号 | 指标 | 统计 key | 数据来源 | kind |
| --- | --- | --- | --- | --- |
| 1 | 页面可用耗时 | apm_page_usable_p75_ms | 业务埋点 | page_open |
| 2 | 崩溃用户比例 | apm_crash_device_ratio | 火山 APM | null |
| 3 | 长卡顿用户比例 | apm_long_block_device_ratio | 火山 APM | null |
| 4 | 冷启动可用耗时P75 | apm_cold_start_usable_p75_ms | 火山 APM | null |
| 5 | 页面打开失败率 | apm_page_open_failure_rate | 业务埋点 | page_open |
| 6 | 低帧率样本占比 | apm_fps_bad_sample_ratio | 火山 APM | null |
| 7 | 语音通道接通耗时P75 | apm_rtc_connect_p75_ms | 业务埋点 | rtc_join |
| 8 | 语音通道加入失败率 | apm_rtc_join_failure_rate | 埋点分析 | rtc_join |

<a id="scoring"></a>

## 统计与评分

- 统一取最近 28 天，同 App/平台/版本/场景；设备全窗去重，分位数用完整样本，P75 取升序第 ceil(N×0.75) 个（业务埋点）；火山 P75 算法须核实。
- 不平均每日 P75、分组比例或累加每日设备数；客户端只报事实，不报 P75、比例或分数。
- 总分 100；相邻计分线之间线性换分。
- 第 1 项三页分别评分后等权平均，中间不取整，最终保留两位小数。
- 分母为 0、任一页面缺数据、未对齐或缺报影响判断：标待验证，不重分配权重、不出完整可比总分。

| 指标名称 | 满分/权重 | 满分线（100%） | 优秀线（90%） | 达标线（80%） | 零分线（0%） |
| --- | --- | --- | --- | --- | --- |
| 1．页面可用耗时 | 20 | 0 秒 | 1 秒 | 1.5 秒 | 5 秒 |
| 2．崩溃用户比例 | 15 | 0% | 0.1% | 0.3% | 0.6% |
| 3．长卡顿用户比例 | 15 | 0% | 0.1% | 0.5% | 1% |
| 4．冷启动可用耗时P75 | 10 | 0 秒 | 2 秒 | 3 秒 | 10 秒 |
| 5．页面打开失败率 | 10 | 0% | 0.1% | 0.5% | 1% |
| 6．低帧率样本占比 | 10 | 0% | 1% | 5% | 10% |
| 7．语音通道接通耗时P75 | 10 | 0 秒 | 0.8 秒 | 1.5 秒 | 10 秒 |
| 8．语音通道加入失败率 | 10 | 0% | 0.1% | 0.5% | 1% |

<a id="metric-1"></a>

## 1. 页面可用耗时 · apm_page_usable_p75_ms

### 定义

- 仅首页、语音房、资料页；首页称业务冷启，第 4 项技术冷启独立取火山数据。

### 数据来源

- 业务埋点；事件与字段按 [共用协议](reporting.md#2-唯一事件)。

### 开始点

| 场景 / scene_id | 开始点 |
| --- | --- |
| 首页：业务冷启 · `apm_page_home` | 仅图标点击前 App 主进程不存在、本次点击触发新进程的冷启动；开始为图标真实点击时刻，来源及同域映射待核实，不用应用初始化替代 |
| 语音房 · `apm_page_voice_room` | 点击进入语音房被接受，导航、鉴权和取数之前 |
| 用户资料页 · `apm_page_user_profile` | 点击打开用户资料页被接受，导航、鉴权和取数之前 |

- 应用内点击被接受后、导航/鉴权/取数前采时；图标真实点击及连续时钟映射待核实，不以 Application/AppDelegate/页面入口替代。

### 结束点

| 场景 / scene_id | 结束点 |
| --- | --- |
| 首页：业务冷启 · `apm_page_home` | 首页任意一个真实列表 item 实际可见 |
| 语音房 · `apm_page_voice_room` | 本次目标房间任意一个真实麦位昵称实际可见；确认无人上麦则排除 |
| 用户资料页 · `apm_page_user_profile` | 本次目标用户的昵称实际可见 |

- 仅本次目标真实内容实际可见才完成；真实缓存满足同一可见条件也纳入。
- 骨架、占位、旧/被遮挡内容、接口返回、赋值和渲染提交均不算。
- 出现一个指定内容即可，不等全量图片、控件、RTC 或有声；中转 finish 转交同一尝试，不重置或直接判失败。
- 先核实真实控件类型、绑定/绘制回调及目标归属，接通正常成功终点；仅接开始与退出、使正常完成一律落为 unknown，不算完成接入。
- 呈现证据留代码与时间线，不假定通用可见性 API；经项目明确批准采用绘制完成代理时，记录可见性条件及调度误差，不称精确屏幕呈现，未批准仍按原定义核实。

<a id="page-local"></a>

#### 本地判断

- 业务适配器提供真实起止、失败、取消、排除信号；公共组件管理身份、时钟及代次。
- 数量/启动分类仅本地使用，不上传昵称、账号或房间敏感内容。
- `ready_content_count`：未观测为 null，成功≥1，资料页≤1；房间可见昵称数≤占麦数。
- `occupied_seat_count`：仅语音房；未取得为 null，确认无人为 0，其他页面为 null。
- `launch_state`：仅首页为 cold，其他页面为 null。

### 异常与排除

| 场景 | 终止异常 | 降级边界 |
| --- | --- | --- |
| 首页：业务冷启 | 明确无法到达首页；真实空列表完成规则待确认，记 unknown | 不新增替代完成条件；骨架、占位和旧目标内容不算完成 |
| 语音房 | 明确无法进入目标房间；未获得麦位数据不是确认空麦 | 不新增替代完成条件；骨架、占位和旧目标内容不算完成 |
| 用户资料页 | 明确无法打开目标资料；无昵称且没有已确认完成规则则 unknown | 不新增替代完成条件；骨架、占位和旧目标内容不算完成 |

- 首页仅图标冷启；后台/预热进程、通知/外链、分类不明不建正式尝试，缺口留诊断，不伪记 cancelled/excluded。
- 事后发现分类不符则隔离，已报事实不改写。
- 项目明确批准不同入口范围或应用内最早可观测起点时，登记 profile/版本、与原定义的差异及证据，按项目口径单列；不回推未观测区间、不改本 Skill 统一登记、不冒充火山技术冷启。现有通道无法区分口径时仅补必要标识。
- 若项目范围明确排除登录流程，须在上报首页结果前确定范围；转登录不报，登录后不补报，不把范围外流程伪记 cancelled/excluded。
- 空麦须本次有效数据确认；未取得数据不当 0，失败/超时后不回改，排除后不再等后来上麦。
- 排除仅本项，不自动用于第 5 项或 RTC。
- unknown 必须有事实来源；通用结果和边界按 [结果判定](reporting.md#4-结果判定)。

### 计算

- 三页各自按统一范围取 P75：success=min(实际耗时,5秒)，failure/timeout=5秒；取消、未知、空麦排除单列，不入分位数。
- 每页按计分线换为 0～20 分，再按统一规则等权平均；缺一页待验证，不补权重。
- 三页 P75≤1秒才是“三页均优秀”，平均≥18分不保证每页优秀。
- 5秒是评分零分线，10秒是采集超时；两者独立。

<a id="page-cases"></a>

#### 核对案例

- 6秒可见：success、elapsed_ms=6000，计分封顶5秒，不能记 timeout。
- 200ms确认空麦：excluded、elapsed_ms=200，两种数量均为0；12秒才成功：保留原 timeout，完成时刻仅本地诊断。
- P06：图标采时、冷启分类及内容呈现；P07：空首页/资料无昵称规则。
- 配置见 [场景登记](#page-config)，上报示例见 [协议](reporting.md#5-上报示例)。

<a id="metric-2"></a>

## 2. 崩溃用户比例 · apm_crash_device_ratio

### 定义

- 致命崩溃设备占同覆盖范围启动设备的比例。

### 数据来源

- 火山 APM；核对 SDK、致命类型、分母、补报及覆盖。

### 开始点

- 在授权监控范围内启用 SDK，保留同范围启动设备；实际启动触发点待核实，不以 onResume/PV 替代。

### 结束点

- SDK 捕获致命崩溃；按原发生时刻统计，重启仅补报。

### 异常与排除

- ANR、非致命错误、主动退出或仅进程消失不算崩溃；未监控/缺报不等于无崩溃。

### 计算

- 全窗去重致命崩溃设备数 / 同范围去重启动设备数。
- 同设备多次崩溃保留各事件；同事件重传不增计，无崩溃设备仍有启动记录。
- P01/P02 待核实。
- 取数见 [启动设备](#apm-startup-records)、[崩溃记录](#apm-crash-records)。

<a id="metric-3"></a>

## 3. 长卡顿用户比例 · apm_long_block_device_ratio

### 定义

- 长卡顿设备占同范围启动设备的比例。

### 数据来源

- 火山 APM；核对原生监控、全量采集和同范围启动分母。

### 开始点

- SDK 阻塞/停顿区间真实起点；线程、前后台范围和检测方式待核实，不另写计时器替代。

### 结束点

- SDK 观测结束的实际持续时长，不用上传时刻或定时器延迟。

### 异常与排除

- ≥2500ms 纳入，2400ms 不纳入；舍入、阈值或采样不同标未对齐。
- 网络/页面慢不是本项。

### 计算

- 全窗去重长卡顿设备数 / 同范围去重启动设备数；不得以部分慢样本配全量分母。
- 受控测试核对边界、时长、类型、次数和补报；开关打开不证明全量。
- P01/P03，字段见 [卡顿记录](#apm-block-records)。

<a id="metric-4"></a>

## 4. 冷启动可用耗时P75 · apm_cold_start_usable_p75_ms

### 定义

- 火山确认的技术冷启动样本 P75；App、平台、SDK/应用版本、窗口和筛选一致。

### 数据来源

- 火山 APM；核实 SDK 冷启动配置，不以第 1 项业务冷启替代。

### 开始点

- 所选火山项真实开始信号；回调、时钟、位置待核实，不自定 Application.attachBaseContext/AppDelegate 为起点。

### 结束点

- 所选火山项真实结束信号；首帧、可交互、业务可见与“可用”的对应含义待核实。

### 异常与排除

- 沿用核实后的冷/热分类及失败、超时、取消、后台、缺失处理；不套业务五类结果或10秒超时，不新增 kind=cold_start。

### 计算

- 同窗/范围的火山 P75；核对算法、样本数和单位，不用均值或每日 P75 平均值。
- P01/P04：SDK版本/平台/开关/采样、真实起止信号及是否需指定完成信号均须留证。
- 取数见 [技术冷启](#apm-cold-records)。

<a id="metric-5"></a>

## 5. 页面打开失败率 · apm_page_open_failure_rate

### 定义

- 按页面打开结果计算失败率；可与第 1 项复用同次结果，不重复上报。
- 本地 kind=page_open；共用场景、原时间和核心参数，本地判定观测完整性。
- 正式页面范围及与第 1 项映射仍待确认。

### 数据来源

- 业务埋点；共用事件/字段按 [协议](reporting.md#2-唯一事件)。

### 开始点

- 有效打开意图被接受、前置处理之前；首页图标起点是否纳入待对齐。

### 结束点

- 本次打开的 success/failure/timeout/cancelled/unknown，不能只报失败。

### 异常与排除

- 明确不可恢复失败或持续观测越过10秒仍不可用，分别记 failure/timeout；取消、未知单列。
- 第 1 项首页范围和空麦排除不自动迁入，也不自动算成功/失败；中转 finish 不直接失败，迟到成功不改原超时。

### 计算

- (failure+timeout)/(success+failure+timeout)；分母为0待验证。
- 仅按去重后的结果计算，不依赖开始事件；缺结果结合本地与独立操作记录核对，不补造超时、不删慢/失败尝试。
- P07 确认前不自定义场景、空内容或排除分母；时间归属见 [协议](reporting.md#通道公共信息)。

<a id="metric-6"></a>

## 6. 低帧率样本占比 · apm_fps_bad_sample_ratio

### 定义

- 登记滚动/动效页面的原生有效帧率样本，包含 BAD 与非 BAD。

### 数据来源

- 火山 APM；核对 FPS 监控、场景、有效性和采样。

### 开始点

- SDK 有效窗口真实起点；长度、触发条件待核实，不自选1秒或整页时长。

### 结束点

- 原生窗口结束，保留 FPS/桶及该记录代表的样本数。

### 异常与排除

- 沿用 FPS_BAD（0～40FPS）；40的精确边界、静止/后台过滤、跨端/Surface 范围待核实。
- 无效/未采集不当0FPS，不用慢帧比例替代。

### 计算

- FPS_BAD样本数 / 有效帧率样本数；保留聚合权重，不平均各条比例、不把聚合桶等权算一条。
- 同脚本核对滚动、动效、静止、后台及补报去重，缺证据标未对齐。
- P01/P05，见 [FPS 样本](#apm-fps-records)。

<a id="metric-7"></a>

## 7. 语音通道接通耗时P75 · apm_rtc_connect_p75_ms

### 定义

- 主动实际 SDK 加入耗时，含首次加入和用户明确重试。

### 数据来源

- 业务埋点；共用事件/字段按 [协议](reporting.md#2-唯一事件)。

### 开始点

- 实际 SDK join 包装调用前立即采时；不含调用前 HTTP 进房、Token、鉴权等待，自动重连单列。

### 结束点

- 引擎/连接、频道和加入代次匹配的本次加入成功回调；成功或终止错误回调在入口采时，再串行裁决。

<a id="rtc-ownership"></a>

#### 回调归属

- 引擎/目标/加入代次、重试关系留本地；厂商和 SDK 版本写接入记录，不逐条上传。
- initial_join 首次；explicit_retry 新建 attempt 并本地关联前次。
- 声网常见成功信号：Android onJoinChannelSuccess；iOS rtcEngine:didJoinChannel:withUid:elapsed:。
- 签名、重载、joinSuccessBlock 按项目版本核对；block/委托重复只结算一次。
- 回调不携 attempt_id；必须验证真实归属，不能只生成 generation 或把旧回调配给最新尝试。
- 证据不足记未知并调查，不改产品加入流程。
- 耗时取本地连续单调时差，不直接用 SDK elapsed；远端加入、音频首帧和有声不是结束信号，不因此上传频道/用户敏感内容。
- 官方参考：[Android](https://api-ref.agora.io/en/voice-sdk/android/3.x/classio_1_1agora_1_1rtc_1_1_i_rtc_engine_event_handler.html) · [iOS](https://api-ref.agora.io/en/voice-sdk/ios/3.x/Protocols/AgoraRtcEngineDelegate.html)；实际版本映射见 P08。

### 异常与排除

- SDK 同步致命返回或明确不可恢复加入错误才失败；调用受理不算成功，普通告警不结束，不把所有 onError 算失败。
- SDK 内部重试沿用原起点，用户重试新建；自动重连单列，无降级终点，空麦排除不适用。

### 计算

- 统一范围内：success=min(实际耗时,10秒)，failure/timeout=10秒，升序取第 ceil(N×0.75) 个。
- 原成功耗时、失败时差和结果照实保留，不伪造“10秒成功”；取消/未知单列，不平均每日或分组 P75，也不证明实际有声。

<a id="rtc-cases"></a>

#### 核对案例

- 80ms匹配成功回调：elapsed_ms=80；失败/超时用10秒计分。
- 12秒迟到成功仅本地诊断，不改原 timeout、不增成功次数。
- P08 见 [验收](acceptance.md#pending-verification)；配置见 [RTC 登记](#rtc-config)。

<a id="metric-8"></a>

## 8. 语音通道加入失败率 · apm_rtc_join_failure_rate

### 定义

- 复用第 7 项 apm_voice_channel_join 的参数、场景、错误及结果；不另采或另发失败率事件，本地确认代次归属。

### 数据来源

- 埋点分析。

### 开始点

- 同第 7 项实际 SDK join 前，不用点击进房起点。

### 结束点

- 同第 7 项，本次加入结果。

### 异常与排除

- failure/timeout计入失败，cancelled/unknown单列；迟到成功不改终态，已接通后断流不算本次加入失败。

### 计算

- (failure+timeout)/(success+failure+timeout)；分母为0待验证。
- 第 7 项失败/超时用10秒惩罚，第 8 项计入失败分子；不得只用成功样本算 P75。
- 100次可判定加入：97成功、2失败、1超时，失败率3%；可恢复告警不增失败，自动重连不混入。
- 待核实同 P08。

<a id="scene-config"></a>

## 场景登记配置

- 仅本地配置；版本/标识均为字符串，android_profile/ios_profile 对应各端起点，page_id/readiness_rule_id 用于本地页面与可用条件匹配。
- approved=定义已登记，defined=范围已明确，均不等于实现验收；pending_verification=实现待验证，draft=草案。
- 负责人/证据填 [接入记录](acceptance.md#integration-record)。

| 设置 | 值 |
| --- | --- |
| registry_version | 1.4.1 |

<a id="page-config"></a>

### 三页面

- 以下共用值与场景差异合并后构成每页完整配置。

| 设置 | 三页共用值 |
| --- | --- |
| kind | page_open |
| formal_scope_status | defined |
| owner | 统一客户端指标维护方 |
| status | approved |
| implementation_status | pending_verification |

| 设置 | 首页 | 语音房 | 资料页 |
| --- | --- | --- | --- |
| scene_id | apm_page_home | apm_page_voice_room | apm_page_user_profile |
| scene_version | 2 | 1 | 1 |
| page_id | home | voice_room | user_profile |
| readiness_rule_id | apm_home_first_item_visible_v1 | apm_room_first_nickname_visible_v1 | apm_profile_nickname_visible_v1 |
| cohort | cold_icon_open_home | accepted_user_navigation | accepted_user_navigation |
| entry_type | app_icon | user_action | user_action |
| android_profile | icon_click_v1 | user_action_v1 | user_action_v1 |
| ios_profile | icon_click_v1 | user_action_v1 | user_action_v1 |
| allowed_exclusion | null | no_occupied_seat | null |
| required_launch_state | cold | null | null |

<a id="rtc-config"></a>

### RTC 加入

| 设置 | 值 |
| --- | --- |
| scene_id | apm_voice_channel_join |
| scene_version | 2 |
| kind | rtc_join |
| cohort | active_join |
| entry_type | sdk_join |
| android_profile | sdk_join_v1 |
| ios_profile | sdk_join_v1 |
| owner | 填写中央场景负责人 |
| status | draft |
| implementation_status | null |

<a id="apm-fields"></a>

## 火山字段语义与取数示例

- 以下仅为所需语义，不是 SDK 原生 key。
- 真实事件名、SDK版本、平台、key/类型/单位未核实，映射值为 null、证据为空。
- 逐端逐版本取证后填接入记录；使用已有授权标识，不新增设备指纹。
- 所有记录包含公共字段，下方仅列专属字段。
- 复用的是字段定义，各记录取自身原值；occurred_at 不沿用启动记录时刻。

| 设置 | 值 |
| --- | --- |
| authority | expected_normalized_semantics_only |
| overall_status | 待核实 |
| platform_assignment_status | confirmed_by_user |
| statistics_platform | volcengine_apm |

| 公共语义 key | 期望类型 | 期望单位 |
| --- | --- | --- |
| app_id | string | none |
| app_version | string | none |
| platform | string | none |

<a id="apm-startup-records"></a>

### 启动设备

- 崩溃/长卡顿共用此分母；监控灰度与分母覆盖不同标未对齐。

| 语义 key | 期望类型 | 期望单位 |
| --- | --- | --- |
| device_key | string | none |
| occurred_at | string | UTC |

| 案例 | 示意事实 | 处理 |
| --- | --- | --- |
| started_device | 已授权设备启动记录 | 只有映射和覆盖核实后，设备计入28天启动分母 |

<a id="apm-crash-records"></a>

### 致命崩溃

- 另复用启动设备的 device_key、occurred_at 字段定义。

| 语义 key | 期望类型 | 期望单位 |
| --- | --- | --- |
| event_key | string | none |
| crash_category | enum | none |
| is_fatal | boolean | none |

| 案例 | 示意事实 | 处理 |
| --- | --- | --- |
| fatal_crash | is_fatal=true | 已核实为致命类别时才计入分子；真实类别映射待核实 |
| nonfatal | is_fatal=false | 不进入致命崩溃分子 |

<a id="apm-block-records"></a>

### 长卡顿

- 另复用启动设备的 device_key、occurred_at 字段定义。

| 语义 key | 期望类型 | 期望单位 |
| --- | --- | --- |
| event_key | string | none |
| block_duration_ms | number | ms |
| observation_scope | string | none |

| 案例 | 示意事实 | 处理 |
| --- | --- | --- |
| block_2400 | block_duration_ms=2400 | 不满足 ≥2500 ms 的阈值 |
| block_2500 | block_duration_ms=2500 | 在真实采集语义核实后纳入受影响设备 |

<a id="apm-cold-records"></a>

### 技术冷启 P75

| 语义 key | 期望类型 | 期望单位 |
| --- | --- | --- |
| p75_ms | number | ms |
| sample_count | integer | samples |
| startup_class | string | none |
| timing_definition | string | none |
| window_start_at | string | UTC |
| window_end_at | string | UTC |

| 案例 | 示意事实 | 处理 |
| --- | --- | --- |
| cold_start_p75_pending | p75_ms=null | 正式来源为火山 APM；统计项、起止点及 P75 配置待核实，不以业务首页耗时替代 |

<a id="apm-fps-records"></a>

### FPS 样本

| 语义 key | 期望类型 | 期望单位 |
| --- | --- | --- |
| sample_key | string | none |
| scene_id | string | none |
| window_start_at | string | UTC |
| window_duration_ms | number | ms |
| fps | number\|null | frames/s |
| is_valid_sample | boolean | none |
| fps_bucket | enum\|null | none |
| sample_weight | integer | samples |

- 示例 window_duration_ms=1000、sample_weight=1 不定义真实窗口；NON_BAD 仅为示意分类。

| 案例 | 示意事实 | 处理 |
| --- | --- | --- |
| fps_0 | fps=20, is_valid_sample=true, fps_bucket=FPS_BAD | 分子+1，分母+1 |
| fps_1 | fps=55, is_valid_sample=true, fps_bucket=NON_BAD | 仅分母+1 |
| fps_2 | fps=null, is_valid_sample=false, fps_bucket=null | 不进入有效样本分母，不把 null 转为 0 |

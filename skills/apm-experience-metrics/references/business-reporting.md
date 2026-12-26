# 2.0.0 迅数业务指标上报字典

七项共用结果事件 `ux_attempt_end`。在有效点击处创建尝试并记下单调时钟起点，首次结算时发送一条结果。用户再次操作使用新 ID，已有上报通道补发同一结果时保留原 ID、时间与字段。按应用、环境、attempt_id 去重。应用、平台、环境、开始时的 App 版本和原始开始时间优先映射现有公参，延迟上报仍按原始开始时间归窗。

## 共用字段

| 字段 | 类型与填写条件 | 含义 |
| --- | --- | --- |
| scene_id | 字符串，必填 | 下表七个固定值之一 |
| scene_version | 字符串，所有结果必填 | 对应 scene_id 的口径版本，七个场景起始值均为 `"1.4.1"`，补报沿用原值 |
| attempt_id | 字符串，必填 | 唯一标识一次操作，整批连送使用一个 ID |
| outcome | 字符串，必填 | success 成功、failure 明确失败、timeout 超时、cancelled 主动取消、unknown 无法判定、excluded 范围排除 |
| elapsed_ms | 非负整数，毫秒 | success 必填。timeout 固定 10000。其余结果在同一时钟域内耗时可靠时填写，未知则省略 |
| reason | 字符串，unknown 和 excluded 必填 | unknown 可用 observation_lost（观测丢失）、background_interrupted（后台中断）、process_interrupted（进程中断）。家族群确认被移出用 removed_from_group |
| error_code | 字符串，failure 有实际错误码时填写 | 保留业务或 SDK 返回的错误码 |

## 场景与专属字段

| 指标 | scene_id | 专属字段（字符串） |
| --- | --- | --- |
| 消息 Tab 打开耗时 | apm_message_tab_open | 无 |
| 私聊详情页打开耗时 | apm_private_chat_open | 无 |
| 家族群聊页打开耗时 | apm_family_group_chat_open | entry_type 必填，conversation_list 会话列表、my_groups 我的群组、group_search 群搜索结果、plaza_direct 广场直达 |
| 直播间半屏消息列表打开耗时 | apm_room_message_list_open | entry_type 必填，按项目登记实际入口。display_mode 填 half_sheet。成功首显时 first_content_source 必填，cache 缓存、network 网络、unknown 无法核实 |
| 直播间迷你资料卡打开耗时 | apm_room_mini_profile_open | 无 |
| 礼物面板打开耗时 | apm_gift_panel_open | 无 |
| 送礼成功耗时 | apm_gift_send | submit_mode 必填，single 单笔赠送、combo_single 逐笔连送、combo_batch 自动合批连送 |

入口按触发动作登记稳定值，各端将等价入口映射到相同值。确认首显来源时检查实际显示的数据。查询 2.0.0 数据时按本表 scene_id 筛选。仅用去重后的 success 计算耗时并展示成功样本数，其他结果分别计数，combo_batch 单独统计。10 秒边界与迟到回调按 [Skill 统计规则](../SKILL.md)处理。

## 上报样例

以下为同一事件的独立业务参数，应用与环境等公参由通道提供。示例中的 room_toolbar 表示直播间工具栏入口。

```jsonl
{"scene_id":"apm_message_tab_open","scene_version":"1.4.1","attempt_id":"demo-1","outcome":"success","elapsed_ms":112}
{"scene_id":"apm_private_chat_open","scene_version":"1.4.1","attempt_id":"demo-2","outcome":"cancelled","elapsed_ms":300}
{"scene_id":"apm_family_group_chat_open","scene_version":"1.4.1","attempt_id":"demo-3","entry_type":"conversation_list","outcome":"excluded","reason":"removed_from_group","elapsed_ms":125}
{"scene_id":"apm_room_message_list_open","scene_version":"1.4.1","attempt_id":"demo-4","entry_type":"room_toolbar","display_mode":"half_sheet","first_content_source":"cache","outcome":"success","elapsed_ms":140}
{"scene_id":"apm_room_mini_profile_open","scene_version":"1.4.1","attempt_id":"demo-5","outcome":"unknown","reason":"process_interrupted"}
{"scene_id":"apm_gift_panel_open","scene_version":"1.4.1","attempt_id":"demo-6","outcome":"timeout","elapsed_ms":10000}
{"scene_id":"apm_gift_send","scene_version":"1.4.1","attempt_id":"demo-7","submit_mode":"combo_batch","outcome":"success","elapsed_ms":320}
{"scene_id":"apm_gift_send","scene_version":"1.4.1","attempt_id":"demo-8","submit_mode":"combo_single","outcome":"failure","elapsed_ms":210}
```

项目试接时用同一次 attempt_id 核对原始参数、迅数接收记录和入库字段，确认数值类型、去重与专属维度可查询。

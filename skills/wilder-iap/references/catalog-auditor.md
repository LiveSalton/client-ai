# 脱敏报价校验工具

`scripts/audit_catalog.py` 使用 Python 3.9+ 标准库，只读取最多 2 MiB JSON，不联网、不改源文件、不生成购买参数。不接受原始 API 响应或日志，只接受经过人工/适配器脱敏且字段受控的标准化数据。

## 数据约定

完整合成样例见 [catalog.example.json](../assets/catalog.example.json)。金额/商品都是示例，不代表任何项目当前商品。

顶层必填 `schema_version: 1`、`source_kind: sdk|fixture`、`platform: google_play|app_store`、非空 `quotes`。

每条报价必填：

- `quote_id`：本文件内唯一，能区分同商品不同报价。
- `product_id`、`product_type: subscription|non_consumable|consumable`。
- `eligibility: eligible|ineligible|unknown`、三位大写 `currency`。
- `phases`：按时间排列的计费阶段。
- 可选公开身份字段：`base_plan_id`、`offer_id`、`purchase_option_id`，可为空；本工具不检查平台购买参数是否完整。

每阶段必填：

- `price_micros`：非负 64 位整数，1 单位货币 = 1,000,000 micros。Apple Decimal 仅在可精确表达时转换，不能先转 double；无法表达时不要用此工具验算。
- `display_price`：实际本地化文字，仅校验非空，**不校验其数值、币种与金额一致性**。
- `period`：一次性用 null；订阅用日期型 ISO 周期，例如 P1M/P1Y/P7D。周期必须精确相等才允许比较，P1M 与 P30D 不视为等价。
- `recurrence: once|finite|infinite`；`cycles` 对应 1、正整数、0。infinite 必须在最后。一次性商品只能有一个 once 阶段。
- 可选 `reference`，必填 `source`、`evidence`、`product_id`、`currency`、`period`、`price_micros`。只有 `source: store` 且同商品/币种/周期、有正节省额、报价声明符合资格，才输出折扣候选；其余压制折扣并给出原因。

`reference.source` 还接受 manual/historical/derived 以报告不应冒充商店原价的输入，它们不产生折扣候选。evidence 是脱敏字段路径/说明，不能是原始 payload。需人工验证同权益/期限、税务口径和参考价当前有效；工具无法认证声明的 store 来源。

## 输出与限制

输出仅包含索引、阶段分类、整数节省额/四舍五入百分比候选和固定原因码，不回显产品文字、证据文字或任意输入值。

- 退出 0：输入结构可处理，**可能仍有优惠被压制**；必须阅读 warnings。
- 退出 2：结构/类型/周期规则不成立，或无法读取 JSON；错误不回显原始内容。
- 试用不显示 -100% 付费折扣；只按阶段归类。最终续费价仍由原始有效报价展示。
- 四舍五入得到 0% 或非零实售价对应 100% 时，压制整数折扣候选；可在业务层独立核实金额节省展示，不显示误导性徽章。
- 任何结果都含 `not_live_proof: true`；fixture 另含 `synthetic_preview_only` 提醒。
- 不检查未返回的商品、资格真假、查询时间、完整购买参数、格式化价正确性、源头数据真实性或交易状态。不能据此启用购买/解锁会员。

导出采用白名单，禁止 token、offerToken、收据、签名、订单号、账户数据、密钥及额外字段。未知字段直接拒绝且不回显值；但无法识别被误塞进合法文本字段的秘密，因此**导出前脱敏仍是必要前提**。本工具不能自动净化任意日志。

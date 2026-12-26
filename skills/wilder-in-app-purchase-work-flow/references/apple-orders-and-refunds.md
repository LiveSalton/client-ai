# Apple 订单与退款查询手册

用于排查 iOS / iPadOS / macOS 真实成交、退单明细与退款原因。全部流程为**只读查询**，不会修改商店商品或触发扣费。

## 1. 两类苹果官方接口的分工与硬边界

苹果出于隐私策略将「汇总报表」与「单笔交易/退款详情」拆在两套独立接口中，排查前必须先分清职责：

| 接口体系 | 核心端点 | 所需凭据与 JWT 要求 | 能查到什么 | 查不到什么（硬边界） |
| --- | --- | --- | --- | --- |
| **App Store Connect API** | `GET /v1/salesReports`（`SALES/SUMMARY`、`SUBSCRIPTION_EVENT/SUMMARY`） | App Store Connect API Key（`.p8`）+ `issuer_id` + `key_id` + **`vendor_number`**；JWT **不带** `bid` | 每日全量成交与退款汇总（退款行表现为 **`Units < 0`**）、SKU、国家/地区、版本号、实付币种与开发者净收益 | **不含 `transactionId` 或 `orderId`**；通常有 1–2 天发布延迟，前一日返回 `HTTP 404` 表示未出数而非 0 退单 |
| **App Store Server API** | `GET /inApps/v1/lookups/{orderId}`<br>`GET /inApps/v2/refund/lookup/{transactionId}`<br>`GET /inApps/v2/history/{transactionId}`<br>`POST /inApps/v1/notifications/history` | In-App Purchase Key（`SubscriptionKey_*.p8`）+ `issuer_id` + `key_id` + **`bundle_id`**；JWT **必填** `bid` | 指定订单/交易的完整历史、精确退款时间 `revocationDate`、官方退款原因码 `revocationReason`（`0` = 其他原因，`1` = App 问题）、以及已配置 V2 回调的历史通知 | **不提供“列出全量交易”接口**；未收集 `transactionId`/`orderId` 且未接 Server Notifications V2 时无法直接按时间列出单笔退款原因 |

补充核对原则：
- 客户端分析埋点（如 GA4 `in_app_purchase`）在 StoreKit 2 下可能漏报成交且**不含苹果退款回调**；`canceled`（结账弹窗点取消）属于未扣款放弃，不能当作真实退单。

## 2. 凭据与输入配置（中性约定）

凭据文件必须存放在受控本地路径（如 `~/.config/<app>/apple/` 或 `.gitignore` 忽略目录），**严禁写入仓库、日志、示例或本 Skill 包**。

1. **App Store Connect API 凭据 JSON**（用于 `--mode sales`）：
   ```json
   {
     "key_id": "<ASC_KEY_ID>",
     "issuer_id": "<ISSUER_ID>",
     "key_filepath": "/path/to/AuthKey_<ASC_KEY_ID>.p8",
     "app_identifier": "com.example.app",
     "vendor_number": "<VENDOR_NUMBER>"
   }
   ```
   `vendor_number` 也可通过命令行 `--vendor-number` 传入（在 App Store Connect → 付款和财务报告顶部可见）。
2. **App Store Server API 凭据 JSON**（用于 `--mode lookup` / `--mode notifications`）：
   ```json
   {
     "key_id": "<IAP_KEY_ID>",
     "issuer_id": "<ISSUER_ID>",
     "key_filepath": "/path/to/SubscriptionKey_<IAP_KEY_ID>.p8",
     "app_identifier": "com.example.app"
   }
   ```
3. **可选交易 ID 清单 JSON**（`transactions.json`）：仅包含纯数字字符串数组，如 `["2000000000000001"]`。

## 3. 标准排查流程（4 步闭环）

所有只读查询均可通过随包脚本 `scripts/query_apple_orders.py` 执行（纯 Python 标准库 + `/usr/bin/openssl`，零第三方依赖）：

### Step A：先查每日销售与退款汇总（定位日期、国家、SKU 与版本）
```bash
python3 <skill-dir>/scripts/query_apple_orders.py \
  --mode sales \
  --asc-config /path/to/asc-api-key.json \
  --vendor-number <VENDOR_NUMBER> \
  --start-date 2026-01-01 \
  --end-date 2026-01-14 \
  --sku-prefix com.example.app
```
- 检查输出中的 `refunds`（`units < 0`）、`sales`（`units > 0`）与 `missing_dates`（返回 `404` 的日期标注为“日报未出数”，不计为 0 退单）。
- 订阅产品加 `--include-subscription-events` 同步拉取 `SUBSCRIPTION_EVENT/SUMMARY`（`version=1_3`）。
- 若需仅看退款行，加 `--refunds-only`。

### Step B：按用户提供的 Order ID 或已知 Transaction ID 追查退款原因
```bash
# 已知用户收据 Order ID（如 MXXXXXXXXX）
python3 <skill-dir>/scripts/query_apple_orders.py \
  --mode lookup \
  --server-config /path/to/apple-server.json \
  --order-id <ORDER_ID>

# 已知一个或多个 Transaction ID（或通过 --transactions-file 批量传入）
python3 <skill-dir>/scripts/query_apple_orders.py \
  --mode lookup \
  --server-config /path/to/apple-server.json \
  --transaction-id <TRANSACTION_ID>
```
- 沙盒测试加 `--sandbox`（切换至 `https://api.storekit-sandbox.itunes.apple.com`）。
- 脚本会自动按 `revision` 分页拉取 `refund/lookup` 与 `history`，解码 JWS payload 中的关键字段：
  - `productId`、`purchaseDate`、`price` / `currency`、`environment`
  - `revocationDate`（退款时间）
  - `revocationReason`：**`1` = App 问题导致退款**（需优先排查对应版本崩溃/功能故障），**`0` = 其他原因退款**。
- 注意：随包脚本的 JWS payload 解码仅用于只读字段核对，**不等同于 Apple Root CA 证书链验签**；生产服务端交付与对账须在后端完成证书链验证。

### Step C：若配置了 Server Notifications V2，回溯历史退款通知
```bash
python3 <skill-dir>/scripts/query_apple_orders.py \
  --mode notifications \
  --server-config /path/to/apple-server.json \
  --days 30
```
- 若返回 `0` 条且后台未配置通知 URL，需明确向用户说明：想要长期自动追查每笔退款原因，应在 App Store Connect 配置 **App Store Server Notifications V2** 回调地址，或在受控后端落库成交后的 `transaction.id`。

### Step D：交叉排查故障根因（当 `revocationReason = 1` 或某版本集中退单时）
- 将 Step A 锁定的「国家 + 版本号 + 日期」与客户端遥测/崩溃日志（如预览中断、支付恢复失败、Crash Organizer 堆栈）交叉对照，先给出根因证据再提修复方案。

## 4. 失败处理与常见报错恢复

| 现象 / HTTP 状态 | 常见原因 | 标准处理动作 |
| --- | --- | --- |
| `salesReports` 返回 `404` | 当日或昨日日报尚未生成，或当天无任何记录 | 记入 `missing_dates`，如实说明“日报未发布或无记录”，稍后复查，不判为 0 退单 |
| `salesReports` 返回 `400` | 传了不支持的 `reportSubType`（如 `SALES/DETAILED`）或版本不匹配 | 仅使用 `SALES/SUMMARY/1_0` 与 `SUBSCRIPTION_EVENT/SUMMARY/1_3` |
| `Server API` 返回 `401` | 用错了密钥（把 ASC API Key 当成 In-App Purchase Key）、JWT 缺少 `bid`、或 `bid` 与应用不一致 | 核对 `SubscriptionKey_*.p8`、`key_id`、`issuer_id` 与 `app_identifier` |
| `Server API` 返回 `404` | 生产/沙盒环境不匹配，或 `transactionId` 不属于当前 Bundle ID | 切换 `--sandbox` 复测并核对 `app_identifier` |
| 缺少 `vendor_number` 或交易号 | 凭据不完整或 `transactions.json` 为空 | 脚本返回结构化 `unconfigured` / `missing_input` 提示并退出，停止臆测结论 |

官方参考：
- [App Store Connect API - Download Sales and Trends Reports](https://developer.apple.com/documentation/appstoreconnectapi/download-sales-and-trends-reports)
- [App Store Server API - Get Refund History](https://developer.apple.com/documentation/appstoreserverapi/get-refund-history)
- [App Store Server API - Look Up Order ID](https://developer.apple.com/documentation/appstoreserverapi/look-up-order-id)
- [App Store Server API - Get Notification History](https://developer.apple.com/documentation/appstoreserverapi/get-notification-history)

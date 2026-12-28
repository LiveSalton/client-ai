# Google Play 官方 USD 地区价格转换与写入

## 1. 接口与价格含义

地区定价使用 Google Play 官方 `monetization.convertRegionPrices`。部分连接器将其命名为 `convert_monetization_region_prices`；先发现工具并读取真实参数定义，不假定各连接器参数一致。没有工具时使用已有认证链路调用官方 REST 或 SDK，不要求安装新的连接器。

```http
POST https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{packageName}/pricing:convertRegionPrices
Authorization: Bearer <由现有凭据链路提供，不记录>
Content-Type: application/json

{"price":{"currencyCode":"USD","units":"14","nanos":990000000}}
```

14.99 仅为格式示例，不是任何产品默认价格。`price` 是不含税基准价；若批准的美元价属于含税价，先明确口径，不能直接当税前传入。可选 `productTaxCategoryCode` 使用实际商品税类；省略则按官方默认税类计算。OAuth scope 为 `https://www.googleapis.com/auth/androidpublisher`。转换虽为 POST，但不更新商品。

若已有 Python Google API 客户端 `service`，等价调用为：

```python
body = {"price": approved_usd_money}
if product_tax_category_code:  # 无指定税类时为 None；不编造税类
    body["productTaxCategoryCode"] = product_tax_category_code
result = service.monetization().convertRegionPrices(
    packageName=package_name,
    body=body,
).execute()
```

不得将密钥、访问令牌或完整认证异常写入输出。新价格按十进制转为整数 units（字符串）和 nanos，避免浮点丢精度；响应 Money 原样保留，不再用本地汇率、VAT 表或心理尾数重算。

| 返回字段 | 用途 |
| --- | --- |
| `convertedRegionPrices` | 地区代码映射；每项保留 `regionCode`、含税 `price`、税额 `taxAmount` |
| `convertedOtherRegionsPrice` | 不支持本币地区的 USD/EUR 备用价；这两个备用价不含税，不冒充每国本币 |
| `regionVersion` | 本次换算地区版本；连同响应保存，按目标写入接口要求传递，不硬编码版本 |

“全球 174 个”不保证每次响应恒为 174，也不保证每个国家支持本币。枚举完整返回集合，再与项目批准的销售范围、商品当前可售地区求映射；数量变化需解释，不自行补汇率或删减为 21 国。其他地区备用价需单列比较；未授权修改时保留原配置。空响应、关键字段缺失、币种/地区不一致、金额无效或目标地区缺失时先调查，不静默跳过后报全量成功。

含税价与税额用于价格展示和核对，不是开发者净收入。不得重复加税，不得从含税价扣税后又作为消费者新价写入。净收入还受平台费、结算、退款等影响；收入目标只作单独校验，不能自动覆盖已批准的 USD 基准。

## 2. 完整操作闭环

1. **读取与明确范围。** 核对应用、商品/基础方案/购买选项/优惠 ID、税类、批准 USD 金额、目标地区、存量订阅影响及本次写入授权。分页读取相关资源，保存更新前快照。仅更新 Skill 时不读取凭据、不联网查询私人商品、不写线上价格。
2. **官方换算。** 对每个不同 USD 金额和税类组合调用一次转换，保存请求、完整响应、时间及实际地区数量。标准价与优惠价如需分别换算，应各有真实依据；不凭空生成划线原价。
3. **形成请求计划。** 订阅映射目标 `basePlans[].regionalConfigs[].price`，一次性商品映射指定 `purchaseOptions[].regionalDetails[].price`；优惠按其真实类型及当前 API 字段处理，不把所有优惠都转为某个固定折扣。若客户端通过同商品下的原价参照基础方案（如 `monthly-standard` / `yearly-standard` 与 `monthly` / `yearly` 成对配置）展示真实划线原价与折扣率，须先核对并同步转换/创建/激活对应参照方案，避免只配实售价导致页面隐藏划线价。对其他地区价格按相应资源模型映射。保留可用状态、未涉及地区和无关字段，核对 updateMask 与地区版本要求。
   - **首次创建一次性商品（`oneTimeProducts`）前置检查**：若历史线上包体未声明 `<uses-permission android:name="com.android.vending.BILLING" />`，Play Developer API 创建一次性商品会返回 `HTTP 400 INVALID_ARGUMENT: Can't create product. To fix, request billing permission.`；此时须先将含 `BILLING` 权限的新版 APK/AAB 上传至任意测试轨道（含内部测试），再执行一次性商品创建与激活。
4. **全范围预检。** 输出所有目标地区的新旧币种、完整 Money 金额、税额、差额和更新/跳过理由，附返回数、目标数、缺失数。仅本地计划不等于 Google 服务端验证。另行批准的地区覆盖价必须显式记录来源和差异，不能悄悄恢复旧 21 国矩阵。
5. **获授权后写入。** 提交经核对的最小请求，多商品/方案请求不是整体原子事务。保存逐项结果，部分失败停止盲目重试；先回读确认成功范围，只重试尚未达到批准目标的项；补偿须在已有授权范围内。读回失败或结果不确定时保持未确认，不宣告失败或成功。转换成功不意味着任何商品已改价。
6. **回读及端上核对。** 对所有涉及资源（含优惠）重新读取，逐地区逐字段比对批准目标；保留数量、状态及不一致项，不仅保存 JSON 就宣布通过。Google Play 配置、客户端 SDK 实际报价、支付/权益结果分别验收；旧订阅是否迁价另按专项范围执行。

在项目既有商品事实源/任务记录中使用以下最小记录，不新增平行台账：

| 必填记录 | 内容 |
| --- | --- |
| 基准 | 商品目标 ID、USD Money、不含税口径、税类与批准来源 |
| 转换 | 请求/响应文件、调用时间、实际地区集合及数量、regionVersion、其他地区备用价 |
| 差异 | Before、完整计划、缺失/跳过原因、地区覆盖价依据 |
| 写入/回读 | 授权范围、逐项结果、After 对比及未一致项；未写入则明确标注 |

## 3. 旧工具边界与恢复

`recommend_pricing.py`、`pricing-tier-matrix.template.json` 和 `calculate_net_margin.py` 含静态汇率、税率或地区策略，只能辅助讨论。它们不提供实时官方地区价，不作为转换失败的备用真值。

`apply_anchored_pricing.py` 尚未调用官方换算，默认 dry-run 仍会联网读取并写本地快照；现有输出不等于已比较全部字段，多个 PATCH 无整体原子性，回读也未完整验证优惠。因此本流程不直接执行它的 `--apply`；需使用已核对的 API 请求计划，或在明确的后续脚本改造任务完成验证后再采用。

认证失败先核对 scope、账号权限与应用；转换失败不改线上。缺目标地区或版本过期时重新读取/转换并重做差异，价格变化后原批准不能自动沿用。超时写入先回读再决定是否重试，不能保证无损回滚。所用凭据沿项目管理，不在本 Skill 保存。

官方依据（执行前核对当前定义）：[monetization.convertRegionPrices](https://developers.google.com/android-publisher/api-ref/rest/v3/monetization/convertRegionPrices)。

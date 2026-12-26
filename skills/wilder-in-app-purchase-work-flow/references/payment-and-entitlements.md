# 支付、恢复与权益

## 一条可恢复的处理链

页面只发意图，支付层管理交易，权益层发布状态，业务门禁统一订阅权益。不要让“支付按钮调用返回”“商店对话框关闭”直接设置会员。

```text
商品加载 -> 有效选中报价 -> 商店结账
                         -> 取消/失败：恢复可操作状态
                         -> 等待：不授权，继续监听/对账
                         -> 已购/恢复 -> 验证 -> 幂等交付 -> 按平台完成交易
                                              -> 权益同步所有使用方
```

这是应用层职责示意，不要求新建框架。页面 busy 状态、商店交易状态、权益有效性不要混成一个 boolean。

## 平台完成交易

### Google Play

- 先监听并处理历史未完成购买；查询/重连与应用恢复时对账。PENDING 不授予、不确认，转换为 PURCHASED 后再验证和交付。
- 非消耗型购买用 acknowledge；消耗型按消费策略 consume，消费也满足确认要求。先查看 acknowledged/consumed 状态，使用可重试的幂等入口。
- 新购买通常需在 PURCHASED 后三天内确认，不能等下一次启动；测试和预付短周期的时限不同，应按当前文档实现及时处理。新 token 的首次购买、变更方案、重新订阅等都检查是否需确认，不把每次自动续费当新购重复确认。
- 服务端已有验证/交付/确认所有权时客户端不再竞争完成。若无后端，说明当前信任模型及限制，复用已有客户端验证，不把 SharedPreferences 会员开关当生产验证。

依据：[集成与处理购买](https://developer.android.com/google/play/billing/integrate)、[确认规则](https://developer.android.com/google/play/billing/release-notes)、[预付订阅时限](https://developer.android.com/google/play/billing/subscriptions)。

### Apple StoreKit

- 应用级交易监听及当前权益恢复先于页面购买；StoreKit 2 验证结果通过后才授予，处理未完成交易及应用外购买。
- 交付/持久化完成后 finish。未验证成功或交付暂时失败，不得当作成功解锁；按项目重试策略保留待处理状态。
- StoreKit 1 的失败交易、Flutter 包装中的无效收据等，按锁定 API 的终结规则单独处理，不能一刀切“只有成功才允许清理任何交易”。不误 finish 仍 pending 的交易。
- 恢复入口与正常启动的权益读取分开。`AppStore.sync()` 放在用户主动恢复场景，不能每次启动强制触发可能出现认证提示的同步；StoreKit 2 主动恢复应先检查本地已同步的 `Transaction.currentEntitlements`，已购直接返回恢复成功避免无谓弹窗，仅在未查到权益时再调用 `AppStore.sync()`，且捕获 `StoreKitError.userCancelled` 返回现有状态而非误报恢复失败。

依据：[Transaction](https://developer.apple.com/documentation/storekit/transaction)、[finish](https://developer.apple.com/documentation/storekit/transaction/finish())、[sync](https://developer.apple.com/documentation/storekit/appstore/sync())、[StoreKit 1 终结事务](https://developer.apple.com/documentation/storekit/finishing-a-transaction)。

### Flutter

- 使用项目已有 `purchaseStream` 订阅所有者，在购买前订阅，覆盖恢复/重放，生命周期结束正确取消或由应用级容器持有。
- 检查锁定版本 `in_app_purchase` 及 platform packages 源码；`completePurchase` 在两端承担不同原生事务完成语义。按 `pendingCompletePurchase` 与处理状态调用，不额外再接一套原生 acknowledge/finish。
- 消耗型商品明确 `autoConsume` 与手动 consume 的归属；平台默认不同，不能复制非消耗品逻辑或让两层同时消费。
- 每个交易隔离失败，不因批次中一笔出错丢掉其余购买；退出商店页面不能取消应用级补单处理。

依据：[插件接入与完成购买](https://pub.dev/packages/in_app_purchase)、[PurchaseDetails](https://pub.dev/documentation/in_app_purchase/latest/in_app_purchase/PurchaseDetails-class.html)。

## 防止报价和回调串线

- 主商店、挽留与发起结账用同一商品身份和报价来源。只允许项目批准的基础方案/优惠；查不到时展示不可用或重新报价，不能回退到旧试用、其他地区、其他档位。原价必须同币种有依据。
- 回调按购买会话关联；只由发起入口消费取消。后台对账和用户主动恢复可复用查询，但不得互相提前解锁按钮、覆盖较新交易结果或把失败当空记录。真实等待、恢复结果、页面动画是独立状态。

## 幂等、持久化和有效期

幂等键使用项目受控存储的商店交易身份/购买 token 与业务账户绑定，不用按钮点击 ID 代替真实交易身份。原始敏感数据仅在需要的验证/持久化链路内处理。交付已完成、确认失败时只重试确认，不再次发货或累加时长；处理完成状态持久化以支持进程重启。

验证要检查应用、商品、环境、购买状态、归属/重放以及有效期限，不能只信客户端传来的 productId 或价格。后端可用时把敏感验证与交付放入现有后端。[Google 安全建议](https://developer.android.com/google/play/billing/security)

订阅取消续费不等于立即失去已付期限；到期、撤销/退款、宽限期、暂停和欠款分别映射。服务端通知只作为触发器，必要时向商店查询最新状态；不把本地时钟或旧缓存当永久真相。设备离线时沿用项目明确的缓存策略，不能悄悄改变已有容错或安全边界。[订阅生命周期](https://developer.android.com/google/play/billing/lifecycle/subscriptions)

所有付费能力、首页会员外观、套餐页和设置共用权益状态。购买/恢复后的通知只发生一次；导航关闭由单一所有者执行，防止成功回调与会员监听各 pop 一次。恢复非消耗型权益不能作为重新发放消耗型资产的依据；消耗型余额恢复依赖已有发货/账户记录。

## 应用免费体验次数

它不是商店的免费试用订阅。先确认计数由原生、Flutter 还是后端管理，保持一个权威来源；没有要求不要迁移持久化方案或替换 key。

- 资格检查不等于扣减。业务真正成功时提交一次；失败、取消、权限拒绝、预览切换失败回滚预留。
- 并发操作串行扣减或使用原子预留/提交；同操作 ID 重复回调不再次扣减，剩余次数不为负。
- 明确一次业务操作包含哪些配置检查，避免改配置扣一次、正式操作又扣一次。
- 进程退出、异常与重试后处理遗留预留；若要求跨崩溃严格一次，必须有可恢复操作日志/幂等记录，单个内存锁不够。
- 恢复首页实时发布同一计数；已被对应会员权益覆盖的操作不扣免费体验次数。重置策略需明确版本/key 与一次性迁移范围，不能每次启动重置。

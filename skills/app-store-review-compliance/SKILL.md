---
name: app-store-review-compliance
description: 审阅 iOS 代码、IPA 扫描报告、Info.plist、资源、App Store Connect/fastlane 元数据、登录/IAP/订阅/UGC/小游戏/隐私实现、entitlements、私有 API/未公开接口使用是否存在 App Store Review 拒审风险。触发词包括 Apple 审核、App Store 合规、拒审风险、提审 preflight、Guideline、Spam/4.3、IAP/3.1.1、订阅/3.1.2、Apple ID 登录、UGC 内容安全、隐私清单、小游戏披露、第三方支付、赌博/抽奖、私有接口、Private API、审核规避、ASC 元数据。
---

# App Store Review Compliance

用于在 iOS 客户端项目中做 Apple 审核合规代码与 IPA 深度审计。目标不是保证过审，而是用代码和材料证据提前标出拒审风险、置信度和整改路径。双端通用合规定位与规则脚本扫描可配合 `../app-store-compliance/SKILL.md`；已拒审申诉恢复见 `../app-rejection-recovery/SKILL.md`。

## 核心原则

- Apple 官方《App 审核指南》是最高依据；高风险或“最新版”审计时先打开官方页面核对当前条款。
- 只把有证据的内容标为风险：文件路径、类名、方法名、资源名、Info.plist key、IPA 扫描项、App Store Connect 元数据或审核备注。
- 区分三类结论：`代码证据`、`扫描证据`、`待人工核对`。不要把关键词命中直接写成确定违规。
- 采用提审预检思路：先识别 app 类型，再组合通用、订阅/IAP、社交 UGC、游戏清单，并把 ASC/fastlane 元数据纳入审计。
- 对社交/直播/小游戏/付费功能采用更严标准，因为本项目历史拒审集中在登录同等性、敏感营销素材、IAP 沙盒、小游戏披露。
- 输出要可执行：每条风险必须包含条款、证据、影响、建议、验证方式。

## 必读参考

按任务范围读取：

- Apple 官方指南：`https://developer.apple.com/cn/app-store/review/guidelines/`
- 详细风险映射：[app-store-risk-map.md](references/app-store-risk-map.md)
- 扫描与代码搜索清单：[scan-playbook.md](references/scan-playbook.md)
- 提审预检规则整合：[preflight-rules.md](references/preflight-rules.md)

如果用户提供 IPA 扫描报告、历史拒审、App Store Connect 截图、审核备注、元数据文案或素材，必须优先读这些输入。

## 审计流程

### 1. 明确审计对象

先确认当前任务覆盖范围：

- `代码审计`：源码、Info.plist、资源、Pod/Framework、配置开关、登录/IAP/小游戏链路。
- `IPA 审计`：签名、PrivacyInfo.xcprivacy、URL Scheme、ATS、内嵌 SDK、字符串痕迹。
- `提审材料审计`：App Store Connect/fastlane 元数据、截图、审核备注、演示账号、IAP/订阅说明、小游戏说明、年龄分级。
- `拒审复盘`：按 Apple 原始拒审理由回溯到代码和材料证据。

缺少 App Store Connect 元数据或审核备注时，明确标为`待人工核对`，不要用源码替代材料结论。

社交/内容类 iOS 应用常见默认组合：`all_apps` + `social_ugc` + `subscription_iap`（如含小游戏再叠加 `games`；纯工具/订阅应用则按需裁剪）。如任务涉及 AI、VPN、金融、儿童等额外场景，再补充对应清单。

### 2. 先看高危链路

优先审计这些能直接导致拒审、深审或封号的链路：

1. 第三方支付或绕过 IAP：支付宝/微信支付 SDK、支付 URL Scheme、H5 支付、远程开关控制支付入口。
2. IAP 可审核性：沙盒验票、金币到账、商品说明、失败回调、审核环境后台服务。
3. Apple 登录同等性：第三方登录存在时，Apple 登录是否同级、同样显著、流程完整。
4. UGC 内容安全：直播、IM、动态、用户资料、头像、房间、评论、举报、拉黑、封禁、审核策略。
5. 小游戏/抽奖/概率玩法：SUD 游戏披露、icon/素材、游戏币进出、概率/规则、年龄分级、是否涉及真实货币赌博。
6. 隐私与权限：PrivacyInfo.xcprivacy、权限文案、数据最小化、第三方 SDK 数据披露。
7. 私有 API/未公开接口：非公共 framework、私有 selector、`performSelector`/`NSClassFromString`/`dlopen`/`dlsym` 动态调用系统私有符号。
8. ASC 元数据与提审材料：演示账号、审核备注、支持 URL、隐私政策、截图/预览视频、年龄分级、竞品词、Apple 商标、China storefront 特殊词。
9. Entitlements 与能力：签名 entitlements、Xcode capabilities、unused entitlement、受限授权、推送/iCloud/Sign in with Apple 是否与功能一致。
10. 审核规避：审核环境开关、隐藏功能、动态下发代码、JS Bridge + 本地服务器组合。

### 3. 搜索证据

先用 `rg` / `rg --files`，再读取具体文件。不要全仓库盲读。

优先搜索：

- 登录：`SignInWithApple|ASAuthorization|Apple ID|Login|third|facebook|google|wechat|weixin`
- 支付：`Alipay|alipay|AliPay|WechatPay|weixin|IAP|StoreKit|receipt|verify|recharge|coin|pay`
- 元数据：`metadata|fastlane|review_notes|description|keywords|privacyPolicy|supportUrl|eula|terms`
- 订阅：`subscribe|subscription|paywall|trial|restore|StoreKit|RevenueCat|Superwall|terms|privacy|eula`
- UGC：`report|举报|block|拉黑|ban|封禁|audit|moderation|filter|NSFW|头像|nickname`
- 游戏概率：`SUD|game|lottery|dice|spin|bet|pity|抽奖|下注|概率|game_coin`
- 隐私权限：`PrivacyInfo.xcprivacy|NSUserDefaults|UserDefaults|systemUptime|mach_absolute_time|statfs|NSCameraUsageDescription|NSPhotoLibrary|NSUserTrackingUsageDescription|IDFA`
- Entitlements：`*.entitlements|aps-environment|com.apple.developer.applesignin|icloud|healthkit`
- 私有 API：`NSClassFromString|performSelector|objc_getClass|sel_registerName|dlopen|dlsym|respondsToSelector|UIApplication.*openURL|prefs:root|App-Prefs`
- 审核开关：`review|audit|switch_config|remote_config|gray|sandbox|AppleReview|AppStore`
- 动态能力：`GCDWebServer|WKWebView|JSBridge|evaluateJavaScript|download|bundle|hotfix`

详见 [scan-playbook.md](references/scan-playbook.md)。

### 4. 判定等级

使用固定等级：

- `P0 致命`：高度可能被拒、深审、下架或账号风险，例如第三方支付绕过 IAP、私有 API、审核规避、真实货币赌博、严重隐私缺失。
- `P1 高危`：常见拒审点或历史已拒审点，例如 Apple 登录不同级、沙盒 IAP 不可用、小游戏未披露、敏感素材。
- `P2 中危`：需要补材料或改实现才能降低风险，例如类别不一致、规则说明不完整、UGC 处置链路不闭环。
- `P3 低危`：表达、文案、本地化、资源或信息一致性问题，通常不会单独拒审但会放大其他风险。

置信度使用：`高` / `中` / `低` / `待验证`。

### 5. 输出报告

报告必须先给结论，再列证据：

```markdown
## 审核合规结论

- 总体风险：P0/P1/P2/P3
- 最高风险条款：...
- 需要提审前阻断的问题：...
- 待人工核对材料：...
- 已使用输入：源码 / IPA 报告 / ASC 元数据 / fastlane 元数据 / 审核备注 / 历史拒审

## 风险明细

| 等级 | 条款 | 风险 | 证据 | 置信度 | 整改建议 | 验证方式 |
| --- | --- | --- | --- | --- | --- | --- |
| P0 | 3.1.1 | ... | `path:line` / 扫描项 | 高 | ... | ... |

## 历史拒审回归

| 历史问题 | 当前状态 | 证据 | 结论 |
| --- | --- | --- | --- |

## 提审材料清单

- [ ] App Store Connect 元数据或 fastlane metadata
- [ ] 演示账号/审核备注
- [ ] IAP 商品和沙盒到账说明
- [ ] 订阅页价格、周期、隐私政策、服务条款/EULA、恢复购买
- [ ] 小游戏流程、游戏币进出说明、demo 链接
- [ ] UGC 举报/封禁/联系信息说明
- [ ] 隐私政策、账号删除、PrivacyInfo.xcprivacy、权限用途、ATT/追踪说明
- [ ] entitlements/capabilities 使用说明
```

## 历史拒审必须回归

每次审计都要专门回归这些项目经验：

- Apple ID 登录样式：与其他第三方登录同级、显著、置顶或同等排序，流程可用。
- 敏感营销素材：宣传图、截图、菜单文案、房间/用户内容不能出现擦边、不良内容或误导性约玩表达。
- 沙盒 IAP：审核环境必须能验票并到账，不允许后台关闭沙盒验票。
- 小游戏披露：SUD/小游戏入口、icon、玩法、游戏币进出、审核备注和 demo 链接必须一致。
- ASC 元数据：截图/预览视频/关键词/年龄分级/审核备注必须和直播社交、付费、小游戏、UGC 实际能力一致。

## 禁止事项

- 不要建议通过远程开关、地区判断、审核账号判断隐藏功能。
- 不要把“移除扫描痕迹”当作整改；整改必须移除违规能力或补齐真实披露。
- 不要用“仅供娱乐”“内部功能”“测试入口”降低赌博、支付、隐私、UGC 风险等级。
- 不要承诺一定过审；只能给出基于当前证据的风险判断。

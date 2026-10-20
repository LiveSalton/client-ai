# 扫描与代码搜索清单

用于快速定位 App Store 审核风险。所有命中都需要回到源码、Info.plist、资源或 IPA 报告确认语义。

## 基础检查

```bash
rg --files | rg 'Info.plist|PrivacyInfo.xcprivacy|\.entitlements$|Podfile|\.framework|\.bundle'
rg -n "CFBundleURLSchemes|LSApplicationQueriesSchemes|LSApplicationCategoryType|NSAllowsArbitraryLoads" .
rg -n "PrivacyInfo\.xcprivacy|NSUserTrackingUsageDescription|NSCameraUsageDescription|NSMicrophoneUsageDescription|NSPhotoLibraryUsageDescription|NSLocation" .
```

核对：

- 主 App 是否有 `PrivacyInfo.xcprivacy`，不是只有三方 framework 有。
- `LSApplicationCategoryType` 是否与实际赛道一致。
- ATS 是否全局放开；如放开，是否有业务必要和域名例外替代方案。
- 权限用途文案是否真实、完整、本地化。

## ASC / fastlane 元数据

如已安装并配置 `asc`，可拉取标准元数据布局：

```bash
asc metadata pull --app "<APP_ID>" --version "<VERSION>" --dir ./metadata
```

没有 `asc` 时，不要自行安装；改用用户提供的 App Store Connect 截图、导出文案或 fastlane metadata。

```bash
rg -n "android|google play|samsung|galaxy store|huawei|appgallery|amazon appstore|windows store|microsoft store|apk|sideload" metadata fastlane .
rg -n "privacy|privacyPolicy|terms|eula|supportUrl|review|demo|account|subscription|IAP|in-app|game|lottery" metadata fastlane .
rg -n "ChatGPT|OpenAI|Gemini|Claude|AI generated|generative AI|人工智能|生成式" metadata fastlane .
```

核对：

- 演示账号、全功能演示模式、后台服务、非显性功能、IAP/订阅、小游戏入口是否在审核备注中说明。
- App 名称、描述、关键词、截图、预览视频、年龄分级、类别是否与直播社交、UGC、付费和小游戏实际功能一致。
- 截图和预览视频是否为真实 App 使用场景；预览视频不要用营销片、设备边框或非屏幕录制替代。
- 支持 URL、隐私政策 URL、订阅服务条款/EULA 是否完整。

## 登录同等性

```bash
rg -n "ASAuthorization|SignInWithApple|Apple ID|appleLogin|apple.*login|wechat|weixin|google|facebook|third.*login|Login" GlobalLive
rg -n "privaterelay\.appleid\.com|@privaterelay|email.*required|name.*required|profile.*required" GlobalLive
```

核对：

- 如果第三方/社交登录用于主账号，Apple 登录是否作为同等选项存在。
- Apple 登录按钮是否与其他登录按钮在视觉大小、位置、显著性上同级。
- Apple 登录是否被折叠、弱化、延迟展示或仅在某些地区出现。
- 不要在 Apple 登录后重复要求姓名/邮箱才能继续核心流程。
- 失败、取消、隐藏邮箱 relay、已有账号绑定是否可用。

## IAP 与第三方支付

```bash
rg -n "Alipay|AliPay|alipay|mobilegw\.alipay|WechatPay|WXPay|weixin.*pay|iap|IAP|StoreKit|SKPayment|receipt|verify|recharge|coin|diamond|gift|pay" .
rg -n "callAlipay|payBy|createOrder|verifyReceipt|sandbox|transaction|finishTransaction" GlobalLive
```

核对：

- 数字内容、金币、礼物、会员、直播权益是否全部走 IAP。
- 是否内嵌支付宝/微信支付 SDK、H5 收银台、第三方支付 URL Scheme。
- 审核环境是否启用沙盒验票，金币是否到账。
- 失败回调是否不会吞单；是否有补单或查询订单路径。
- 审核备注是否说明 IAP 路径和测试账号。

## 订阅、会员与 paywall

```bash
rg -n "subscribe|subscription|paywall|trial|free trial|restore|StoreKit|SKProduct|RevenueCat|Superwall|terms|privacy|eula|agreement|auto-renew" .
```

核对：

- 订阅购买页是否清晰展示订阅名称、周期、实际计费金额、续订规则、隐私政策、服务条款/EULA。
- 实际扣费金额是否比折算日/月价更显著；免费试用后价格不能被弱化。
- 是否提供恢复购买路径。
- 订阅权益是否为持续价值，且可在用户设备间恢复。
- App Store Connect 订阅元数据与 App 内 paywall 文案一致。

## UGC 与内容安全

```bash
rg -n "report|举报|block|拉黑|ban|封禁|audit|审核|moderation|filter|敏感|NSFW|avatar|nickname|room.*title|comment|moment|feed|IM|chat" GlobalLive
```

核对：

- 用户资料、头像、昵称、房间名、动态、评论、直播、IM 是否有过滤或审核。
- 是否有举报入口，入口是否足够近；举报后是否有处置链路。
- 是否能拉黑、禁言、封禁、移除内容。
- 是否公布客服或联系信息。
- 宣传素材、截图、示例内容是否也符合 1.1/1.2。
- 账号型社交 app 是否提供账号删除路径。

## 小游戏、抽奖、概率与博彩

```bash
rg -n "SUD|game|mini.*game|lottery|dice|spin|bet|pity|jackpot|casino|抽奖|开奖|下注|概率|保底|游戏币|game_coin|robot" GlobalLive
```

核对：

- 小游戏是否在 App Store Connect、审核备注、截图或 demo 中披露。
- icon、入口、玩法与审核备注是否一致。
- 游戏币如何进入、消耗、产出，是否与真实货币游戏相关。
- 抽奖/比赛规则是否在 App 中可见，是否声明 Apple 非赞助者。
- 是否存在可提现、可转让、真实货币下注或现金奖品。
- 机器人玩家是否对用户透明，是否诱导付费。
- 盲盒、抽卡、随机奖励、loot box 是否在购买前披露概率。

## Privacy Manifest 与 Required Reason API

```bash
find . -name "PrivacyInfo.xcprivacy" -print
rg -n "NSUserDefaults|standardUserDefaults|UserDefaults" .
rg -n "creationDate|modificationDate|contentModificationDate|attributesOfItemAtPath|stat\\(|lstat\\(|fstat\\(" .
rg -n "systemUptime|mach_absolute_time|ProcessInfo.*systemUptime" .
rg -n "volumeAvailableCapacity|volumeAvailableCapacityForImportantUsage|statfs|statvfs" .
rg -n "IDFA|ASIdentifierManager|ATTrackingManager|requestTrackingAuthorization|NSUserTrackingUsageDescription" .
```

核对：

- 主 App、extension、动态 framework 是否有必要的 `PrivacyInfo.xcprivacy`。
- 是否声明 tracking、tracking domains、收集数据类型、Required Reason APIs 和 reason codes。
- 第三方 SDK 的隐私清单不自动覆盖主 App 自己的代码使用。
- 涉及追踪时，ATT 文案和弹窗链路是否存在且不会阻断核心功能。

## Entitlements 与 capabilities

```bash
find . -name "*.entitlements" -print
rg -n "aps-environment|com.apple.developer.applesignin|com.apple.developer.icloud|com.apple.security|healthkit|keychain-access-groups|com.apple.developer.associated-domains" .
```

如已拿到构建产物：

```bash
codesign -d --entitlements :- /path/to/YourApp.app
```

核对：

- entitlement 是否与实际功能一致；未使用能力要移除或在审核备注解释。
- 受限 entitlement、temporary exception、系统扩展能力是否有 Apple 授权或充分业务理由。
- Sign in with Apple capability 与登录实现、审核备注一致。

## 私有 API / 未公开接口

```bash
rg -n "NSClassFromString|objc_getClass|sel_registerName|performSelector|respondsToSelector|methodForSelector|dlopen|dlsym|_UIApplication|LSApplicationWorkspace|MobileContainerManager|SpringBoard|BackBoard|prefs:root|App-Prefs|itms-services" .
rg -n "\"_[A-Za-z0-9_]+\"|@selector\\(_|NSSelectorFromString\\(@\"" GlobalLive
rg -n "class-dump|CaptainHook|substrate|fishhook|MSHook|Ivar|object_getIvar" .
```

核对：

- 动态调用目标是否为 Apple 私有类、私有 framework、私有 selector 或私有 URL Scheme。
- 是否通过字符串拼接、base64、加密字符串隐藏私有符号。
- 是否使用私有 entitlement、越狱路径、系统目录或非公开系统服务。
- 第三方 SDK 是否内嵌私有 API；必要时结合 IPA 符号表和 `strings` 结果审计。
- `performSelector` 用于项目内 selector 时通常可接受，但必须确认目标不是系统私有 API。

## 审核规避与动态能力

```bash
rg -n "review|audit|AppleReview|AppStore|switch_config|remote_config|gray|whitelist|blacklist|sandbox|GCDWebServer|JSBridge|evaluateJavaScript|download.*bundle|hotfix|patch" .
```

核对：

- 是否按审核账号、地区、IP、版本、沙盒环境隐藏功能。
- 远程开关是否能打开第三方支付、敏感内容、博彩、未披露小游戏。
- JSBridge、本地 WebServer、热更新是否能改变核心功能。
- 是否有审核专用文案、专用后台、专用功能屏蔽逻辑。

## 输出证据格式

每条证据建议写成：

```text
[代码证据] GlobalLive/.../GLAPIRechargeManager.m:123 命中 callAlipay，疑似第三方支付链路。
[扫描证据] IPA 报告显示 CFBundleURLSchemes 包含 com.xxx.AlipayVerify。
[待人工核对] 需要 App Store Connect 商品页截图确认小游戏是否披露。
```

结论格式：

```text
条款：3.1.1
等级：P0
置信度：高
结论：存在完整第三方支付能力，可能被判定绕过 IAP。
整改：移除 SDK、URL Scheme、调用链和远程开启能力；数字内容统一走 StoreKit/IAP。
验证：重新扫描 IPA，确认无支付 SDK/URL Scheme/支付网关字符串；沙盒 IAP 下单到账。
```

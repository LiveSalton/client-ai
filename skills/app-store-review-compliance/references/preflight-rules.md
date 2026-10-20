# App Store 提审预检规则整合

本文件整理提审前常用预检方法和规则分类，不替代 Apple 官方指南，也不覆盖 HiYa/Wefun 历史拒审清单。

## 使用方式

1. 先识别 app 类型，再加载对应清单。
2. 通用规则始终检查；HiYa/Wefun 默认叠加社交 UGC、订阅/IAP、游戏规则。
3. 尽量拉取 App Store Connect 元数据；没有 `asc` 时使用 fastlane metadata、截图导出或人工提供的 ASC 截图。
4. 报告按 `Rejection` / `Warning` / `Passed` 分类，但最终仍映射到本 skill 的 `P0-P3` 等级。
5. UI 截图、预览视频、订阅页价格显著性、Apple 登录视觉层级必须人工或截图核对，不能只靠代码关键词下结论。

## App 类型路由

| 清单 | 适用范围 | HiYa/Wefun 重点 |
| --- | --- | --- |
| `all_apps` | 每次提审通用检查 | App 完整性、元数据、演示账号、后台服务、IAP 可见可用、隐私政策、支持 URL |
| `social_ugc` | 社交、直播、IM、动态、用户资料 | 举报、拉黑、过滤、封禁、客服、账号删除、Apple 登录同等性、NSFW 控制 |
| `subscription_iap` | 金币、礼物、会员、订阅、数字内容 | IAP、沙盒到账、恢复购买、订阅页价格周期、服务条款/隐私政策、随机奖励概率 |
| `games` | SUD 小游戏、抽奖、概率玩法 | 游戏披露、icon/截图、年龄分级、游戏币进出、概率规则、禁止真实货币赌博 |

## ASC / fastlane 元数据

优先尝试：

```bash
asc metadata pull --app "<APP_ID>" --version "<VERSION>" --dir ./metadata
```

若本机没有 `asc` 或未登录，不要自行安装；改为要求用户提供导出的 ASC 元数据、fastlane metadata、审核备注、IAP/订阅商品截图和宣传图。

重点核对：

- App 名称、subtitle、description、keywords、What's New、support URL、privacy policy URL、copyright。
- 审核备注是否包含演示账号、非显性功能、IAP 路径、小游戏入口、外部硬件/服务、监管材料。
- 截图和预览视频是否展示真实 App 使用场景；预览视频不应是广告片、设备边框包装或非屏幕录制。
- 元数据不能出现 Android、Google Play、APK、Huawei AppGallery 等竞品平台词。
- 不误用 Apple 商标、Apple 设备图片或暗示 Apple 赞助。
- 中国区元数据要额外检查 AI/生成式能力相关敏感品牌词和合规声明。

## 规则分类

### Metadata

- 2.1：新提交或大版本缺少审核备注、测试凭证、录屏、外部服务/地区说明。
- 2.3：元数据、截图、年龄分级、类别、IAP/订阅/小游戏说明与 App 实际功能不一致。
- 2.3.1：包含竞品平台词或引导到其他商店。
- 2.3.4：预览视频不是 App 内录屏，或使用设备框/营销视频替代真实功能。
- 5.2.5：图标、截图、文案误用 Apple 商标或产品图。

### Subscription / IAP

- 3.1.1：数字内容必须通过 IAP；金币、礼物、会员、游戏币不可走第三方支付。
- 3.1.2：订阅购买页和元数据必须清晰展示标题、周期、实际计费金额、隐私政策、服务条款/EULA。
- 随机奖励、盲盒、抽卡、loot box 必须在购买前披露概率。
- 可恢复的购买必须提供恢复路径；购买的游戏内货币不应过期。

### Privacy

- 5.1.1：主 App 和相关 target 检查 `PrivacyInfo.xcprivacy`，并声明收集数据、追踪、tracking domains、Required Reason APIs。
- Required Reason API 重点：UserDefaults、文件时间戳、系统启动时间、磁盘空间。
- 账号型 app 必须提供账号删除路径；不应强制收集与核心功能无关的个人数据。
- 涉及跨 app/网站追踪必须有 ATT 文案和授权流程。

### Design

- 4.8 / Sign in with Apple：有第三方/社交登录时 Apple 登录必须同级，不应弱化、折叠或置底；Apple 登录后不应重复索要姓名/邮箱；隐藏邮箱 relay 要正常处理。
- 4.2：不能只是 WebView 包壳、模板化页面或缺少足够原生/独特功能。

### Entitlements

- 2.4.5(i)：检查 `.entitlements`、Xcode capabilities 和最终 app 签名 entitlements。
- 未使用的 push、iCloud、HealthKit、Sign in with Apple、App Groups、temporary exception 等能力要移除或在审核备注解释。
- 受限 entitlement 或临时例外会被重点追问，必须有真实功能证据。

## 自动修复边界

可建议自动修复：

- 明显竞品词、缺失 URL、元数据长度、拼写、本地化字段缺失。
- 缺少隐私政策/服务条款链接的占位补充方案。
- 未使用 capability 的移除建议。

必须人工确认：

- 截图、预览视频、宣传图是否敏感或误导。
- 订阅页价格是否足够显著。
- Apple 登录按钮视觉同级和真实流程。
- UGC 处置是否有真实后台响应。
- 小游戏、抽奖、概率玩法是否涉及监管或真实货币。

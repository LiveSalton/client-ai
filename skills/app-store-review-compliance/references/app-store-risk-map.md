# App Store 风险映射

本文件把 Apple 官方指南、Wefun 历史拒审和扫描报告经验压缩成审计索引。具体条款以 Apple 官方页面为准：`https://developer.apple.com/cn/app-store/review/guidelines/`。

完整条款中文速查见 [apple-guideline-index-cn.md](apple-guideline-index-cn.md)。本文件只保留 HiYa/Wefun 高相关风险映射。

## 官方条款索引

| 条款 | 审计关注点 | HiYa/Wefun 线索 |
| --- | --- | --- |
| 1.1 不良内容 | App、UGC、宣传图、截图、元数据是否包含色情擦边、攻击性、误导或低俗内容 | 直播间、房间标题、用户资料、菜单文案、宣传图 |
| 1.2 用户生成内容 | 过滤、举报、处置、封禁、联系信息是否完整；随机/匿名聊天、威胁、欺凌、NSFW 是否可控 | IM、动态、直播、公会/房间、头像昵称 |
| 1.5 开发者信息 | 支持 URL、联系信息、审核沟通渠道是否有效 | 客服入口、support URL、审核备注 |
| 2.1 App 完整性 | 崩溃、后台服务、演示账号、沙盒 IAP、隐藏功能是否可审核 | 金币不到账、审核备注缺少说明 |
| 2.3 准确的元数据 | 类别、截图、描述、关键词、年龄分级、IAP、小游戏说明与实际功能一致 | 社交直播却声明工具类、小游戏未披露、icon 异常 |
| 2.3.1 误导性元数据 | 不出现其他平台、竞品商店、APK/sideload 等不相关或误导表达 | metadata、fastlane、截图文案 |
| 2.3.4 预览材料 | 截图/预览视频展示真实 App 使用场景，视频应为 App 屏幕录制 | 宣传图、视频、素材包 |
| 2.3.7 服务选择 | 不在元数据中暗示 Apple 认可、担保或优先推荐 | Apple 品牌词、文案 |
| 2.3.8 元数据年龄分级 | 年龄分级、内容描述与 UGC、小游戏、随机奖励一致 | 直播、游戏、抽奖 |
| 2.3.10 事件和服务准确性 | 不夸大、误导或承诺无法交付的服务 | 约玩、陪伴、金币权益 |
| 2.4.5(i) Entitlements | App 仅使用所需权限、capabilities、entitlements；临时例外需合理说明 | `.entitlements`、签名 entitlements、push/iCloud/SIWA |
| 2.5.1 公共 API | 只能使用公共 API；不得调用私有 framework、私有 selector 或未公开系统能力 | `NSClassFromString`、`performSelector`、`dlopen`、`dlsym`、私有 URL Scheme |
| 2.5.2 软件要求 | 不允许下载/执行/解释代码改变 App 功能；本地服务器、JSBridge、热更新要重点核对 | GCDWebServer、JSBridge、动态资源 |
| 2.5.5 网络兼容 | IPv6-only 网络环境可用，不依赖硬编码 IPv4 | 直播、IM、支付、游戏服务 |
| 2.5.14 录制同意 | 录音、录屏、摄像头、屏幕分享必须获得用户同意并清楚展示 | 直播、语音房、RTC、录屏 |
| 3.1.1 App 内购买 | 数字内容、金币、礼物、会员等必须走 IAP；第三方支付不能绕过 | AlipaySDK、微信支付 scheme、H5 支付、充值管理器 |
| 3.1.2 订阅 | 订阅页和元数据必须展示标题、周期、实际计费金额、隐私政策、服务条款/EULA、恢复购买 | 会员、自动续订、paywall |
| 4.3 重复 App / Spam | 重复包、模板化、类别伪装、低差异化功能会被认为影响商店质量 | Bundle/名称/类别/功能与实际赛道不一致 |
| 4.8 登录服务 | 使用第三方/社交登录作为主账号时，需提供符合条件的同等登录选项 | Apple ID 登录样式、排序、可见性、完整流程 |
| 5.1 隐私 | 隐私政策、权限用途、数据最小化、第三方 SDK、Privacy Manifest | `PrivacyInfo.xcprivacy`、权限文案、IDFA/广告 SDK |
| 5.1.1(v) 账号删除 | 支持创建账号的 app 必须提供账号删除入口 | 设置页、账号安全、客服流程 |
| 5.1.2 追踪与 ATT | 跨 app/网站追踪需 ATT 授权，不得以核心功能为条件强迫同意 | 广告 SDK、IDFA、数据埋点 |
| 5.3 游戏、赌博和彩票 | 抽奖/竞赛规则、Apple 非赞助声明、真实货币游戏币、彩票许可 | SUD 小游戏、dice、lottery、spin、bet、pity |
| 5.6 开发者行为 | 欺骗、诱导购买、未交付内容、误导用户或 Apple | 机器人凑人、远程开关隐藏能力、虚假社交 |

## 提审预检规则补充

补充通用提审前检查面：

- 通用提审：App 已完整测试、后台服务可访问、演示账号/全功能演示模式有效、IAP 可发现可购买、非显性功能写入审核备注。
- 元数据：App 名称长度、描述/关键词/截图/What's New/年龄分级/类别准确；避免竞品平台词、Apple 商标误用、营销视频替代真实预览。
- 订阅：paywall 和 ASC 元数据同时展示标题、周期、实际计费金额、隐私政策、服务条款/EULA；恢复购买路径可用。
- 隐私：主 App 的 `PrivacyInfo.xcprivacy` 覆盖 Required Reason API；账号删除、数据最小化、ATT 流程完整。
- Entitlements：`.entitlements` 与最终签名能力一致，未使用或受限 entitlement 需要移除或提供审核解释。

## 项目历史拒审回归表

| 历史问题 | 审计动作 | 合规目标 |
| --- | --- | --- |
| Apple ID 登录样式拒审 | 检查登录页视觉层级、排序、按钮尺寸、触达路径和第三方登录同级关系 | Apple 登录不低于其他第三方登录可见性，流程可用 |
| 准则 1.1 不良内容，宣传图 1/2 敏感 | 审查 App Store 截图、宣传图、关键词、菜单文案、房间示例内容 | 不出现擦边、低俗、诱导约玩等表达；文案与功能一致 |
| 沙盒金币未到账 | 检查沙盒验票、服务端开关、订单回调、金币到账、失败补偿说明 | 审核环境 IAP 可完整购买、验票、到账 |
| 小游戏未披露 / icon 异常 | 检查 SUD/小游戏入口、资源 icon、审核备注、demo 链接、游戏币进出说明 | 审核员能理解玩法、入口、经济系统和年龄分级 |

## 扫描报告经验沉淀

来自 `Wefun_152937966599187660001ZrGC64fC.md` 的高风险模式：

- `AlipaySDK`、支付宝 URL Scheme、`callAlipay*`、支付宝网关、支付宝订单模型：按 3.1.1 最高优先级审计。
- `LSApplicationCategoryType = utilities` 但实际为社交/语音直播：按 2.3/4.3 审计类别伪装风险。
- 主 bundle 缺少 `PrivacyInfo.xcprivacy`：按 5.1 审计主 App 和第三方 SDK 隐私清单。
- `GCDWebServer` + `JSBridge`：按 2.5.2 和审核规避风险审计动态能力。
- `lottery`、`dice`、`spin`、`bet`、`pity`：按 5.3 审计赌博/抽奖/概率玩法和游戏币经济。
- `sudgame_convene_robot`：按 5.6 审计是否存在虚假社交或机器人诱导付费，需要 UI 透明披露。
- `switch_config`、多远程开关模型：结合支付、小游戏、敏感内容审计，判断是否可能隐藏审核不易发现的能力。
- ATS `NSAllowsArbitraryLoads = true`：按 5.1/安全基线审计，优先改为域名例外。
- 私有 API 动态调用：若存在 `NSClassFromString`、`objc_getClass`、`sel_registerName`、`performSelector`、`dlopen`、`dlsym`，必须结合参数字符串判断是否指向 Apple 私有类、私有 selector 或私有 framework。
- 订阅页缺少 ToS/Privacy Policy/恢复购买，或折算价格比实际扣费更显著：按 3.1.2 审计。
- `.entitlements` 中存在未使用 capabilities：按 2.4.5(i) 审计，必要时结合最终 app 的 `codesign` 输出。

## 常见误判提醒

- 命中 `lottery` 不等于赌博：需要看是否有付费入口、概率奖励、可变现奖品、游戏币进出。
- 命中 `weixin` 不等于微信支付：微信登录、分享合理，但若存在订单、支付回调、H5 收银台则升高风险。
- 命中远程开关不等于审核规避：只有与支付、博彩、敏感内容、隐藏入口组合时才升级。
- UGC 有举报按钮不等于合规：还要有过滤、响应、封禁、联系方式和实际处置链路。
- 第三方支付 SDK 即使入口隐藏，仍可能被 TI 通过符号、URL Scheme、抓包或 Hook 发现。
- 动态调用本身不一定违规；只有调用目标属于系统私有 API、私有 URL Scheme、私有 entitlement 或规避审核能力时才定为高危。
- 缺少 ASC 元数据时，不要把源码扫描当成元数据通过；只能标记为待人工核对。
- 有 `PrivacyInfo.xcprivacy` 不代表隐私合规；还要核对 Required Reason API、收集数据、tracking domains 和第三方 SDK。

## 提审备注建议

遇到非显性功能时，建议补充审核备注：

- IAP：商品用途、购买路径、沙盒账号、金币到账预期、异常处理。
- 订阅：订阅名称、周期、实际计费金额、恢复购买、隐私政策、服务条款/EULA。
- 小游戏：入口路径、玩法说明、游戏币获取与消耗、是否可提现、概率/规则、demo 视频或链接。
- UGC：举报路径、内容审核策略、封禁策略、客服联系信息。
- 权限：相机/麦克风/相册/定位/通知用途和拒绝后的替代路径。
- 登录：Apple 登录路径，第三方登录用途，账号删除路径。
- Entitlements：push、iCloud、Sign in with Apple、Associated Domains、App Groups 等能力的真实用途。

# iOS / iPad 真机交付与全量截屏视觉验收

涉及 iOS（iPhone + iPad）多端对齐、大屏适配或全量 UI 视觉验收时读取。本节沉淀通用工程方法与高频跨端缺陷清单，不绑定具体产品文案、色值或尺寸常量。

## 1. 真机安装与签名交付纪律

- **禁止用 Debug 包交付真机独立体验**：iOS 14+ 禁止 Debug（JIT）包在无调试器挂载时从桌面点开（启动即报 `Cannot create a FlutterEngine instance in debug mode` 并 `signal 11` 闪退）。交给用户真机上手必须编译 **Profile 或 Release（AOT）** 包，并核验产物中 `App.framework` 为 AOT 编译结果。
- **优先排查项目既有签名配置再报阻塞**：遇到 Xcode `No Accounts` 或缺描述文件时，先核对项目发布文档与配置目录（如 `docs/`、`fastlane/` 中的 App Store Connect API Key 配置），存在合法 `.p8` 凭据时直接使用 `xcodebuild -allowProvisioningUpdates -authenticationKeyPath -authenticationKeyID -authenticationKeyIssuerID` 自动签发描述文件；切勿打印私钥或敏感凭据内容。
- **Pods 部署目标冲突**：若子 Pod 的 `IPHONEOS_DEPLOYMENT_TARGET` 低于依赖模块触发 Swift 模块版本不匹配错误，在 `ios/Podfile` 的 `post_install` 中统一同步各 target 的 `IPHONEOS_DEPLOYMENT_TARGET`。
- **交付前校验启动存活**：安装后执行拉起并校验进程存活（如设备锁屏则如实记录待解锁验证），不把「安装成功」等同于「可正常打开」。

## 2. 全量实图验收流程（先拍图、再对照改）

不得仅凭静态代码审计向用户推销修复清单；涉及多页面 UI 验收必须先抓齐实图、按「一图一问题」对照根因，再逐项修改并重拍前后对比。

1. **三形态矩阵**：核心页面至少覆盖 **iPad 竖屏 + iPad 横屏**，并抽查 **Split View 窄分屏**与小屏 iPhone（键盘弹起边界）。
2. **零侵入自动抓图策略**：
   - 当宿主机无桌面辅助点击权限时，禁止绕过系统权限；在项目 Git 忽略的临时目录（如 `temp/`）编写只读驱动入口，直接复用项目真实主题、多语言、路由与页面组件，切换每页前清空顶层叠加弹窗并等待 `scheduleFrame` + `endOfFrame`，打印哨兵后由外层脚本调用 `xcrun simctl io <udid> screenshot` 抓拍。
   - 媒体类页面抓图前，先向模拟器写入真实样本图/视频（`simctl addmedia`）并授予相册权限（`simctl privacy grant photos`），确保拍到真实网格与缩略图，而非权限空白页。
   - `simctl io screenshot` 在横屏下输出的是逆时针旋转 90° 的原始帧，归档报告前统一旋正以便人工逐张核验。
3. **缺陷对照表**：每条缺陷必须关联「严重级别（P0/P1/P2）+ 实拍图文件名 + 肉眼现象 + 源码路径与行号 + 最小修复方案」，未拍到实图的页面明确标注验证边界。

## 3. iOS / iPad 高频视觉与交互缺陷检查清单

| 检查维度 | 高频缺陷模式 | 实图验收标准与修复原则 |
| --- | --- | --- |
| **屏幕方向与旋转** | 在 `runApp()` 首帧前读 `PlatformDispatcher.views.first?.physicalSize` 判定平板，冷启首帧前可能返回 `Size.zero` 导致 iPad 仍被锁死竖屏 | 必须实际发送横屏指令并用截图确认画面真的变为横屏；方向判断推迟到拿到非零窗口尺寸之后，或在 iPad 端交由 `Info.plist` 四方向配置控制 |
| **暗黑全局主题 + 浅色页面** | 根应用跑 `ThemeMode.dark` 但业务页/弹窗为浅色底，导致未覆写样式的 `TextButton`、`OutlinedButton`（尤其 **disabled 态**）呈现白字压白底隐形、`TextField` 呈现深灰输入框 | 逐个点开全部 `AlertDialog`、底表及禁用态按钮截屏核对；为浅色弹窗/页面提供统一浅色 `Theme` 或显式 `foregroundColor` / `disabledForegroundColor` / `inputDecorationTheme` |
| **宽屏背景与插画** | ① 背景光斑写死绝对像素坐标，横竖屏/分屏时相对内容乱跑；② 宽扁容器套 `BoxShape.circle` 在宽屏缩成底部中央小圆点；③ 多层背景随 `CupertinoPageTransitionsBuilder` 左右滑动；④ 右对齐 Banner 左侧无羽化产生硬切缝；⑤ 竖图背景在 iPad 横屏用 `BoxFit.cover` 放大 3×+ 发糊且裁掉主体人脸；⑥ `Main.storyboard` 底色与首页底色不一致导致冷启黑闪 | ① 背景光斑改用比例锚定（`Alignment` / 百分比宽高 + 椭圆渐变）；② 同容器只保留一层稳定背景；③ 拼接插画加左侧 `ShaderMask` 羽化；④ 大屏人像/插画采用 `contain` / 分栏安全构图留出主体；⑤ `Main.storyboard` 与首帧底色保持一致 |
| **iPad 宽度与布局均衡** | 列表页搜索栏、筛选条、底栏主按钮在宽屏全宽拉伸超 1000pt；或固定过窄 `maxWidth` 顶对齐造成大面积留白；未配置/无生物识别态出现死页 | 统一收敛搜索区、筛选区、底栏按钮与弹窗 `maxWidth`；相册与照片墙按容器宽度自适应列数；确保无生物识别等边缘态提供可执行兜底操作 |
| **iOS 图片与缩略图清晰度** | ① `PHImageManager` 同步循环先试 `.fastFormat` 拿到首个非空即返回，导致 `.highQualityFormat` 永不执行、全相册糊成马赛克；② 缩略图缓存仅校验 `max(w, h) >= minSide`，导致 16:9 缓存图在 1:1 网格被纵向拉糊；③ 选片器硬卡低像素上限 + `FilterQuality.low`；④ 矢量/高分屏下低分辨率位图二次叠加 `cacheWidth` 降采 | ① 直接请求 `.highQualityFormat`（或按尺寸质量达标后再返回）；② 正方形/封面缩略图按短边或覆盖目标框校验；③ 按 `cellWidth * dpr` 动态请求并配合 `FilterQuality.medium`；④ 核查实测素材像素与显示尺寸倍率，避免无意义的低 `cacheWidth` |
| **跨端缩放方案选型** | 为对齐手机和平板直接全仓套 `flutter_screenutil` 的 `.w/.h/.sp`，以手机宽度为基准在 iPad 上等比放大 2.7×–3.7× 导致字号间距失控 | 禁止无上限等比吹大平板 UI；先核查参考工程实际用法，优先用断点响应式布局 + `maxWidth` + 自适应列数 + 比例锚定背景统一多端观感 |

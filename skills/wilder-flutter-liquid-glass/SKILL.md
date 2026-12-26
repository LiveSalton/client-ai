---
name: wilder-flutter-liquid-glass
description: Use when a Flutter project needs USB Camera 同款液态玻璃 UI、Apple 风格胶囊、分段滑动选中、到位扫光、套餐 Border Beam、操作选项弹窗，或需要排查目标项提前闪光、控件发白、主题切换掉帧以及 60/90/120 Hz 真机 FPS 验收。
---

# Wilder · Flutter 液态玻璃

从一个控件的可观察行为开始复现。独立按钮在松手确认时回弹；互斥选项先移动唯一的选中层，到位才扫光；套餐仅在选中卡片的边缘流光。三者共享材质，各自拥有反馈时机。

## 上手

1. 在目标工程检索 `LiquidGlassActionCapsule`、`GlassRimHighlightPainter`、`LiquidGlassSelectionContainer`、`LiquidGlassSplashFactory` 和 `showAppBottomSheetSurface`。已有实现时对照下表校准；首次接入时按需取用随包 Dart 源码。先改一组可验收控件，再扩大范围。
2. 从主题读取强调色、文字色、金色、危险色和遮罩色。已有图标、文案、路由返回值、禁用条件和业务回调沿用目标工程。读取目标工程对构建、测试和设备操作的约束。
3. 按使用场景选择唯一的交互持有者。视觉、触控与不同用户状态的验证方法见 [实现手册](references/implementation.md)。

| 使用场景 | 入口 | 应看到的结果 |
| --- | --- | --- |
| 主 CTA、次动作、文本操作 | Material 按钮配 `materialStyle` 或独立 `LiquidGlassActionCapsule` | 一次激活、一次回弹，键盘焦点可见 |
| 设置主题、相册筛选、缩放预设 | `LiquidGlassSelectionContainer.options` 或容器 + `LiquidGlassSelectionItem` | 标签固定，胶囊沿行、列或网格移动；最终落点高光一次 |
| 会员套餐 | 容器 `borderBeam: true`，项目金色 | 立即跟随选中卡；减少动画时保留静态金边 |
| 操作面板、确认窗、实时参数面板 | `showAppBottomSheet`、`showAppBottomSheetSurface<T>`、`createAppSheetRoute<T>` | 同一张浮动卡展开、收回；长正文滚动，标题常驻 |
| 静态卡片和密集列表 | `LiquidGlassCard` 或复用主题令牌 | 单层边缘柔光，滚动期间无需逐卡采样背景 |

## 首次移植

- [胶囊、选中层、描边 Painter 与 Material 水波纹实现](assets/flutter/liquid_glass_selection_pill.dart) 只依赖 Flutter SDK。放入目标项目已有的共享 UI 目录，在主题统一接线。随包模板以 Flutter 3.44.1 静态校验；较旧 SDK 先检查 API 可用性。
- 需要操作面板时，再取 [弹层路由](assets/flutter/app_bottom_sheet.dart)、[尺寸约束](assets/flutter/app_popup_size.dart)、[画中画观察器](assets/flutter/app_pip_popup_observer.dart)，与胶囊文件放在同一目录。路由模板已将 USB Camera 业务主题映射到 Material 主题。观察器只在已接入系统画中画的工程注册。
- 控件调用、精确色值、物理参数、主题切换和模态行为见 [实现手册](references/implementation.md)。遇到双层白边、未到位就亮或动效拖慢视频时，逐项对照手册的故障表。
- 首页或密集卡片含复杂图标、表盘与持续水波时，先定位实际开销；将稳定图层与动态部分分开，按 [实现手册](references/implementation.md#静态图层与连续动效) 判断是否缓存，并验证图像资源与动画生命周期。
- 真机采样、实际呈现 FPS、UI / Raster P95、长帧比例和验收记录见 [性能验收](references/performance.md)。输出覆盖矩阵、原始记录位置、是否达标及未验证项。缺少设备或运行授权时，可交付源码与静态检查，将真机项保留待验收。

## 调用示例

“将编辑页的保存按钮和主题选择迁移为 USB Camera 同款液态玻璃。保留快捷键、RTL 和减少动画；在同一台 120 Hz 手机上前后对比，给出实际呈现 FPS 和到位后扫光的证据。”

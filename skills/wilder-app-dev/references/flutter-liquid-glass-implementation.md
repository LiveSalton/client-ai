# Flutter 液态玻璃实现手册

## 画一颗玻璃胶囊

从底到顶依次放柔光阴影、圆角裁剪、可选的局部背景模糊、半透明烟熏底、内容、顶部折射填充与单线高光。代码中的 `0xAARRGGBB` 首字节是透明度，尺寸单位是 Flutter 逻辑像素。

| 材质 | 填充，自左上向右下 | Rim 强度 |
| --- | --- | --- |
| 主操作 | 三个色标分别用 `Color.alphaBlend(accent.withValues(alpha: a), base)`。a 为 .34 / .22 / .14，base 为 D90E1A27 / CC0B1420 / C4091019 | .95 |
| 持续激活 | a 为 .46 / .32 / .22，base 为 E0102030 / D60C1826 / CC0A131E，位置 0 / .5 / 1 | 1 |
| 次操作 | CC1E2632 → BD151B24 → B310151D，位置 0 / .52 / 1 | .68 |
| 购买金色 | E7F0CC91 → E6E9C487 → DFDFB67A，配深色前景 | .95 |
| 弱操作 | 透明底，文字、焦点和禁用态由主题提供 | 0 |

主操作外晕取强调色 alpha .20，blur 16、spread −4、offset (0, 6)。选中胶囊同几何、alpha .16。圆角按钮 radius 999；常规按钮最小 48，紧凑并排按钮视觉高度 42，同排统一高度。触控目标可大于视觉外形；小屏、大字号、长译文和 RTL 下复查碰撞及布局偏移。深底使用高对比浅色文字。

`GlassRimHighlightPainter.paint` 先将圆角矩形内缩 .5，圆角上限取短边一半。顶部纵向柔光的白色 alpha 为 .11 × 强度、.03 × 强度、0，位置 0 / .34 / .58。接着沿同一矩形画 **1.0 逻辑像素** 连续 stroke，左上至右下四个色标为白 .42、accent .36、白 .07、白 .20，分别乘强度，位置 0 / .32 / .66 / 1。保留源 Painter 的上限裁切。Material 外壳的 side 取 none；双线通常来自外层 OutlinedButton 或第二个 BoxDecoration。

`useBackdropFilter` 默认 false。仅在焦点悬浮动作确需折射背后内容时，于 ClipRRect 内启用 sigmaX/Y = 12。长列表、网格、实时视频上成排的控件使用矢量渐变和 rim。语义色可以映射为产品强调色；几何、材质层次、动效时序分别校准。

## 静态图层与连续动效

首页或密集卡片发生 Raster 卡顿时，先按 [性能验收](flutter-liquid-glass-performance.md) 定位场景与阶段，再分别尝试并对照，保留收益明确且视觉通过的改动。

1. 将卡片的稳定底色、高光、细边和阴影组合为尽量简单的渐变与描边。在滚动或频繁变化的背景上，仅对确需真实折射的少数元素保留裁剪后的背景模糊；逐项对照动态背景、按压和禁用态，不能假定静态替代的观感等价。连续水波、表盘、可点击控件和语义行为保持原有要求。
2. 将复杂图标、表盘静态环及高光与运动水波分层；仅动态画笔监听动画，复用同一组波峰采样绘制液面和高光。测量确实昂贵且输入稳定时，用 `PictureRecorder` 记录后通过 `toImageSync` 按显示尺寸生成贴图；可先对照框架重绘边界，首次创建、旋转及数据变更的耗时也需测量。该 API 同步返回句柄，光栅化可异步完成，不保证消除首帧开销。
3. 缓存键覆盖图形 ID、绘制尺寸、有效像素密度、主题、颜色及进度等影响画面的输入。限制总字节或条目，热更、主题变更、缩放、内存压力和组件销毁时定义失效与释放；不要把不同逻辑尺寸但像素数相同的图形视为同一资源。缓存持有自己的 `ui.Image` 句柄，若由多个持有者管理则用 `clone()` 独立所有权，各自释放；图像仍被使用时不得复用已释放句柄。失败或后端不支持时回退普通绘制。不得假定绘制边界一定缓存为 GPU 贴图。
4. 动画控制器由表盘自身持有并释放。除前后台、路由覆盖、切换标签及减少动态效果外，监听实际滚动视口，在动效区域完全离屏或数据缺失时停播，可见后按现有动效语义恢复；部分可见须继续播放。移除滚动监听并销毁控制器。旋转、窗口尺寸和字体缩放改变布局时重新判断视口，避免在 `build` 持续重复挂载监听。
5. 用同设备、同数据和手势分别验证首次与重复进入、长时间滚动、离屏再返回、路由覆盖、主题 / 像素密度变化、低内存及减少动态效果。记录每个改动的 UI/Raster 分布、图片缓存内存与视觉取舍；无法采集时标为待验证，不据代码形状断言帧率改善。

### 浅色宿主使用深色卡面

固定烟熏卡面需要独立的前景主题。在浅色宿主中将局部 Theme 放在触发入口之上，通过 Builder 内的 context 打开弹窗，路由会捕获这层 Theme。深色容器内的分段选择也用同一 Theme；不要修改整页亮色主题。例中 existingAction 是已有的入口构建函数。

```dart
final base = Theme.of(context);
final scheme = ColorScheme.fromSeed(
  seedColor: base.colorScheme.primary,
  brightness: Brightness.dark,
);
final glassTheme = base.copyWith(
  colorScheme: scheme,
  textTheme: base.textTheme.apply(bodyColor: scheme.onSurface, displayColor: scheme.onSurface),
  iconTheme: base.iconTheme.copyWith(color: scheme.onSurface),
  iconButtonTheme: IconButtonThemeData(style: IconButton.styleFrom(foregroundColor: scheme.onSurface)),
);
return Theme(data: glassTheme, child: Builder(builder: existingAction));
```

卡片内正文与 Material 按钮若有显式前景也要单独核对。文字 / 图标在白底实景、黑底实景、禁用及系统高对比度下分别验收。

## 独立按钮与主题

复用 Material 时将 `LiquidGlassActionCapsule.materialStyle(tone)` 映射到 Filled/Elevated（primary）、Outlined（secondary）、Text/Icon（plain）。按钮主题提供前景、最小尺寸、文字样式；`ThemeData.splashFactory` 使用 `LiquidGlassSplashFactory`，减少动画时设为 `NoSplash.splashFactory`。购买按钮单独提供金色调和可读前景。已有 Material 按钮通过 backgroundBuilder 将 pressed/disabled 交给胶囊，键盘、语义和回调仍由按钮拥有。独立手势组件用于已有合适语义与焦点的场景。

- 按下缩至 X .968、Y .955。松开使用无边界控制器和弹簧 mass 1、stiffness 320、damping 16.5。速度拉伸 `clamp(v/48, −.045, .055)`，X 加拉伸，Y 减 .55 倍拉伸；最终尺度回 1。
- 独立按钮确认激活的初速 1.8，扫光 520 ms；取消回弹初速 .6。Material 路径回弹与墨水分工，确认后由 ink 负责 420 ms 扫光，淡出 220 ms。选择行禁用按下水波，保留 hover / focus。每个动作只有一个业务回调。
- 装饰层用 IgnorePointer。禁用态默认不透明度 .48，清理正在执行的动画；减少动态效果改为静态反馈。自定义交互须支持键盘激活、屏幕阅读器与触屏取消。

## 分段、主题与套餐

下面是一个可放入页面的完整二选一控件，导入随包共享文件与 `package:flutter/material.dart` 后即可使用。生产项目传入现有本地化标签与保存回调。

```dart
class GlassFilter extends StatelessWidget {
  const GlassFilter({
    super.key, required this.labels, required this.selected, required this.onSelect,
  });
  final List<String> labels;
  final int selected;
  final ValueChanged<int> onSelect;

  @override
  Widget build(BuildContext context) => LiquidGlassSelectionContainer.options(
    columns: 2,
    borderRadius: 999,
    choices: [
      for (var i = 0; i < labels.length; i++)
        (label: labels[i], selected: selected == i, action: () => onSelect(i)),
    ],
  );
}
```

1. 用一个 Stack 承载正常布局的选项与唯一选中层。每项有稳定 key，布局完成后以容器为 ancestor 将目标 RenderBox 转成局部 Rect。旋转、RTL、文字缩放、行宽或选项数变化时重新测量；首次直接落位。选中背景、勾选标记跟随同一个 Rect，触控区和相邻标签不随动画位移。
2. 选项输入使用 `LiquidGlassSelectionItem` 或 `.button`。按下时目标项不闪；业务选中值更新后从当前可见 Rect 重新瞄准。选中弹簧 mass 1、stiffness 260、damping 17.5。中心按 Rect.lerp 移动，速度系数 `clamp(abs(v)/5, 0, 1)`；拉伸量 `min(距离×.34, 30)×速度系数`，沿移动方向分配宽高，垂轴收缩 .16 倍。绘制尺寸下限 12。
3. 普通分段在 **当前弹簧真实完成** 时校验 mounted、目标索引、TickerMode 和减少动画状态，再触发 340 ms 对角扫光一次。快速 A→B→C 时停止旧扫光，从中途 Rect 移向 C。取消的 TickerFuture 不触发旧完成回调。使用定时器猜落点会导致提前闪光。若新目标与可见 Rect 四维偏差均小于 .5，取消旧弹簧并钉住最终 Rect；用 A→B 尚未移出 A 就点回 A 检查该分支。
4. 套餐使用 `borderBeam: true`。选中边缘立即转移到当前卡片，3600 ms 周期的 SweepGradient 仅绘制边缘；与落地扫光互斥。降动效显示静态金边。离屏停止 ticker，组件释放 controller、listener、notifier 和图层句柄。
5. 主题切换先更新局部选择，偏好写入沿用目标项目既有串行保存及失败恢复规则。缓存主题（键含配色及减少动画），全局仅应用一次。若全屏 Material 主题插值是重复成本，使用 `themeAnimationStyle: AnimationStyle.noAnimation`，让局部弹簧独自表现切换。高频帧通过 ValueNotifier / AnimatedBuilder(child:) 和 RepaintBoundary 限定在选中层。

## 操作选项弹层

使用随包 `showAppBottomSheet<T>` 或带自定义内容的 `showAppBottomSheetSurface<T>`。入口按钮的 RenderBox 已挂载、有尺寸时，取 `box.localToGlobal(Offset.zero) & box.size` 为 anchorRect；无锚点时从卡片底边中点的 44×44 起步。以 Navigator 窗口为几何基准，绘制时再转成本地坐标。打开 480 ms easeOutQuart，关闭 400 ms easeInOutCubic，减少动画时两个方向耗时均为零。

卡面半径 24、rim .72、渐变 F2151D28 → ED101620 → EB0C111A。卡片距左右 12，底部为安全区或键盘遮挡较大者加 12；普通最大高为窗口的 2/3。标题和关闭按钮固定，正文独立滚动。自定义购买、破坏性确认和编辑场景保留各自返回值、忙态与取消规则。需要与预览并排时使用 placement 定位同一张卡，允许透明遮罩观察内容。动效复用已布局的 RepaintBoundary，插值圆角裁剪与变换，避免每帧整张卡做离屏透明度合成。

Android 画中画需要平台宿主提供真实入窗、退出或取消信号。注册 AppPipPopupObserver 后在入窗时 setPreviewOnly(true)，退出、失败和宿主释放时恢复 false；保留同一视频视图，取景页隐藏操作、引导与装饰，短提示也受小窗状态约束。验证弹窗打开时按 Home、层叠弹窗及退场途中入窗。模板提供 Flutter 侧接口，平台权限、画中画时机与视频源接线由宿主实现。

## 故障对照

| 可见问题 | 优先排查 |
| --- | --- |
| 白边厚、像塑料 | Material side、叠加白渐变、底色透明度与文字对比 |
| 手指还按着目标就闪 | 选项误用普通 InkWell、父按钮 ink 或独立 onTapDown 扫光 |
| 滑动时其他文字跳、勾选先到 | 是否动画化布局尺寸，勾选是否脱离共享选中层 |
| 设置页比向导卡 | 是否逐帧重建 ThemeData、持久化阻塞、不可见路由仍在绘制 |
| 光扫出圆角或列表掉帧 | 裁剪范围、逐卡模糊、saveLayer、全屏重绘、无限动画 ticker |


## 更新模板时的依据

来源为 USB Camera 的 `lib/src/ui/core/widgets/`，以 `doc/project-theme.md` 和实际调用点交叉核对。此次胶囊文件的源 Git blob 为 `d855cfe19c99b5e948a530ec7c1bbffce768884f`，随包版本补了近距离立即反选时终止旧弹簧；弹层基于 `1522a9be78e3b5371fd220bb3c0fdae7c8ddd6b6`，只将业务主题依赖替换为 Material 色彩与本地导入。更新时先比对源差异，在独立 Flutter 包内分析模板和调用示例，再用相同设备条件验收。

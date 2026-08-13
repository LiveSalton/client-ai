# 22 - Flutter 到 Android Kotlin/XML 映射

## 何时读取

- 目标是把既有 Flutter 页面迁移为 Android Kotlin/XML 时读取。
- UI Blueprint 已建立、准备填写 `android_target` 和 `conversion_rule` 时读取。
- Flutter 与 Android 截图存在位置、字体、图片裁切或系统栏差异时重读。

## 必须产出

- Flutter 源码位置和 Widget/Render 语义
- Flutter 参数到 Android XML/Kotlin/resource 的逐字段映射
- 无法直接映射的渲染差异
- Android 运行截图与 Flutter 基准截图的逐元素差异

## 数值与单位规则

本项目采用直接数值替代，不做设计宽度或设备宽度比例换算：

| Flutter | Android |
| --- | --- |
| `N.w`、普通布局逻辑像素 | `Ndp` |
| `N.r`、圆角或图标逻辑像素 | `Ndp` |
| `N.sp`、文字字号 | `Nsp` |
| `EdgeInsets`、`SizedBox`、`Positioned`、圆角、边框、阴影偏移中的数值 | 保持相同数字并使用 `dp` |
| 颜色 ARGB / opacity | 保持精确色值和 alpha，落入语义 color resource |

- 禁止加入 `screenWidth / designWidth`、`density` 或其他额外缩放公式。
- Flutter 参数没有 `.w` / `.r` / `.sp` 但语义属于布局逻辑像素时，仍按同数值 `dp` 处理。
- 单位直接替代不代表渲染必然一致；字体度量、系统栏、阴影和图片透明区仍须运行截图校准。

## 结构映射

| Flutter | Android 优先映射 | 必须核对 |
| --- | --- | --- |
| `Scaffold` / 页面根容器 | Activity/Fragment 根 `ConstraintLayout` | 系统栏、背景、IME 行为 |
| `SafeArea` | WindowInsets 或明确安全区约束 | top/bottom inset 是否重复计算 |
| `Column` / `Row` | `LinearLayout` 或 Constraint chain | orientation、main/cross alignment、gap |
| `Stack` / `Positioned` | `ConstraintLayout`；确需层叠时 `FrameLayout` | anchors、z-index、clip |
| `Spacer` / `Expanded` | match constraints、chain、weight | 剩余空间分配比例 |
| `Padding` / `Margin` | XML padding / layout_margin | 四个方向分别记录 |
| `Container` / `DecoratedBox` | shape drawable、background resource、ViewGroup | fill、border、radius、shadow |
| `InkWell` / `GestureDetector` | clickable/focusable View + ripple/selector | 点击区域、pressed 状态、语义 |
| `ListView` / `GridView` | RecyclerView | item 尺寸、间距、滚动、空态 |

## 文本映射

| Flutter `TextStyle` | Android | 规则 |
| --- | --- | --- |
| `fontFamily` | font resource / `fontFamily` | 必须确认实际字体文件或系统字体 |
| `fontSize: N.sp` | `textSize=Nsp` | 数字不缩放 |
| `FontWeight.w400/w500/w600/w700` | 对应 font weight/font resource | 禁止只用 `bold` 猜测 500/600 |
| `height` | 明确 line height 或 line spacing | 记录源公式、目标值和运行 baseline |
| `letterSpacing` | Android letterSpacing | 注意 Android 单位语义，必须记录换算结果 |
| `textAlign` | gravity / textAlignment | 水平和垂直分别记录 |
| `maxLines/overflow` | maxLines + ellipsize | 必须明确 soft wrap 和截断状态 |

必须单独记录 `includeFontPadding`、文本 baseline、实际 glyph bounds。字体参数齐全但 baseline 超差时，仍判定为未通过。

## 图片与图标映射

| Flutter | Android |
| --- | --- |
| `BoxFit.contain` | `FIT_CENTER` |
| `BoxFit.cover` | `CENTER_CROP` |
| `BoxFit.fill` | `FIT_XY` |
| `BoxFit.none` | `CENTER` 或明确 matrix |
| `Alignment` | `scaleType`、gravity 或 image matrix |
| `color/colorBlendMode` | tint + tintMode |

- 图片必须同时记录文件原始尺寸和 alpha bbox；ImageView bounds 相同但可见像素 bounds 不同仍是失败。
- Vector/SVG 必须记录 viewport、path bounds、fill、stroke 和 stroke width。
- 网络图必须记录 placeholder、error、crop 和缓存后的实际资源，不以加载失败截图验收布局。

## 表面与阴影映射

- Flutter `BorderRadius` 四角分别映射到 shape drawable，不能只记录一个平均圆角。
- Flutter border 必须逐项记录 width、color、opacity 和 style。
- Flutter `BoxShadow` 与 Android elevation 不是等价映射；先记录 color、opacity、offset、blur、spread，再决定 drawable、elevation 或定制背景。
- 使用 elevation 时必须把实际运行阴影作为 `runtime_value`，不能以 elevation 数值相同视为通过。

## 状态映射

- 默认、pressed、selected、checked、disabled、focused、loading、error 必须逐状态映射。
- Flutter 状态不存在时写 `not_applicable`；存在但当前截图未覆盖时写 `unknown`，并列入待截图状态。
- 状态 selector、ripple、动画时长和 easing 必须进入对应元素的状态参数，不得只记录默认静态外观。

## 实现边界

- Android 页面继续使用 Kotlin、XML、Fragment/Activity、ViewBinding 和现有 Clean MVVM 基座。
- 优先映射到项目已有 token、drawable、style 和组件；无法等价时才增加最小语义资源。
- 禁止因为迁移方便引入 Compose、跨端 UI 框架、依赖注入或第二套路由。
- 禁止把 Flutter Widget 树逐节点机械翻译成无业务意义的 Android View 层级；应保留视觉和交互语义，减少无用容器。

## 映射完成检查

- [ ] 每个可见 Flutter 元素都有稳定 `element_id`。
- [ ] 每个元素的 Flutter 源码、Android 目标节点和资源目标明确。
- [ ] `.w → dp`、`.r → dp`、`.sp → sp` 使用相同数字，没有额外比例换算。
- [ ] 文本 baseline、图片 alpha bbox、系统栏和阴影已单独处理。
- [ ] 所有可见状态已映射，未覆盖状态明确标记 `unknown`。
- [ ] Android 运行截图已写回 `runtime_value`，未用静态 XML 代替运行证据。

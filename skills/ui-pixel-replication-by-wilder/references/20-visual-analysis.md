# 20 - 视觉语义分析

## 何时读取

- 看到截图、参考图、Figma 画面、局部裁切图时读取。
- 需要做像素级判断、元素分割或图标候选提取时读取。

## 必须产出

- 场景理解
- 区域划分
- 统一 UI Blueprint
- 图标候选
- 布局关系
- 像素参数
- 低置信度项
- 可交给 `25-ascii-confidence.md` 的元素 ID 表

## UI Blueprint 契约

UI Blueprint 是视觉分析、ASCII、规格、实现和审查共同使用的唯一结构化事实。ASCII 和 UI -> Code 映射都从 Blueprint 派生，不再各自维护一套元素定义。

### 页面字段

| 字段 | 要求 |
| --- | --- |
| blueprint_version | Blueprint 契约版本 |
| viewport | 画布宽高、方向和缩放信息 |
| source | Figma / CSS / screenshot / user，并保留来源依据 |
| regions | 页面区域及其层级关系 |
| elements | 页面全部可见元素 |

### 元素字段

| 字段 | 要求 |
| --- | --- |
| element_id | 稳定、可追踪、不可随意改名 |
| region_id | 归属区域 |
| parent_id | 父元素 ID；根元素为空 |
| type | 容器、文本、按钮、图标、图片、分割线、遮罩等 |
| bounds | 坐标和尺寸 |
| layout | 对齐、约束、间距、层叠和滚动关系 |
| style | 颜色、圆角、边框、阴影、透明度和字体 |
| content | 文案、图片、图标或动态内容来源 |
| states | 默认、选中、禁用、加载、空态等可见状态 |
| code_target | 对应的既有组件、布局节点、资源或待实现 owner |
| source | 当前值的事实来源；推断值必须明确标记 |
| confidence | high / medium / low，并说明依据 |

## 参数完整性规则

UI Blueprint 不允许用一个笼统的 `style` 或 `layout` 描述代替具体参数。每个元素必须先填写“通用必填参数”，再按类型填写对应的“类型必填参数”。

- 有事实值时写具体值和单位。
- 无法从当前输入确认时写 `unknown`，同时给出原因、影响和下一步取证动作。
- 参数与该元素无关时写 `not_applicable`。
- 禁止留空、静默省略或使用“默认”“同上”“类似设计稿”代替具体值。
- `source_value`、`target_value`、`runtime_value` 分开记录；不能把设计值、实现值和运行结果混为一个值。
- 每个非 `not_applicable` 参数都必须有 `source` 和字段级 `confidence`。

### 通用必填参数

| 参数组 | 必填参数 |
| --- | --- |
| identity | `element_id`、`region_id`、`parent_id`、`type`、`semantic_role` |
| coordinate | `viewport`、`coordinate_space`、`safe_insets`、`density_or_scale` |
| bounds | `x`、`y`、`width`、`height`、`min_width`、`max_width`、`min_height`、`max_height` |
| layout | `anchors_or_constraints`、`alignment`、`gravity`、`z_index`、`overlap`、`scroll_behavior` |
| spacing | `margin_left`、`margin_top`、`margin_right`、`margin_bottom`、`padding_left`、`padding_top`、`padding_right`、`padding_bottom`、`gap` |
| visibility | `visible_when`、`gone_when`、`clip_behavior` |
| content | `content_source`、`dynamic_or_static`、`localization_key` |
| mapping | `flutter_source`、`android_target`、`resource_target`、`conversion_rule` |
| evidence | `source`、`source_location`、`confidence`、`unknown_reason`、`next_action` |
| acceptance | `target_value`、`runtime_value`、`tolerance`、`verification_state` |

### 文本类型必填参数

| 参数组 | 必填参数 |
| --- | --- |
| font | `font_family`、`font_size`、`font_weight`、`font_style` |
| metrics | `line_height`、`letter_spacing`、`baseline`、`include_font_padding` |
| paint | `text_color`、`text_opacity`、`decoration`、`decoration_color` |
| paragraph | `text_align`、`vertical_align`、`max_lines`、`min_lines`、`overflow_or_ellipsize`、`soft_wrap`、`text_direction` |

### 容器与表面类型必填参数

| 参数组 | 必填参数 |
| --- | --- |
| fill | `background_color_or_asset`、`background_opacity`、`blend_mode` |
| corners | `radius_top_left`、`radius_top_right`、`radius_bottom_right`、`radius_bottom_left` |
| border | `border_width`、`border_color`、`border_opacity`、`border_style` |
| shadow | `shadow_color`、`shadow_opacity`、`offset_x`、`offset_y`、`blur_radius`、`spread_radius`、`elevation` |

### 图片类型必填参数

| 参数组 | 必填参数 |
| --- | --- |
| asset | `asset_path_or_url`、`intrinsic_width`、`intrinsic_height`、`format` |
| visible pixels | `alpha_bbox_x`、`alpha_bbox_y`、`alpha_bbox_width`、`alpha_bbox_height` |
| rendering | `rendered_width`、`rendered_height`、`fit_or_scale_type`、`image_alignment`、`crop_rect`、`tint`、`opacity`、`filter_quality` |
| fallback | `placeholder`、`error_asset`、`loading_state` |

### 图标类型必填参数

| 参数组 | 必填参数 |
| --- | --- |
| source | `asset_or_vector`、`viewport_width`、`viewport_height`、`path_or_symbol` |
| geometry | `icon_width`、`icon_height`、`container_width`、`container_height` |
| paint | `fill_color`、`stroke_color`、`stroke_width`、`tint`、`opacity` |
| background | `background_color`、`background_shape`、`background_radius` |

### 交互控件类型必填参数

| 参数组 | 必填参数 |
| --- | --- |
| interaction | `hit_width`、`hit_height`、`click_action`、`long_press_action`、`focusable`、`accessibility_label` |
| states | `default`、`pressed`、`selected`、`checked`、`disabled`、`focused`、`loading`、`error` |
| feedback | `ripple_or_highlight`、`haptic`、`state_transition` |

### 列表与网格类型必填参数

| 参数组 | 必填参数 |
| --- | --- |
| structure | `scroll_axis`、`reverse`、`column_count`、`item_width`、`item_height`、`item_spacing`、`line_spacing` |
| viewport | `content_padding`、`clip_behavior`、`overscroll_behavior`、`divider` |
| states | `loading_view`、`empty_view`、`error_view`、`pagination_indicator` |

### 输入控件类型必填参数

| 参数组 | 必填参数 |
| --- | --- |
| text input | `hint`、`input_text_style`、`cursor_color`、`cursor_width`、`selection_color`、`keyboard_type`、`ime_action` |
| decoration | `content_padding`、`background`、`border_default`、`border_focused`、`border_error`、`prefix`、`suffix` |
| behavior | `single_line`、`max_length`、`obscure_text`、`enabled`、`read_only`、`error_message` |

### 页面与系统区域必填参数

| 参数组 | 必填参数 |
| --- | --- |
| system bars | `draw_behind_status_bar`、`status_bar_color`、`status_bar_icon_brightness`、`draw_behind_navigation_bar`、`navigation_bar_color` |
| insets | `safe_area_top`、`safe_area_bottom`、`ime_resize_behavior`、`ime_padding_behavior` |
| background | `page_background`、`background_fit`、`background_alignment`、`background_crop` |

### 类型组合规则

- 按钮通常同时应用：通用 + 容器 + 文本或图标 + 交互控件。
- 图文卡片通常同时应用：通用 + 容器 + 图片 + 文本；子元素分别保留独立 `element_id`。
- 输入框同时应用：通用 + 容器 + 文本 + 输入控件 + 交互控件。
- `not_applicable` 只表示字段确实无关，不能用于逃避缺失参数。
- 任一可见元素存在未说明的空字段，UI Blueprint 完整性检查直接判定为 `blocked`。

## SOP

1. 先写画布尺寸、输入来源和主任务。
2. 按首屏、导航、主内容、列表、弹层等区域划分 `region_id`。
3. 建立 UI Blueprint，为每个可见元素分配稳定 `element_id` 和 `parent_id`。
4. 为每个元素填写通用必填参数，并按类型补全对应参数表；所有字段写具体值、`unknown` 或 `not_applicable`。
5. 把图标、图片、头像、状态徽标单独列入候选表。
6. 把缺失、遮挡、模糊、冲突的部分列入 low confidence。
7. 交给 `25-ascii-confidence.md`，从同一 UI Blueprint 生成 ASCII 证据和门禁结果。

## 失败判定

- 只写“整体很像”但没有完整 UI Blueprint，失败。
- 漏掉可见元素且没有标 `unknown-*`，失败。
- 元素 ID 在 Blueprint、ASCII、规格或实现映射中不一致，失败。
- 把推断值写成事实，失败。
- 按元素类型遗漏必填参数，或使用“默认”“同上”绕过参数填写，失败。
- 未给 low confidence 下一步动作，失败。

## 输出顺序

1. 场景与主任务
2. 区域划分
3. UI Blueprint
4. 图标候选
5. 布局与层级
6. 像素样式
7. 低置信度和待确认项
8. 交给 ASCII / 置信度门禁的输入摘要

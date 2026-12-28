# Android FPS / 掉帧排查命令、帧拆解与高频列表优化模式参考

## 一、ADB 帧率与 Trace 采集口径

### 1. 前置控制（保证前后对比可信）
- **同一台真机、同签名覆盖安装、同账号与数据量、相近电池温度**（每段前后记录 `adb shell dumpsys battery | grep temperature`，避免热降频污染数据）。
- **拆分场景独立测**：短停留列表页必须把「打开首屏」和「定长定速滑动」拆开统计；首屏通常由 1 帧极慢帧（>100 ms）主导，滑动看持续帧预算（16.67 ms @ 60 Hz）与 P95。
- **固定手势与等待窗口**：点击和滑动使用脚本化 `input tap` / `input swipe` 与固定 `sleep`，避免人工手速差异。
- **`gfxinfo` 与 `atrace` 分开跑**：`atrace` 开启时会增加少量方法记录开销，用于归因拆解；净帧耗时与超预算率以无 `atrace` 的 5 轮 `gfxinfo framestats` 为准。

### 2. `dumpsys gfxinfo framestats` 采集与指标口径
```bash
PKG="<app_package_name>"
adb shell dumpsys gfxinfo "$PKG" reset >/dev/null
# 触发单段操作（进页或滑动）并等待完成
adb shell dumpsys gfxinfo "$PKG" framestats > "$OUT_DIR/round1.gfx"
```

关键口径（已内置于 `scripts/analyze_jank.py`）：
- **只看目标 Window**：按 `Window: .../<ActivityName>` 过滤，排除上一页退场或系统窗口的帧。
- **帧耗时定义**：`FrameCompleted (col 13) - IntendedVsync (col 1)`，单位纳秒转毫秒。
- **区分常规帧与标记帧**：`Flags (col 0) == 0` 为常规已完成帧；`Flags != 0`（如首帧窗口切换标记帧）单独列出，不与常规帧混算，同时保留含标记帧总统计便于复算。
- **至少 5 轮取中位数**：重点对比 `5 轮最长帧中位数`、`P95 中位数`、`>帧预算 / 有效帧`、`>50 ms` 与 `>100 ms` 严重卡顿帧数。

### 3. `atrace` 主线程逐帧拆解
```bash
PKG="<app_package_name>"
adb shell "atrace --async_start -b 4096 -a $PKG gfx view res >/dev/null; <trigger_op>; sleep 2.5; atrace --async_stop -b 4096 -a $PKG gfx view res" > "$OUT_DIR/round1.trace"
```

用 `scripts/analyze_jank.py --trace` 解析后，按以下顺序定位根因：
1. **看大阶段占比**：`measure`、`layout`、`draw` 谁占大头？
   - `layout` 占 80%+ → 通常是 `RecyclerView` 在 `layout` 内集中触发了 `RV CreateView` / `RV OnBindView`。
   - `measure` 占大头 → 通常是多层 `ConstraintLayout` / `LinearLayout` weight 嵌套重复测量。
   - `draw` / GPU 占大头 → 通常是过度绘制、高频 `invalidate` 动画、`saveLayer`/模糊或大图解码。
2. **拆 `RV CreateView` vs `RV OnBindView`**：
   - `RV CreateView` 慢 → 查行布局与子自定义 View 内部二次 `inflate`、`AssetManager::OpenXmlAsset` 与重型容器构造。
   - `RV OnBindView` 慢 → 检查是否存在 `inflate` 子事件（**`ViewStub.inflate()` 在绑定时才触发**）以及未带 trace 标签的业务耗时（如对象分配、图片请求、字体/颜色解析、时间计算）。
3. **检查三处“空白间隙”与异常资源调用**：
   - **首个 `OnBindView` 之前的间隙**：排查 `notifyDataSetChanged()` 触发的 `onViewRecycled` 监听、资源 `release()` 重复调用及 Glide `clear()` 副作用；
   - **相邻 `OnBindView` 之间的间隙**：排查单行 `measure`/`layout` 波动（如子视图在两次回包间 `VISIBLE ↔ GONE` 切换）；
   - **非 `inflate`/非绑定路径的 `.webp`/`.png` 或 `ResourcesManager#getResources`**：高度怀疑占位图在主线程同步解码，立即下钻 Step A2.5。
4. **检查第一帧与预热帧**：逐帧列出 `>12 ms` 或包含 `CreateView`/`BindView` 的所有 `Choreographer#doFrame`，确认优化没有把尖峰转移到相邻帧。

### 4. ART 方法级 `--streaming` Trace 采集与解读
当 `atrace` 出现未解释 `self` 耗时或异常资源调用时，用 ART 方法级 Trace 抓出精确 Java/Kotlin 调用链（需 Debug 或 `profileable` 包）：

```bash
PKG="<app_package_name>"
adb shell am profile start --streaming "$PKG" /data/local/tmp/prof.trace
sleep 0.2
# 执行触发动作（如下拉刷新或打开列表）并等待回包完成
adb shell am profile stop "$PKG"
adb pull /data/local/tmp/prof.trace "$OUT_DIR/prof.trace"
adb shell rm -f /data/local/tmp/prof.trace
python3 <this-skill>/scripts/analyze_jank.py --art-trace "$OUT_DIR/prof.trace" \
  --watch-method getPlaceholderDrawable
```

关键防踩坑：
- **必须加 `--streaming`**：部分 Android 版本省略该参数会直接得到 `0 B` 空文件。
- **不以绝对毫秒判快慢**：方法插桩自带放大开销，它只用来实锤 **谁调了谁、调了几次**；净帧耗时与掉帧率仍以无 Trace 的 5 轮 `gfxinfo framestats` 为准。
- **及时清理手机端残留**：拉取后立即 `rm -f /data/local/tmp/prof.trace`。

---

## 二、Android 列表与页面七大高发掉帧 / 闪烁模式

| 模式 | `atrace` / ART Trace / 代码典型特征 | 最小根治手段与防踩坑 |
| --- | --- | --- |
| **1. 高频 `ViewStub` 伪懒加载** | `RV OnBindView` 耗时反而高于 `RV CreateView`，且其内部出现大量 `inflate` 与 `OpenXmlAsset` | 按实际出现率分层：**几乎每行都显示的槽位直接内联或随行预建**，只有低频稀有标签才按需懒建；避免把 XML 解析成本拖到首屏数据到达后的 `onBind` |
| **2. 小徽章/小标签滥用 `ConstraintLayout` + XML `inflate` + 重型自定义 View** | 仅展示底图+数字或图标+文字的小控件，在 `atrace` 里反复出现 `ConstraintLayout`、ViewBinding `inflate`、重型圆角 `TextView` 或字体加载 | 改为纯代码构造的轻量 `FrameLayout`/`LinearLayout` + 普通 `TextView`；自定义字体（`ResourcesCompat.getFont`）进程级缓存一次；**防踩坑**：改动公共组件时必须校验所有调用方的 `wrap_content` 测量、RTL 镜像与外部 `findViewById` 依赖 |
| **3. 首屏数据到达同帧集中建行** | 网络回包后单帧 `layout` 里连续触发 `8~12` 次 `RV CreateView`，单帧突破 100~250 ms | 利用首屏网络请求在途空档，通过 `Choreographer.FrameCallback` 按帧小批量（如每帧 2 个）调用 `adapter.createViewHolder(rv, viewType)` 预填 `RecyclerView.RecycledViewPool`（调大 `setMaxRecycledViews`）；**防踩坑**：必须通过 `rv.post { ... }` **避开 Activity 首帧绘制**，并在回包、失败、`onDestroy` 时立即 `removeFrameCallback` 防撞帧与泄漏 |
| **4. `onBindViewHolder` 隐性开销与次帧重排** | `bind` 自身无 `inflate` 却仍耗 `4~6 ms/行`，或首屏紧跟一帧 20~30 ms 无绑定慢帧 | 去掉 `bind` 里无意义的 `view.post { visibility = VISIBLE }`（会触发次帧二次 layout）；`Calendar.getInstance()` 改 `ThreadLocal<Calendar>`；缓存背景/图标/颜色/置灰状态避免每行重复创建 `ColorMatrixColorFilter` 或 `LinearGradient`；**防踩坑**：View 复用切回普通态时记得清除旧 `paint.shader` 与 `colorFilter` |
| **5. 单行状态更新触发全表刷新** | 点关注/点赞/勾选时调用 `adapter.notifyDataSetChanged()`，导致整屏 ViewHolder 重新绑标签与图片 | 定位条目索引后改用 `notifyItemChanged(index + headViewCount)`（必要时带 payload 局部更新按钮态） |
| **6. 图片托管层回收时“撕图 + 白解码占位图 + 延后贴图”** | 下拉刷新/回收整屏闪烁；`atrace` 首个 `OnBindView` 前出现 `ResourcesManager#getResources` 或 `.webp` 解码；ART Trace 命中 `onViewRecycled` → `release()`（甚至重复调用）→ `RequestManager.clear()` → `SingleRequest.clear()` → `getPlaceholderDrawable()` | 先对比无托管直连 Glide 的同类型列表页确认差异；根治从底座下手：① 静态图与动画生命周期分离，回收时只停动画不清已有静态图，也不在 `isCleared` 分支触发无意义的 Glide `clear()` 占位图解码；② 消除重复 `release()`；③ 评估去掉对同步内存缓存命中的统一 `Handler.post` 延后交付（保留回调内重绑竞态守卫）；④ 默认占位图改轻量 Shape/PNG 或复用缓存 `Drawable` |
| **7. 两段请求 / 生命周期驱动多次整表刷新 + 无效 `null` 图片请求** | 一次下拉刷新出现 **2 个 >50 ms 慢帧**（主列表回包先清空附属字段刷一遍，补充标签回包再刷第二遍且耗时成倍放大）；`onResume`/`onHiddenChanged` 借 `notifyDataSetChanged()` 补报曝光；Logcat 大量 `Received null model` | 刷新时保留/复用已有附属字段缓存，补充数据回包改为局部 `notifyItemChanged(pos, payload)`；曝光检查脱离全表重绑（直接扫描可见子 View）；空 URL 在调用图片加载器前直接短路 |

---

## 三、复测与回归核对清单

修复完成后在同一真机必须同时核对 4 项：
1. **帧数据闭环**：5 轮 `gfxinfo`（打开 + 滑动）与 5 轮 `atrace` 均较基线稳定改善，且首屏预热帧未引入新的 >16.67 ms 尖峰。
2. **内存不回退**：连续进退目标页并复跑测试后，强制 GC 的 `Java Heap`、`Views`、`Activities` 无上涨，预热回调无 Activity 持有泄漏。
3. **视觉像素核对**：截真机图逐项检查头像、昵称、2~3 位等级徽章居中与字体、VIP 图标间距与状态按钮；修改公共标签控件时抽检其他业务引用页。
4. **未覆盖项显式声明**：如 RTL、极端长文本/多徽章组合、Release 混淆包与线上发版后同版本周期 APM 评分复查，在验收报告中如实标注。

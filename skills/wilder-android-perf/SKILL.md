---
name: wilder-android-perf
description: Use when exporting Google Play Android Vitals ANR/Crash stack traces & daily rate trends, diagnosing or optimizing Android FPS drops, jank/stutter, refresh flicker, slow first-screen or RecyclerView scroll frames (via dumpsys gfxinfo framestats, atrace, and ART streaming method traces), or investigating Android OutOfMemoryError, Java heap exhaustion (<1% free after GC), InflateException OOM, growing Views/Activities, and memory leaks (via dumpsys meminfo, am dumpheap HPROF capture, detached View tree detection, and GC Root strong-reference path tracing).
---

# Wilder · Android 稳定性与性能实证诊断（Play Vitals + FPS 卡顿 + 内存泄漏）

用真机实证代替猜测定位 Android 掉帧卡顿与 Java 堆内存泄漏。先分流问题类型，采集可复算的真机帧数据（`gfxinfo framestats` + `atrace`）或强制 GC 后的堆快照（HPROF + GC Root），锁定头号瓶颈后再做最小改动并同机复测闭环。

## 入口分流与四条硬门禁

| 症状 / 线索 | 优先主线 | 叠加核查 |
| --- | --- | --- |
| 需拉取线上 Google Play Android Vitals ANR / Crash 堆栈、受影响版本、每日异常率趋势，或排查**发版后商店评分骤降 / 1星闪退卡死差评激增** | **流程 0（线上 Vitals × 商店评分联动分流）** | 交叉核对异常版本号与 1–2★ 差评高频场景，触发灰度熔断评估，拿到 Top 堆栈后转入流程 A / B 真机复现闭环 |
| APM 掉帧评分高、平均 FPS 低、进页首屏卡死或列表滑动掉帧 | **流程 A（FPS / 掉帧实证流）** | 进退 2~5 轮跑 `dumpsys meminfo` / `am dumpheap -g` 排除泄漏叠加 GC 抖动 |
| `OutOfMemoryError`（`<1% free after GC`）、`InflateException OOM`、`Views`/`Java Heap` 持续上涨 | **流程 B（内存泄漏 / OOM 实证流）** | 若伴随掉帧，泄漏归零后再按流程 A 测帧率 |

> **流程 0（线上 Play Vitals × 商店评分联动导出）**：按 [Android Vitals 导出手册](references/android-vitals-export.md) 运行 `python3 <this-skill>/scripts/export_play_vitals.py --package <pkg> --credentials <sa.json>` 拉取线上 ANR / Crash / Non-fatal 聚类、受影响版本号、堆栈与日趋势，并按文末「线上崩溃/ANR × 商店评分与 1 星差评联动闭环」与商店版本差评交叉归因。

1. **先证据后改码**：未经真机 `gfxinfo + atrace`（以及必要时的 ART `--streaming` 方法级 Trace）不猜卡顿瓶颈、不急着给外围补丁方案；未经强制 GC 后 HPROF 实锤 GC Root 不下泄漏结论。
2. **区分“案发现场”与“真凶”**：短停留列表页单帧首屏卡死 >100 ms 即可拉垮整页 APM 评分；4~8 KB 小对象 OOM 崩溃栈只是受害者，不能直接认定该类是真凶。
3. **禁止掩盖问题**：不用 `try/catch(OutOfMemoryError)`、盲扩 `largeHeap`、跳过正常业务特效或拿单次跑分波动宣称优化生效。
4. **临时文件外置且即用即清**：`.hprof` / `.trace` / `.gfx` 一律存放在工作区外或临时证据目录，拉取后立即清理手机 `/data/local/tmp/` 残留。

---

## 流程 A：FPS / 掉帧实证五步流

详细命令、统计口径与五大高发列表卡顿模式见 [FPS 卡顿排查与优化模式参考](references/fps-jank-and-commands.md)。

### Step A1：同机单变量基线（拆开“打开首屏”与“滑动”）

固定同一台设备、相近电池温度区间、同一测试账号与脚本化操作（多设备加 `-s <serial>`）。每段操作前重置帧统计，完成后拉取目标窗口 `framestats`：

```bash
PKG="<app_package_name>"
adb shell dumpsys gfxinfo "$PKG" reset >/dev/null
# 执行目标交互（如点击进页等待首屏渲染，或定长定速滑动）
adb shell dumpsys gfxinfo "$PKG" framestats > "$OUT_DIR/before-open-1.gfx"
```

连续采集 **5 轮**，用随包脚本汇总：

```bash
python3 <this-skill>/scripts/analyze_jank.py --gfx "$OUT_DIR"/before-open-*.gfx --window TargetActivity
```

- 仅统计目标 `Window` 的 `Flags=0` 常规完成帧，重点记录：**5 轮最长帧中位数**、**P95 中位数**、**>16.67 ms / >50 ms / >100 ms 帧数**（刷新率非 60 Hz 时传 `--refresh-hz`）。

### Step A2：抓取 `atrace` 拆解最慢主线程帧

对最慢场景跑 3~5 轮 `atrace`（不与 `gfxinfo` 同跑，避免探针干扰）：

```bash
adb shell "atrace --async_start -b 4096 -a $PKG gfx view res >/dev/null; <trigger_op>; sleep 2.5; atrace --async_stop -b 4096 -a $PKG gfx view res" > "$OUT_DIR/before-1.trace"
python3 <this-skill>/scripts/analyze_jank.py --trace "$OUT_DIR"/before-*.trace
```

拆清最慢 `Choreographer#doFrame` 中 `measure` / `layout` / `draw`、`RV CreateView`、`RV OnBindView`、嵌套 `inflate` 与 Top 耗时 View 类。用第一性原理公式判断主瓶颈：

`首屏单帧耗时 ≈ 同帧建行数 × 单行（Create + Bind）成本`

同时核查三处“空白间隙”：**首个 `OnBindView` 之前**（回收清理回调）、**相邻 `OnBindView` 之间**（单行 `measure`/`layout` 波动）以及**非绑定路径的 `ResourcesManager#getResources` / 图片解码**。

### Step A2.5：出现未解释耗时时下钻 ART 方法级 `--streaming` Trace

当 `RV OnLayout` 的 `self` 耗时明显高于 `CreateView + OnBindView` 之和、或 `OnBindView` 外出现异常 `ResourcesManager#getResources` / 图片解码时，**禁止停在猜测或外围补丁**，必须抓取方法级 Trace 实锤 Java/Kotlin 调用链（Debug / profileable 包）：

```bash
adb shell am profile start --streaming "$PKG" /data/local/tmp/prof.trace
# 触发目标操作（如下拉刷新 / 列表首开）
adb shell am profile stop "$PKG"
adb pull /data/local/tmp/prof.trace "$OUT_DIR/prof.trace"
adb shell rm -f /data/local/tmp/prof.trace
python3 <this-skill>/scripts/analyze_jank.py --art-trace "$OUT_DIR/prof.trace" \
  --watch-method getPlaceholderDrawable
```

> 注意：必须带 `--streaming`（部分版本不加会产出 0 B 空文件）；插桩耗时含放大开销，**只用于确认调用次数与调用链**，净帧耗时仍以无 Trace 的 5 轮 `gfxinfo` 为准。

### Step A3：快速排雷内存叠加

若多轮交互后帧耗时持续恶化，按流程 B 的 Step B1~B3 进退 2~5 轮目标页并核对强制 GC 后的 `Java Heap` / `Views` / `Activities`，确认是否存在泄漏叠加 GC 抖动。

### Step A4：按杠杆顺序最小改动 + 视觉核对

优先消除占比最大的主线程工作量（高发模式见 [FPS 卡顿排查与优化模式参考](references/fps-jank-and-commands.md)）：
- 消灭高频 `ViewStub` 推迟到 `onBindViewHolder` 的二次 XML `inflate`；
- 简化高频小徽章/标签中的 `ConstraintLayout`、XML `inflate` 与重型自定义控件；
- 首屏请求等待窗口用 `Choreographer` 按帧小批量预建 `ViewHolder` 入 `RecycledViewPool`（避开首帧绘制，回包/出错/销毁立即取消）；
- 清除 `bind` 内隐性重排（如无意义 `post` 改可见性）、重复对象分配和单行交互全表刷新。

改完后必须截真机图核对 UI（关注 `wrap_content`、RTL 与复用状态重置）。

### Step A5：同机 5 轮闭环复测

同签名覆盖安装新包，按相同顺序、手势与温度区间重跑 5 轮 `gfxinfo + atrace`，用 `analyze_jank.py` 输出前后对照表。未拿到同机多轮可复算对比数据前，不宣称卡顿已闭环。

---

## 流程 B：内存泄漏 / OOM 实证五步流

详细命令兼容性、常见误判与六大高发泄漏模式见 [内存采集命令与泄漏模式参考](references/leak-patterns-and-commands.md)。

### Step B1：采集基线（`meminfo` + 任务栈对照）

```bash
PKG="<app_package_name>"
adb shell getprop ro.build.version.sdk
adb shell dumpsys activity activities | grep -E "$PKG|Hist #" | head -n 30
adb shell dumpsys meminfo "$PKG" | head -n 55
```

记录基线 5 项：`Java Heap`、`Native Heap`、`Views`、`ViewRootImpl`、`Activities`（对照真实 `ActivityRecord` 数，注意排除工具库空 STUB Activity）。

### Step B2：执行可重复高危路径并复采对比

重复 3~5 轮目标场景（进退页面、切房、反复开关弹层/列表、退回首页），复采 `dumpsys meminfo "$PKG"` 对比 `Java Heap`、`Views`、`Activities` 净增量；不回落则进入 Step B3。

### Step B3：强制 GC 并抓取 HPROF

Android 10+（SDK >= 29）优先 `am dumpheap -g`（低版本降级见 [内存采集命令与泄漏模式参考](references/leak-patterns-and-commands.md)）：

```bash
PKG="<app_package_name>"
OUT_DIR="<outside_workspace_tmp_dir>"
mkdir -p "$OUT_DIR"
adb shell am dumpheap -g "$PKG" /data/local/tmp/mem_diag.hprof
sleep 4
adb shell ls -lh /data/local/tmp/mem_diag.hprof
adb pull /data/local/tmp/mem_diag.hprof "$OUT_DIR/mem_diag.hprof"
adb shell rm -f /data/local/tmp/mem_diag.hprof
adb shell dumpsys meminfo "$PKG" | grep -E "Java Heap:|Dalvik Heap|Views:|Activities:"
```

### Step B4：运行随包脚本定位真凶与 GC Root

```bash
python3 <this-skill>/scripts/analyze_hprof.py --hprof "$OUT_DIR/mem_diag.hprof" \
  --watch-class TargetActivity --watch-class TargetSheet
```

逐项核对：
1. **Destroyed / Finished Activity**：是否存在仍可从 GC Root 强引用到达的已销毁 Activity。
2. **Detached View 死树**：离屏 View / `ConstraintLayout` 占比与最短强引用 GC Root 链。
3. **Top Shallow Size 与 `byte[]` 持有者**：排查 `ConstraintLayout`/`LinearSystem` 求解器与业务大缓冲（排除 ART 内部奇数 ID 数组）。
4. **同类扩散排查**：实锤一类漏点后用 `rg` 扫描同仓同类写法一并登记。

### Step B5：大白话汇报、最小断链与复抓 HPROF 闭环

1. **ELI5 讲清漏点**：说清“做什么操作 → 谁被谁拴住 → 每次多留多少对象 → 如何推爆堆”。
2. **最小修复**：仅聚焦已实锤 GC Root 断链（解绑 adapter、移除本实例 Fragment、清回调、删冗余强引用、拦截迟到异步回调）。
3. **复抓 HPROF 闭环**：同设备同轮次重跑 Step B1~B4，确认目标离屏死树与泄漏 Activity 归零、GC 后 `Views` 与 `Java Heap` 回归基线。

---

## 线上崩溃/ANR × 商店评分与 1 星差评联动闭环

线上稳定性指标直接决定 Google Play / App Store 搜索权重、编辑推荐资格与商店评分。涉及线上版本异常或评分异动时，必须协同 `../crash-analytics/SKILL.md`、`../wilder-store-aso/SKILL.md`、`../review-management/SKILL.md` 与 `../rating-prompt-strategy/SKILL.md` 走完四步闭环：

1. **版本级双源交叉归因（Vitals / Crashlytics ↔ 1–2★ 差评）**：
   - 运行 `scripts/export_play_vitals.py` 核对各 `versionCode` 的 User-perceived Crash Rate（Google Play Bad Behavior 惩罚红线 **`1.09%`**，单设备阈值 `8%`）与 User-perceived ANR Rate（惩罚红线 **`0.47%`**，单设备阈值 `8%`）；双端目标均为 `crash-free sessions > 99.5%`、`crash-free users > 99.0%`。
   - 同步运行 `../wilder-store-aso/scripts/reviews_sync.py --export-raw`（或 `play_reviews.py`）按**同一受影响版本号与发版窗口**筛选 `1–2★` 差评（匹配闪退、卡死、黑屏、打不开、支付完崩溃等描述），用「受影响独立用户数 × 核心路径权重（启动/付费墙/主功能） × 关联 1★ 差评数」排定 `P0 / P1` 修复序。
2. **分阶段灰度熔断门禁（Staged Rollout Halt Gate）**：
   - 新版本灰度放量期间，若 24h 内崩溃/ANR 率较上一稳定版恶化 **`> 0.2%`**、逼近 Play Bad Behavior 红线或连续冒出同源 1★ 闪退差评，立即建议暂停灰度扩量（Pause Rollout），严禁带病全量。
3. **真机实证修复 → 定点差评回复挽回**：
   - 按流程 A / B 在真机完成根因断链与复测闭环并发布热修版 `vX.Y` 后，联动 `../wilder-store-aso/SKILL.md` 与 `../review-management/SKILL.md` 对该版本崩溃关联的 1–2★ 评论逐条草拟本地化回复（明确告知 `"已在 vX.Y 修复该问题，欢迎更新体验"`，Android 严格 `<= 350` 字符，归档 `<project>/docs/comment/comment.txt` 获用户确认后发布），促使用户更新并改评。
4. **稳定达标后再启动好评回血**：
   - 热修版上线观察 **48–72 小时**，确认 `crash-free sessions >= 99.5%` 且无新回归差评后，再联动 `../rating-prompt-strategy/SKILL.md` 在核心正向完成节点触发原生好评引导修复均分（**严禁在崩溃率未达标时弹好评框，否则会加速制造 1 星差评**）。

---
name: wilder-android-memory-leak-diagnosis
description: Use when diagnosing Android OutOfMemoryError / Java heap exhaustion (<1% free after GC), InflateException OOM, growing Views/Activities, or hunting Android memory leaks via adb dumpsys meminfo, am dumpheap HPROF capture, detached View tree detection, and GC Root strong-reference path tracing.
---

# Wilder · Android 内存堆快照采集与泄漏定位

用真机实证代替猜测定位 Android Java 堆 OOM 与内存泄漏。先抓强制 GC 后的 HPROF 和最短 GC Root 强引用链，确认“谁占着内存、被哪根强引用拴住”，再决定修复方案。

## 四条硬门禁

1. **区分“案发现场”与“真凶”**：小对象（如 4 KB~8 KB）在 256/512 MB Java 堆耗尽（`<1% of heap free after GC`）时分配失败，崩溃栈只是受害者，不能直接认定该类是泄漏源。
2. **禁止掩盖 OOM**：不用 `try/catch(OutOfMemoryError)`、扩大 `largeHeap`、或仅靠局部清图/延迟初始化充当全局 OOM 根因修复。
3. **区分 Java 堆与 Native 堆**：Android 8+ 上 `Bitmap` 像素位于 Native 堆；Java 堆耗尽必定由 Java 对象堆积或强引用泄漏导致（离屏 View 树、未移除 Fragment、销毁后未释放的 Activity、无界集合/队列、大 `byte[]`/播放器缓冲或 SDK 泄漏）。
4. **先证据后改码**：未经强制 GC 后 HPROF 实锤 GC Root，不下泄漏结论；临时 `.hprof` 文件一律存放在工作区外（如 scratch/tmp 目录），并及时清理手机 `/data/local/tmp/` 残留。

## 标准五步排查流

### Step 1：采集基线（meminfo + 任务栈对照）

在复现操作前，核对进程当前真实页面数与内存基线（多设备时加 `-s <serial>`）：

```bash
PKG="<app_package_name>"
adb shell getprop ro.build.version.sdk
adb shell dumpsys activity activities | grep -E "$PKG|Hist #" | head -n 30
adb shell dumpsys meminfo "$PKG" | head -n 55
```

重点记录 5 个基线数字：`Java Heap`、`Native Heap`、`Views`、`ViewRootImpl`、`Activities`（对照任务栈里的真实 `ActivityRecord` 数；注意排除工具库空 STUB Activity）。完成标准：拿到操作前基线快照。

### Step 2：执行可重复的高危路径并复采对比

引导用户（或在授权设备上）重复 3~5 轮目标场景（如进退页面、切房、反复开关底部弹层/列表、滚动长列表、退回首页），再次执行 `dumpsys meminfo "$PKG"` 对比 `Java Heap`、`Views`、`Activities` 净增量。

- 若 `Views` 或 `Java Heap` 明显单调上涨（尤其退回首页或关闭弹层后仍不回落），立即进入 Step 3。

### Step 3：强制 GC 并抓取 HPROF

优先使用 `am dumpheap -g`（Android 10 / SDK 29+ 原生支持先 GC 再 dump），低版本降级方案见 [命令与泄漏模式参考](references/leak-patterns-and-commands.md)。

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

完成标准：本地拿到完整 `.hprof` 文件，手机端临时文件已删除，并记录 dump 后（已 GC）的 `Java Heap` / `Views` / `Activities`。

### Step 4：运行随包分析脚本定位真凶与 GC Root

使用零第三方依赖的随包脚本一次性解析类占用、销毁 Activity、离屏 View 死树、大 `byte[]` 持有者以及强引用 GC Root 链：

```bash
python3 <this-skill>/scripts/analyze_hprof.py --hprof "$OUT_DIR/mem_diag.hprof"
```

需要针对特定业务类（如自定义弹层、播放器、Fragment、WebView）定向追踪时，追加 `--watch-class`：

```bash
python3 <this-skill>/scripts/analyze_hprof.py \
  --hprof "$OUT_DIR/mem_diag.hprof" \
  --watch-class OnlineSheet --watch-class GiftSheet --watch-class ExoPlayer
```

逐项检查脚本输出（字段解读与常见误判见 [命令与泄漏模式参考](references/leak-patterns-and-commands.md)）：
1. **Destroyed / Finished Activity**：是否存在 `mDestroyed=True` 或 `mFinished=True` 却仍可从 GC Root 强引用到达的 Activity。
2. **Detached View 死树**：`Detached Views` 与 `Detached ConstraintLayout` 占比是否偏高；查看 Top Detached View Trees 对应的最短 GC Root 链（常见元凶：`FragmentManager` 残留 Fragment 回调、未解绑的 `ViewPager2`/`RecyclerView` adapter、冗余强引用字段）。
3. **Top Shallow Size 类与 `byte[]` 持有者**：检查 `ConstraintLayout`/`LinearSystem` 求解器、`byte[]`（排除 ART 内部奇数 ID 数组后看真实业务持有者如 ExoPlayer/WebP/Okio/String）、大数组/大集合。
4. **同类扩散排查**：一旦 HPROF 实锤某类泄漏模式（如普通 `BaseBottomSheet` 往 `Activity.supportFragmentManager` 塞 Fragment 且关闭未移除），用 `rg` 扫描同仓是否存在同款写法一并登记。

完成标准：每项候选泄漏均有明确的 **对象实例 + 数量/体量 + 最短强引用 GC Root 链 + 对应源码行号**。

### Step 5：通俗汇报、最小修复与复抓 HPROF 闭环

1. **先用大白话（ELI5）讲清漏点**：说清“用户做什么操作 → 谁被登记/拴住了没释放 → 每次多留多少控件/内存 → 怎么推爆 Java 堆”，不堆术语墙。
2. **确认后再做最小改动**：聚焦已实锤的 GC Root 断链（解绑 adapter、移除本实例创建的 Fragment、清回调、删冗余强引用、拦截关闭后迟到异步回调），不顺手大重构。
3. **复抓 HPROF 闭环验收**：修完后在同一设备、同等操作轮次下重跑 Step 1~4，确认目标离屏死树/泄漏 Activity 数量归零、GC 后 `Views` 与 `Java Heap` 回归基线。未复抓 HPROF 前，不宣称 OOM 已彻底闭环。

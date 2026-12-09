# Android 内存采集命令、HPROF 解读与高发泄漏模式参考

## 一、ADB 采集命令与环境兼容

### 1. 前置要求
- `am dumpheap` 需要目标进程为 **Debug 包（`android:debuggable="true"`）** 或 Android 10+ 的 `profileable` 包（正式 Release 不可直接 dump）。
- 多台设备连接时所有命令加 `-s <device_serial>`。
- 文件路径使用 `/data/local/tmp/`（shell 可写、拉取后必须 `rm -f` 清理）。

### 2. 不同 Android 版本的 GC + Dump 方式
- **Android 10+（SDK >= 29，推荐）**：
  ```bash
  adb shell am dumpheap -g "$PKG" /data/local/tmp/mem_diag.hprof
  ```
  `-g` 会在写堆快照前触发一次完整 GC，减少未回收垃圾干扰。
- **Android 8~9（SDK 26~28，不支持 `-g`）**：
  ```bash
  PID=$(adb shell pidof -s "$PKG")
  adb shell kill -10 "$PID"   # 发送 SIGUSR1 请求触发 GC
  sleep 2
  adb shell am dumpheap "$PKG" /data/local/tmp/mem_diag.hprof
  ```
- **等待写盘完成**：大进程（60~150 MB）dump 需要 3~8 秒。用 `adb shell ls -lh /data/local/tmp/mem_diag.hprof` 连续观察 1~2 秒大小不再变化后再 `adb pull`。

### 3. `dumpsys meminfo` 指标速查
| 指标 | 含义与排查信号 |
| --- | --- |
| `Java Heap` / `Dalvik Heap Alloc` | ART Java 堆真实占用；OOM `target footprint ... <1% free` 看这个 |
| `Native Heap` | C/C++、Bitmap 像素（Android 8+）、WebP/PAG/音视频/WebView 原生内存 |
| `Graphics`（Gfx dev + EGL + GL） | GPU 纹理、Surface、Hardware Layer 占用 |
| `Activities` vs `dumpsys activity activities` | 若 GC 后 `meminfo` 的 `Activities` 大于任务栈数且不是空 STUB，高度怀疑 Activity 泄漏 |
| `Views` vs `ViewRootImpl` | 单个常规页面通常数百 View；若仅 1~2 个窗口却有 3,000+ View，重点查离屏死树与 RecyclerView/弹层残留 |

---

## 二、HPROF 常见误判与防踩坑

1. **工具库空 STUB Activity**：`com.blankj.utilcode.util.UtilsActivityLifecycleImpl.STUB` 或调试工具的 `STUB` 会各自多占 1 个 `android.app.Activity` 实例（无 View 树），不是业务泄漏；看脚本输出的 GC Root 即可秒辨。
2. **ART 内部奇数地址 `byte[]`**：ART 导出的 HPROF 中存在大量地址末位为奇数（如 `0x1587c521`）且无 Java 字段引用的小 `byte[]`，属于虚拟机内部元数据/字符串表表示，不是业务内存泄漏。
3. **Android 8+ `Bitmap` 像素不在 Java 堆**：Java 堆里的 `Bitmap` 实例本身很小；除非 `WebpDrawable`/`HeapByteBuffer` 把未解码原始文件 bytes 缓存在 Java 堆，否则图片像素主要计入 Native/Graphics。
4. **必须排除弱/软/虚/终结引用**：追踪 GC Root 时必须跳过 `java.lang.ref.Reference.referent`（`WeakReference`、`SoftReference`、`PhantomReference`、`FinalizerReference`），否则会把可回收对象误判为强引用泄漏。随包脚本默认已排除。
5. **只看浅大小不够，要结合对象数与离屏树**：`ConstraintLayout` 自身实例浅大小仅几百字节，但每个实例附带 `ConstraintWidgetContainer` + `LinearSystem` + `SolverVariable[]` + `ArrayRow[]` + `ConstraintAnchor`，几百个离屏 `ConstraintLayout` 就能吃掉十余 MB Java 堆并在高压下成为 `LinearSystem.<init>` 4 KB OOM 的直接引爆点。

---

## 三、Android 六大高发 Java 堆泄漏模式

| 模式 | HPROF 典型 GC Root 特征 | 根治手段 |
| --- | --- | --- |
| **1. 普通 View 弹层往宿主 `supportFragmentManager` 塞 Fragment** | `Activity.onConfigurationChangedListeners` → `FragmentManagerImpl` → `XxxFragment` → 回调 lambda (`this$0`) → 已关闭的 `BottomSheet`（数百 View + 数十 `ConstraintLayout`） | 退场动画结束后在 `onDetachedFromWindow()`（及未挂载直接 `dismiss()` 时）解绑 `ViewPager/ViewPager2` adapter、`TabLayoutMediator.detach()`、清空 Fragment 回调，并在 `!fm.isDestroyed` 时仅 `remove` 本弹层创建的 Fragment 实例；拦截关闭后迟到的异步初始化 |
| **2. 面板关闭后双份强引用或未卸载重型列表 Adapter** | `Helper.cachedSheet` 与 `LifecycleRegistry.observerMap` 同时持有两个已关闭面板；已关闭面板仍挂着 `ViewPager2`/`RecyclerView` adapter 与大量 ViewHolder | 单一所有权（删冗余强引用字段）；`dismiss()` 时在保留业务轻状态的前提下将 `viewPager.adapter = null`、`recyclerView.adapter = null`、`navigator.adapter = null` |
| **3. 单例 / 静态字段 / 全局总线持有 Activity 或 View** | `STATIC SomeManager.instance` → `rootView` / `activity` / `listener` → 已销毁 `Activity` | 宿主销毁或视图 detach 时成对反注册并置空，必要时改 `ApplicationContext` 或 `WeakReference` |
| **4. `ConstraintLayout` 过度嵌套 + 离屏堆积** | `SolverVariable[]` / `ArrayRow[]` / `ConstraintAnchor` 合计占 Top 前列，且大量 `ConstraintLayout` 处于 Detached | 先清离屏死树泄漏，再精简高频复用 item（如头像/横幅/列表行）中永远 `gone` 的嵌套 `ConstraintLayout` |
| **5. 无界队列 / 内存日志 / 缓存** | `PriorityQueue` / `ArrayList` / `LinkedList` / `HashMap` 持有数千业务 Bean 或大字符串 | 入队前前置过滤无效消息、设置明确上限与淘汰策略、页面销毁时 `clear()` 并移除 `Handler` 延迟任务 |
| **6. 播放器 / WebView / 小游戏 SDK 缓冲滞留** | `ExoPlayer` `DefaultAllocator` (`Allocation.data` 数 MB `byte[]`) 或多个未释放实例挂在后台 View/静态管理器 | 页面不可见或切页时按生命周期成对 `stop`/`release` 并确认实例计数不随轮次增长 |

---

## 四、复测验收口径

修复后在同一台设备按相同操作轮次重跑采集，必须同时核对：
- 目标场景反复操作 3~5 轮并关闭弹层/退回目标页后，执行 `am dumpheap -g`：
  - 目标 `Destroyed Activity` 数为 **0**；
  - 目标弹层（如 `OnlineSheet` / `MicApplySheet`）的 Detached 实例与残留 Fragment 数为 **0**；
  - 关闭后的复用壳（如保留连送状态的 `GiftSheet`）最多 **1** 个，且其内部重型列表 Adapter/ViewHolder 数为 **0**；
  - `Detached Views`、`Detached ConstraintLayout` 与 GC 后 `Java Heap` 较修复前显著下降且多轮操作不再线性增长。

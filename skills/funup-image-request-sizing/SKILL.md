---
name: funup-image-request-sizing
description: 处理 Funup Android 的 WfGlide 和 OssUtils 图片宽高迁移、OSS 请求校验、房卡或头像模糊及大图下载体积排查。用于确定调用处的宽高、修复尺寸配置和同步 OpenSpec 尺寸清单。
---

# Funup Android 图片请求尺寸

## 确定尺寸并落到调用处

- 先找到图片实际绑定的 View、加载入口和素材字段。列表中区分封面、底图、外框、等级标和活动角标。动态创建的子 View 从绑定代码追踪，结合 Layout Inspector 的 View ID 和位置核对。
- 优先查实际 inflate 的 XML、资源变体和绑定时的尺寸覆盖。固定布局以图片内容区为准。父容器约束需要核对边距和内边距。固定高度的比例素材用实际原图宽高推导宽度，保留自适应布局。共享组件由各宿主确认尺寸。
- 固定规格在调用点直接写整数 dp 并换算一次，例如 `widthPixel = 32.dp, heightPixel = 32.dp`。宿主已持有可靠像素且任务允许动态值时，直接传该组 px。宽高无依据时列为待确认，写明缺失的是哪一维、为什么无法推导。用户授权用默认规格时，按同业务的布局证据选择整数默认值。
- 普通 `WfGlide.load` 必须显式传两维正像素。只补必要的尺寸参数。禁止新增 `ImageLoadSize`、零值兜底或加载器自动测量。图片加载链路禁止用 `doOnLayout`、`post`、预绘制或全局布局监听等待尺寸。
- 保留加载触发时机、裁剪、回调、缓存和列表复用语义。已下载的 SVGA、WebP 等本地动画沿用内部 `WfGlide.loadLocalAnimation(imageView, anyRes)`，保留原播放时机。PAG、视频、旧小车 APNG、Span 和点九按各自链路处理。

## 统一 OSS 请求与 Glide 解码目标

- 符合尺寸化条件的网络图片，同一组调用方 px 用于 OSS `resize,w_...,h_...` 和 Glide `override(widthPixel, heightPixel)`。纯请求地址问题优先检查 `OssUtils.mergeImageOssProcess`，业务尺寸问题优先修正调用点。
- 沿用设备降级开关与现有展示变换。等比适配用 `m_lfit`，居中裁剪用 `m_fill`。检查调用实际传给 `WfGlide` 的变换参数。新请求沿用 WebP 和现有默认质量 `q_30`。HTTP(S) 图片地址无需匹配域名、常规后缀或静态图 ID 路径。
- 已有简单 OSS 缩放链只保留一个 `resize`。用调用方像素更新宽高，清除冲突的百分比或长短边参数，保留原缩放模式和已有质量值，输出设为 WebP。原位更新 `x-oss-process`，保留其他 query 和 fragment。签名、复杂处理链、`.gif` 和 `.9.png` 继续使用原地址。普通尺寸链禁止使用 `compressedAvatar`、`skipImageCompress` 或固定头像尺寸。
- 统一按展示尺寸生成请求，单个样本压缩后变大不改变全局规则。若另有带宽上限要求，在服务端生成变体时比较实际字节数并缓存选择，客户端保留一次图片请求。

## 核对日志与实际结果

- 优先使用现有 `WfGlide` Logcat 的 `before OSS` / `after OSS`。分别记录调用方宽高、进入加载器前的 URL、最终请求 URL。宽高在前缀出现只证明调用方传参。URL 一致时核对降级开关、资源类型、已有处理和签名保护。日志会过滤其他查询参数。
- CDN 验证直接比较原地址和处理后地址的实际像素宽高、下载字节数、文件格式。动画额外核对帧数，必要时拆分透明通道和颜色数据解释体积变化。文件名、响应头、OSS 请求边界、Glide 加载目标与实际解码结果分别记录。
- 像素减少仍可能增大下载体积。已验证样本中，动画 WebP 从 360 × 360px 缩至 301 × 301px 后保留 20 帧，但透明通道数据增大，文件从 299,866 增至 398,600 字节。该结果用于诊断字节数，尺寸和流量分别验收。
- 区分源码检查、CDN 独立请求、应用构建、测试与真机验收。按当前任务授权执行，报告已验证层级和待验事项。

## 记录与参考规格

改动时同步主项目 `openspec/changes/unify-wfglide-pixel-sizing/`，尺寸清单使用 `android-load-migration.md`。每处调用一行，代码位置只展示类名并链接当前文件行号，列出原宽高、新宽高和依据类别。尺寸明确时填数值，待确认项排前并注明具体原因。历史的 `0 × 0 px` 表示当时没有传尺寸。

| 场景 | 确认的请求宽高 | 依据 |
| --- | --- | --- |
| AccountTransferSheet 的 `ivAvatar` | 32 × 32dp | `xlvs_hy_sheet_account_transfer.xml` 固定布局 |
| WishGiftSendDialogFragment 的 `ivGift` | 92 × 92dp | `xlvs_hy_fragment_wish_gift_send.xml` 固定布局 |
| HotPartyLabelRenderer 的房间活动角标 | 56 × 16dp | 固定高度与已核验素材比例 |
| HotPartyBaseItemView 的 `ivItemBackground` | 343 × 98dp | 布局高度与底图规格 |

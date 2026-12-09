# Google Play 用户评论查询与回复指南

用于从 Google Play Developer API（`androidpublisher/v3`）与 Play Console Cloud Storage 导出桶（`pubsite_prod_<developer_id>`）检索应用评价，并在用户明确确认目标评论与回复正文后安全发送开发者回复。

## 1. 为什么必须结合「7 天 API + GCS 历史补捞」

实测表明，`androidpublisher/v3/applications/{package}/reviews`（`reviews.list`）**仅返回最近 7 天内新增或被用户修改过的评价**；超过 7 天的历史评价会返回空列表，但这些历史评价**仍然可以通过已知 `reviewId` 调用 `:reply` 接口直接回复**。

| 数据源 | 覆盖范围 | 关键细节 |
|---|---|---|
| `androidpublisher/v3` `reviews.list` | 最近 7 天新增/更新的评价 | 需要 `https://www.googleapis.com/auth/androidpublisher` 权限 |
| GCS 导出桶 `reviews/reviews_<package>_YYYYMM.csv` | 历史全量评价（按月归档） | 常见编码为 **UTF-16LE（带 BOM）** 或 UTF-8-SIG；`Review Link` 字段中的 `reviewId=<UUID>` 即为 `:reply` 所需 ID；需 `devstorage.read_only` 权限 |

## 2. 前置条件与参数定位

运行前在目标项目内定位输入（禁止把项目凭据、包名或桶 ID 写死进共享 Skill）：

1. **包名（`--package`）**：从项目的 `android/app/build.gradle` / `build.gradle.kts` 读取 `applicationId`（示例：`com.example.app`）。
2. **服务账号凭据（`--credentials` 或环境变量 `GOOGLE_APPLICATION_CREDENTIALS`）**：定位项目的 Google Play Service Account JSON 文件，并确认：
   - Google Play Console「设置 → API 权限」已授予该服务账号 **回复评价（Reply to reviews）** 权限。
   - 若需拉取超过 7 天的历史评价，同时确认该服务账号拥有对应 `pubsite_prod_*` 桶的只读权限（Play Console「下载报告 → 统计/评价」页顶部可见桶名）。
3. **Python 运行环境**：需要 `google-auth` 与 `requests`（与 `export_play_vitals.py` 相同）。

## 3. 标准执行流程（先查后审，确认再发）

### 第一步：只读检索近期与历史评价

```bash
# 仅查最近 7 天（API）
python3 <skill>/scripts/play_reviews.py list \
  --package com.example.app \
  --credentials path/to/service-account.json

# 合并 GCS 历史月度 CSV 并落盘（避免漏掉 7 天前的未回复差评；无文字/reviewId 的纯打星行会自动跳过并计入 gcs_star_only_skipped）
python3 <skill>/scripts/play_reviews.py list \
  --package com.example.app \
  --credentials path/to/service-account.json \
  --gcs-bucket pubsite_prod_0000000000000000000 \
  --unreplied-only \
  --output /tmp/unreplied-reviews.json
```

> **巡检顺带动作**：不带 `--unreplied-only` 复查近期/低星已回复记录时，如发现语气生硬或跨语种敷衍（例如用中文回复海外用户）的旧回复，可直接复用同一 `reviewId` 覆写润色。

### 第二步：拟稿与安全门禁（发送前必查）

1. **长度硬限制**：Google Play 开发者回复上限为 **350 字符**；超出直接报错拦截。
2. **母语化、友好与 ASO 自然融合原则**：
   - **同语种优先**：按 `Reviewer Language` 与评论实际语言回复，避免用中文回复海外用户。
   - **分星级差异化与真实能力种草**：
     - **1~3★ 差评**：先诚恳致歉、不指责用户；结合 `App Version` 与 `Device` 给出可执行自查步骤，引导用户通过应用内诊断/反馈上报，严禁硬要五星或情绪化回怼。
     - **4~5★ 好评**：真诚致谢并自然介绍已上线的核心工作流与本地母语 ASO 关键词（同一批次避免千篇一律复制同一套模板，不使用 AI 破折号 `—`）。
3. **隐私与合规约束**：
   - 默认**不主动附加客服邮箱、私人联系方式或外部推广链接**（`play_reviews.py` 默认同时拦截邮箱与 `http/https` 链接），除非用户明确要求并提供真实地址。
   - 仅描述当前版本已上线的真实功能，不承诺未上线的功能或具体退款/赔付结果。
4. **人工确认门禁**：公开回复属于外部写操作，必须先向用户逐条展示目标 `reviewId`、原评星级/正文与拟回复文本（附中文摘要便于审查），获明确同意后再执行 `--confirm` 写入；**严禁静默批量发送**。

### 第三步：预览（`--dry-run`）、批量发送（`--confirm`）与单条回读

```bash
# 1) 单条或批量本地预演（默认模式，一次性校验长度/邮箱/外链，不发外部写请求）
python3 <skill>/scripts/play_reviews.py reply \
  --package com.example.app \
  --credentials path/to/service-account.json \
  --review-id <review-uuid> \
  --text "Thanks for trying our app! ..."

python3 <skill>/scripts/play_reviews.py reply \
  --package com.example.app \
  --batch-file /tmp/reply-drafts.json

# 2) 获用户明确确认后真实发布（含覆写已有回复；默认自动调用 GET /reviews/{id} 单条回读核验）
python3 <skill>/scripts/play_reviews.py reply \
  --package com.example.app \
  --credentials path/to/service-account.json \
  --batch-file /tmp/reply-drafts.json \
  --confirm
```

若正文确实需要包含邮箱或链接（用户明确授权），加 `--allow-email` 或 `--allow-link` 放行脚本检查；如不需回读可加 `--skip-verify`。

## 4. 常见故障排查

- **`reviews.list` 返回 0 条或刚覆盖的回复仍显示旧内容**：① 提交/修改超过 7 天的评价不会出现在 `reviews.list`，需加 `--gcs-bucket`；② 刚调用 `:reply` 更新回复后，`reviews.list` 存在短时列表缓存延迟、且 GCS 月度 CSV 也有 1~2 天归档延迟，属于 Play 侧正常现象——请以 `reply --confirm` 默认返回的 `verified_reply`（单条 `GET /reviews/{reviewId}` 实时回读）为准。
- **GCS 导出 `gcs_csv_count` 远少于 CSV 总行数**：Google Play 的纯打星无文字评价没有 `Review Link` / `reviewId`，接口不支持回复，脚本会自动跳过并在输出中单独统计为 `gcs_star_only_skipped`。
- **CSV 解析乱码或列错位**：Google Play 导出的月度 CSV 常使用 `UTF-16LE` 编码（带 `\xff\xfe` BOM），`play_reviews.py` 已自动探测解码；手动处理时勿直接按 UTF-8 读取。
- **`403 Forbidden`**：Play Console「API 权限」未给服务账号勾选「回复评价」，或服务账号无 `pubsite_prod_*` 桶读取权限。
- **`400` 超长或无效 `reviewId`**：确认回复长度 `<= 350` 字符，且 `reviewId` 来自 `reviews.list` 或 `Review Link` 中的 `reviewId` 参数。

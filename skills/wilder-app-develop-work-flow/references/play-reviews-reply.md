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

# 合并 GCS 历史月度 CSV（推荐，避免漏掉 7 天前的未回复差评）
python3 <skill>/scripts/play_reviews.py list \
  --package com.example.app \
  --credentials path/to/service-account.json \
  --gcs-bucket pubsite_prod_0000000000000000000 \
  --unreplied-only
```

### 第二步：拟稿与安全门禁（发送前必查）

1. **长度硬限制**：Google Play 开发者回复上限为 **350 字符**；超出直接报错拦截。
2. **隐私与合规约束**：
   - 默认**不主动附加客服邮箱、私人联系方式或外部推广链接**，除非用户明确要求并提供真实地址。
   - 不承诺未上线的功能或具体退款/赔付结果；语气礼貌、聚焦已上线改进与引导补充具体场景。
3. **人工确认门禁**：公开回复属于外部写操作，向用户展示目标 `reviewId`、原评星级/正文与拟回复文本，获明确同意后再执行 `--confirm` 写入。

### 第三步：预览（`--dry-run`）与真实发送（`--confirm`）

```bash
# 1) 本地预演（默认模式，不发外部写请求）
python3 <skill>/scripts/play_reviews.py reply \
  --package com.example.app \
  --credentials path/to/service-account.json \
  --review-id <review-uuid> \
  --text "Thanks for trying our app! ..."

# 2) 获用户明确确认后真实发布
python3 <skill>/scripts/play_reviews.py reply \
  --package com.example.app \
  --credentials path/to/service-account.json \
  --review-id <review-uuid> \
  --text "Thanks for trying our app! ..." \
  --confirm
```

若正文确实需要包含邮箱（用户明确授权），加 `--allow-email` 放行脚本的邮箱拦截检查。

## 4. 常见故障排查

- **`reviews.list` 返回 0 条但商店页明明有评价**：该评价提交或最后修改已超过 7 天；补充 `--gcs-bucket` 从历史 CSV 提取 `reviewId`。
- **CSV 解析乱码或列错位**：Google Play 导出的月度 CSV 常使用 `UTF-16LE` 编码（带 `\xff\xfe` BOM），`play_reviews.py` 已自动探测解码；手动处理时勿直接按 UTF-8 读取。
- **`403 Forbidden`**：Play Console「API 权限」未给服务账号勾选「回复评价」，或服务账号无 `pubsite_prod_*` 桶读取权限。
- **`400` 超长或无效 `reviewId`**：确认回复长度 `<= 350` 字符，且 `reviewId` 来自 `reviews.list` 或 `Review Link` 中的 `reviewId` 参数。

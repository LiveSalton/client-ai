# Google Play Android Vitals 导出指南（ANR / Crash）

用于从 Google Play Developer Reporting API（`v1beta1`）只读导出指定应用的 ANR 与 Crash 聚合问题（`errorIssues`）、原始堆栈报告（`errorReports`）及每日发生率趋势（`anrRateMetricSet` / `crashRateMetricSet`），供 AI Agent 直接定位线上稳定性问题。

## 1. 前置条件与参数定位

运行前在目标项目内定位两项输入（禁止把项目凭据或包名写死进共享 Skill）：

1. **包名（`--package`）**：从项目的 `android/app/build.gradle` / `build.gradle.kts` 读取 `applicationId`（示例：`com.example.app`）。
2. **服务账号凭据（`--credentials` 或环境变量 `GOOGLE_APPLICATION_CREDENTIALS`）**：定位项目的 Google Play Service Account JSON 文件（例如项目约定的凭据目录或 CI Secret 路径），并确认：
   - Google Cloud 项目已启用 **Google Play Developer Reporting API**（`playdeveloperreporting.googleapis.com`）。
   - 该 Google Cloud 项目已在 Google Play Console「设置 → API 权限」中关联，且服务账号拥有查看应用信息与质量数据权限；未关联会返回 `403 Forbidden`。
   - OAuth Scope 为 `https://www.googleapis.com/auth/playdeveloperreporting`。
3. **Python 运行环境**：需要 `google-auth` 与 `requests`。优先使用项目既有的分析虚拟环境（如 `tools/analytics/.venv/bin/python`），或在隔离 venv 中安装 `pip install google-auth requests`。

## 2. 一键导出命令

`<skill>` 为本技能目录；输出目录建议放在项目既有的 Git 忽略临时目录（默认 `temp/vitals`）：

```bash
python3 <skill>/scripts/export_play_vitals.py \
  --package com.example.app \
  --credentials path/to/service-account.json \
  --days 30 \
  --types ANR,CRASH \
  --out-dir temp/vitals
```

常用可选参数：
- `--max-issues 50`：每种类型最多导出的聚合 issue 数（默认 50，自动翻页）。
- `--max-reports 20`：每种类型最多导出的原始堆栈报告数（默认 20）。
- `--skip-metrics`：跳过每日 `anrRate` / `crashRate` 趋势查询，仅导出 issue 与堆栈。

## 3. 导出产物说明

命令会在 `--out-dir` 下生成以下文件，Agent 可按需读取：

| 文件 | 内容 | 用途 |
|---|---|---|
| `vitals_summary.md` | 汇总表（Top Issues、受影响用户数、版本、Cause、Location 及前 5 条堆栈节选） | 快速分诊与定位主因 |
| `issues_anr.json` / `issues_crash.json` | `errorIssues:search` 完整响应 | 查看全部聚合 issue、`issueUri`、`firstAppVersion`/`lastAppVersion` |
| `reports_anr.json` / `reports_crash.json` | `errorReports:search` 完整响应（含完整 `reportText` 堆栈、设备型号、OS API 等级） | 分析具体线程阻塞、原生符号或 Java/Kotlin 异常堆栈 |
| `metrics_daily.json` | `anrRateMetricSet:query` 与 `crashRateMetricSet:query` 每日数据 | 核对版本发布前后 ANR/Crash 率变化 |

## 4. API 关键边界与常见故障恢复

若需自行扩展脚本或手动调用 REST 接口，注意以下实测约束：

1. **HTTP 方法必须正确**：
   - `errorIssues:search` 与 `errorReports:search` 均为 **`GET`** 请求（使用 `POST` 会返回 `404`）。
   - `anrRateMetricSet:query` 与 `crashRateMetricSet:query` 为 **`POST`** 请求。
2. **过滤表达式枚举值**：
   - 查询参数 `filter` 中必须使用 `errorIssueType = ANR`、`errorIssueType = CRASH` 或 `errorIssueType = NON_FATAL`。
   - 响应体中的 `type` 字段会返回 `APPLICATION_NOT_RESPONDING` 或 `CRASH`；不要把 `APPLICATION_NOT_RESPONDING` 直接填进 `filter`（会返回 `400 INVALID_ARGUMENT`）。
3. **时间窗口与时区**：
   - `errorIssues:search` / `errorReports:search` 的 `interval` 必须为 UTC 整点（`hours` 对齐，不传 `minutes`/`seconds`）。
   - `anrRateMetricSet:query` / `crashRateMetricSet:query` 的 `timelineSpec.*.timeZone.id` 必须使用 **`America/Los_Angeles`**（传 `UTC` 会返回 `400 Unsupported timezone`），且 `endTime` 不能超过 Play 最新数据新鲜度（需先 `GET .../apps/{package}/{metricSet}` 读取 `freshnessInfo.freshnesses[].latestEndTime`，脚本已自动处理）。
   - `anrRateMetricSet` 指标用 `["anrRate", "distinctUsers"]`，`crashRateMetricSet` 用 `["crashRate", "distinctUsers"]`。
4. **瞬时 `503` 与 TLS EOF 重试**：
   - `playdeveloperreporting.googleapis.com` 偶发返回 `503 UNAVAILABLE` 或代理层 TLS EOF，脚本已内置指数退避重试（最多 5 次）；若仍失败，检查本机网络/代理后重跑即可。

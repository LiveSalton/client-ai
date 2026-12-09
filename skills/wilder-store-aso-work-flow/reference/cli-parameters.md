# CLI Parameters, Per-Project Config (`store-analytics.json`) & Bundle Schema

`scripts/run.sh` (wrapping `scripts/analytics_runner.py`) provides a unified, project-agnostic CLI entry point across all repositories.

---

## 1. Per-Project Configuration (`<project>/docs/aso/store-analytics.json`)

Bootstrap any repository automatically:
```bash
~/.agents/skills/wilder-store-aso-work-flow/scripts/run.sh --init-config
```

### Example `docs/aso/store-analytics.json` Schema
```json
{
  "project_name": "MyApp",
  "default_target": "origin",
  "targets": {
    "origin": "com.example.myapp",
    "lite": "com.example.myapp.lite"
  },
  "ga4_property_id": "properties/123456789",
  "ga4_stream_id": "",
  "gcs_bucket": "pubsite_prod_0000000000000000000",
  "analytics_key_path": "docs/google-play-analytics-key.json",
  "play_api_key_path": "docs/google-play-api-key.json",
  "asoworld_token_env": "ASOWORLD_TOKEN",
  "default_region": "US",
  "core_keywords": ["primary keyword", "secondary keyword"],
  "keyword_rank_baseline": {},
  "core_action_label": "核心功能完成 (`core_action_completed`)",
  "ppp_pricing_active": false,
  "event_mapping": {
    "first_open": "first_open",
    "app_open": "au_app_open",
    "core_action": "au_uninstall_completed",
    "paywall_impression": "au_paywall_impression",
    "purchase_start": "au_purchase_start",
    "purchase_cta": "au_purchase_cta_click",
    "purchase_success": "au_purchase_success",
    "purchase_success_dim": "",
    "purchase_success_val": "",
    "sub_purchase_success": "au_subscription_purchase_success"
  },
  "allowed_tech_tokens": ["apk", "apks", "android", "ios", "pro", "root", "app", "apps", "gb", "mb", "ui", "pdf", "qr", "hd", "mp4"],
  "creative_guidelines": [
    "坚持真实手机应用界面 UI + 高对比度品牌高亮框 + 量化核心收益胶囊。",
    "严禁使用偏离核心工具定位的抽象插画或误导性系统弹窗。"
  ],
  "cvr_guidelines": [
    "长描述前 167 字符（折叠前首屏）直击核心痛点与差异化能力。",
    "保持端内付费墙价格条款与商店计费 100% 透明一致，持续监控新兴市场 PPP 转化率与 0 撤单健康度。"
  ],
  "locale_configs": [
    {
      "locale": "en-US",
      "gl": "US",
      "hl": "en_US",
      "flag": "🇺🇸",
      "country_cn": "美国 (US)",
      "query": "primary keyword",
      "alt_query": "secondary keyword"
    }
  ]
}
```

---

## 2. Command-Line Flags

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--project-root` | *(auto from `pwd`)* | Explicit target app repository root. Walks up from `pwd` to `.git` when omitted. |
| `--config` | `docs/aso/store-analytics.json` | Path to project analytics config JSON (relative to `--project-root` or absolute). |
| `--init-config` | `False` | Auto-detect package IDs, keys, and Fastlane locales in `--project-root` and generate `docs/aso/store-analytics.json`. |
| `--mode` | `full` | Scope: `full` (all modules + optimization roadmap + charts + exports), `optimize` (evidence-driven P0/P1/P2 optimization actions & phased roadmap), `rank` (ASO World + SERP + competitors), `funnel` (GA4 + GCS + voided orders), `aso` (metadata hygiene + tiered plan), `report` (re-render from `--from-bundle`). |
| `--target` | *(config `default_target`)* | Target flavor key defined in `targets` (e.g., `origin`, `lite`, `default`). |
| `--app-id` | *(from `--target`)* | Explicit package name / bundle ID override. |
| `--region` | *(config `default_region`)* | ISO-2 country code for ASO World keyword queries (`US`, `BR`, `IN`, `ID`, `FR`, `DE`, etc.). |
| `--words` | *(config `core_keywords`)* | Comma-separated keyword list override for ASO World lookup. |
| `--locales` | `all` | Comma-separated Play Store locale codes (e.g., `en-US,id,hi-IN,ar,vi`) or `all`. |
| `--days` | `3` | Trailing calendar days for GA4 daily active & funnel trend analysis. |
| `--start-date` / `--end-date` | *(auto)* | Explicit GA4 date range `YYYY-MM-DD`. Marks `is_partial_end_day=true` when `end_date == today`. |
| `--baseline` | *(auto prior snapshot)* | Historical SERP snapshot JSON for $\Delta$ comparison. |
| `--from-bundle` | `""` | Reload an existing `analytics-bundle.json` with 0 network calls and re-export reports/charts. |
| `--export-formats` | `md,html,svg,json,xlsx` | Comma-separated output formats to generate. |
| `--output-dir` | `temp/aso/daily_reports/<YYYY-MM-DD>` | Destination folder under `--project-root` (also refreshes `temp/aso/daily_reports/latest`). |
| `--no-snapshot-update` | `False` | Do not write a new snapshot into `temp/aso/snapshots/`. |
| `--json-stdout` | `False` | Output structured JSON summary to stdout. |

---

## 3. Common Multi-Project Invocation Recipes

```bash
# Run full daily analytics in current project directory
~/.agents/skills/wilder-store-aso-work-flow/scripts/run.sh

# Run against another project explicitly without cd
~/.agents/skills/wilder-store-aso-work-flow/scripts/run.sh --project-root /path/to/another-app --mode rank --no-snapshot-update

# Generate or refresh prioritized P0/P1/P2 optimization actions & phased roadmap from saved bundle
~/.agents/skills/wilder-store-aso-work-flow/scripts/run.sh --mode optimize --from-bundle temp/aso/daily_reports/latest/analytics-bundle.json

# Re-render HTML/SVG/Excel offline from a saved bundle
~/.agents/skills/wilder-store-aso-work-flow/scripts/run.sh --from-bundle temp/aso/daily_reports/latest/analytics-bundle.json

# Query 10-day DAU, new users, stream splits & D0-D7 Cohort retention directly
uv run ~/.agents/skills/wilder-store-aso-work-flow/scripts/ga4_retention_collector.py --days 10
```

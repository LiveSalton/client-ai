---
name: wilder-store-aso-work-flow
description: Multi-project automated Google Play & App Store daily data analytics, ASO keyword ranking & competitor tracking, Custom Store Listing (CSL) vertical expansion & 24-bit RGB screenshot QA, GA4 in-app conversion funnel diagnosis, automated fluctuation attribution, prioritized optimization recommendations, Google Ads competitor in-app banner paid acquisition, and multi-format report visualization (.md, .html, .svg, .xlsx, .json). Use when the user asks to check store data ("看看数据", "日常数据分析", "商店数据分析"), track keyword rankings ("看排名", "ASO效果", "竞品对比", "排名波动原因"), build or audit Custom Store Listings ("自定义商品详情", "CSL", "垂直落地页", "专属截图规范"), audit DAU/paywall/purchase funnels ("转化漏斗", "付费转化", "活跃数据"), run paid UA or target competitor app banners via Google Ads ("投广告", "买量", "投放竞品Banner", "Google Ads投放", "投到竞品App"), generate prioritized ASO/funnel/PPP optimization plans ("优化建议", "怎么优化"), or export visual daily/weekly reports across any client app project.
---

# wilder-store-aso-work-flow

Global, project-agnostic standardized workflow for daily application store data querying, ASO full-lifecycle optimization, SERP & keyword ranking trend attribution, and visual report generation. Built on a four-source architecture (**ASO World OpenAPI + Multi-Locale Live SERP + Google Play GCS Official Reports + GA4 Real-time Funnel & Play Order Verification**) driven by lightweight per-project configuration (`docs/aso/store-analytics.json`).

## Quick start

Run from the root of **any** app repository:

```bash
# 1) First-time setup in a new project (auto-detects package IDs, keys & Fastlane locales)
~/.agents/skills/wilder-store-aso-work-flow/scripts/run.sh --init-config

# 2) One-click full daily analytics & multi-format visual report export
~/.agents/skills/wilder-store-aso-work-flow/scripts/run.sh
```

`run.sh` automatically resolves the active project root from `pwd` (or `--project-root`), selects `<project>/tools/analytics/.venv/bin/python` if present or falls back to `uv run` (PEP 723 dependencies), executes all configured data collectors, and exports:
- `daily-report.md` (6-section standardized Markdown report with embedded `.svg` & `mermaid` charts)
- `daily-dashboard.html` (interactive offline HTML dashboard with print-to-PDF support)
- `charts/*.svg` (4 high-DPI vector charts: core keyword rank/hotness, DAU & engagement trend, monetization funnel, global locale matrix)
- `analytics-bundle.json` & `analytics-data.xlsx` (reusable structured datasets)

## Safety gates

- **Read-only analytics, `--init-config`, & local report exports** are safe to run immediately without confirmation.
- **Explicit user confirmation is REQUIRED before any write/mutation to production stores**:
  - Uploading metadata (`title`, `short_description`, `full_description`) or creative assets to Google Play / App Store Connect.
  - Modifying subscription or one-time product prices (`PPP` adjustments) via Play Developer API.
  - Building release AAB/APK/IPA artifacts or promoting tracks.
- **Mandatory Four-Skill Pre-Submit Audit Gate (Before Showing Final Copy or Uploading)**: Whenever store listing copy (`title`, `short_description`, `full_description`) is drafted or revised, MUST run a full four-skill cross-audit before requesting upload confirmation:
  1. **`aso-agent`**: run `scripts/aso_agent.py check-copy` across all modified locales, verify zero competitor brands / hard policy errors, and transparently disclose executed vs. unconfigured external channels.
  2. **`seo-audit`**: audit international copy quality, non-Latin English noise, keyword cannibalization, and AI writing tells (`references/ai-writing-detection.md`: zero overuse of em-dashes `—` and AI filler words).
  3. **`app-store-optimization`**: verify character utilization (`30/80/4000` on Google Play), keyword density vs. live top competitors, and recent review sentiment alignment.
  4. **`aso`**: compute the 6-dimension Challenger/Established ASO health scorecard (Title/Short, Description, Visual Assets, Ratings/Reviews, Metadata Freshness, Conversion Signals including live IAP price range).
  Always present the local diff + four-skill audit summary to the user first; only upload after explicit confirmation.
  - Configuring Google Ads billing country/payment profiles, activating live ad spend, or publishing campaigns (always verified and submitted by the user; never fabricate mismatched billing countries or competitor-trademark ad copy).
- **Zero Single-Project Hardcoding**: When evolving this Skill from any project, keep all app-specific IDs, buckets, GA4 properties, event names, and keywords inside `<project>/docs/aso/store-analytics.json` — never hardcode project secrets or package names into Skill source files.

## Instructions

Follow this 5-step standardized workflow whenever triggered:

### Step 1: Resolve project config & query scope (Module 1: Multi-dimensional Query)

1. Check if `<project>/docs/aso/store-analytics.json` exists in the current workspace. If missing, run `--init-config` first and verify detected `targets`, `ga4_property_id`, `gcs_bucket`, and `core_keywords` with the user.
2. Select minimal CLI flags matching user intent (see [reference/cli-parameters.md](reference/cli-parameters.md)):
   - **Default daily check** ("看看数据" / `/wilder-store-aso-work-flow`): `--mode full --days 3`
   - **DAU, New Users & Cohort Retention check** ("看看日活新增和留存" / "留存怎么样"): `--mode funnel --days 10` (or standalone `uv run scripts/ga4_retention_collector.py --project-root <root> --days 10`)
   - **Targeted optimization advice** ("优化建议" / "怎么优化"): `--mode optimize --from-bundle temp/aso/daily_reports/latest/analytics-bundle.json` (instant from same-day bundle) or `--mode optimize --days 3` (fresh live pull)
   - **Targeted rank check** ("看看美区/印尼排名"): `--mode rank --region US --locales en-US,id,hi-IN --words "..." --no-snapshot-update`
   - **Targeted funnel/monetization check** ("看看付费和漏斗"): `--mode funnel --days 7`
   - **Instant offline re-render**: `--from-bundle temp/aso/daily_reports/latest/analytics-bundle.json`

### Step 2: Execute collection & automated rank attribution (Module 3: Ranking & Attribution)

Run `scripts/run.sh` and verify the three ranking & attribution dimensions:
1. **Core Keyword Hotness vs. Rank (ASO World)**: inspect `hot` volume alongside current rank and $\Delta$ vs. baseline. Highlight keywords breaking into **Top 10 🔥** or **Top 20 ⚡**.
2. **Multi-Locale Live SERP & Top 3 Competitors**: check primary + secondary keyword ranks across configured markets and inspect Top 3 competitor title patterns (`双词根合流`, `去无关品类杂音`, `差异化核心能力`).
3. **Automated Fluctuation Attribution**: review `attributions` correlated with `docs/release_records/` and pricing updates:
   - Metadata upload within `< 72h` + rank gain $\rightarrow$ **Weight Climb Phase (trigger 48~72h Freeze Protection)**.
   - PPP localization price update + purchase success $> 0$ $\rightarrow$ **Price Barrier Removal Conversion**.
   - Same-day date (`is_partial_end_day=True`) $\rightarrow$ **Mandatory Partial-Day Caveat** (compare the two most recent complete calendar days for DoD%).
   - GCS store installs (`lag 3~4 days`) $\rightarrow$ **Explicitly label GCS latest available date vs. GA4 real-time date**.

### Step 3: Formulate tiered ASO, creative, CVR & prioritized optimization recommendations (Module 2: ASO & Optimization Loop)

Apply the governance & optimization rules (detailed in [reference/workflow-spec.md](reference/workflow-spec.md)):
1. **Tier 1 — Top 10 Markets (100% Title Freeze)**: any market/keyword already in Top 10 MUST freeze core title tokens during momentum windows to avoid Google re-indexing turbulence.
2. **Tier 2 — Doorstep (#11~#20) & Unranked High-Pop Markets (Native Localization)**: target high-population markets outside Top 10, purge untranslated English noise (`english_noise_pct >= 12%`), front-load native action verbs in Short Description (`<= 80` chars), and maintain **2.0%~3.0% keyword density**.
3. **Creative Assets & Custom Store Listings (CSL)**:
   - **Three-Step Vertical Expansion (when Default Listing is in Top 2~5)**: (1) Keep Default Listing `title`, `short_description`, and existing paragraphs 100% frozen; append 1 ASO World `hot`-calibrated vertical hardware/scenario section with `0` primary-keyword occurrences so primary keyword count stays locked at `5x` golden density (purge `hot <= 0` engineering/chip jargon). (2) Split distinct vertical hardware/persona clusters (`hot >= 1400`) into physically isolated **Google Play Custom Store Listings (CSL)** covering **100% of all project-configured store locales** (`Title <= 30`, `Short <= 80` with `0` slashes `/`, `Full` primary keyword `4~6x` golden density), archiving `csl_listings.json`, Markdown copy-paste pack, and browser-agent submission prompts inside the active OpenSpec proposal directory.
   - **CSL Screenshot Spec & AI Generation Redlines**: Generate only `1` default-language (`en-US`) visual set (`5 × 1080×1920` vertical screenshots + `1 × 1024×500` feature graphic) shared across all locales in that CSL; strictly forbid internal watermarks/labels (`DESIGN SAMPLE`, `SCENE ILLUSTRATION`, `ORIGINAL APP UI`, `01/05` page numbers, or third-party logos); render crisp active in-phone scenes (`● REC 00:02:45 [1080p]`, connected diagnostics, and explicit hardware prerequisite footers); and enforce **24-bit RGB PNG (`mode=RGB`, `bit_depth=8`, `color_type=2`)** export (never `mode=P` 8-bit paletted PNG or mutations to default store assets).
4. **Storefront & In-App CVR**: optimize the first **167 characters** (above-the-fold full description hook), enforce transparent billing copy (`0` voided purchases), and audit **PPP tier alignment** (Lifetime / Yearly ratio `1.3x ~ 2.0x` in emerging markets).
5. **Prioritized Optimization & Phased Roadmap (`optimization_recommendations`)**: evaluate `window_gate` (`< 72h` metadata freeze countdown vs. green iterative window), output evidence-cited `P0 / P1 / P2` `prioritized_actions` across funnel/refund risk, ASO rank tiers, and core-feature activation, and synthesize a 3-phase execution `roadmap`.
6. **Paid UA — Competitor In-App Banner Acquisition (Google Ads Display)**: when the user requests paid ads targeting competitor app banners, read [reference/google-ads-competitor-banner.md](reference/google-ads-competitor-banner.md) first and execute in order: (1) verify competitor AdMob inventory and build an encoded Play Store `referrer` UTM URL; (2) unblock closed accounts / billing country alignment (`billing country == card & KYC country`); (3) derive Tier-1 target countries (never `All countries`) and ad schedule (`All day` after timestamp check) from real project order/finance exports, with `Location options = Presence`, `All languages`, and `Devices = Android Mobile/Tablet`; (4) create `Without guidance -> Display` campaign using `Maximize clicks` + max CPC cap (never default `Maximize conversions` on a fresh account), batch-enter verified competitor packages via `mobileapp::2-<pkg>`, and enforce `Optimized targeting = Off` (if wizard bounces back to `Enabled`, disable and save in `Ad group settings -> Edit ad group targeting` immediately after publishing); (5) launch Responsive Display Ads reusing store `featureGraphic`, screenshots, and icon, explicitly switching the CTA button language dropdown to match the target ad language (not console UI language); (6) audit `Where ads showed` at 24h and Play Console UTM CPI/CVR at Day 3–5.

### Step 4: Verify visual charts & multi-format exports (Module 4: Visualization & Export)

Confirm all visual & reusable artifacts were generated in `<project>/temp/aso/daily_reports/YYYY-MM-DD/`:
- `charts/us_keywords_rank_hot.svg`, `charts/dau_engagement_trend.svg`, `charts/monetization_funnel.svg`, `charts/global_16_locales.svg`
- `daily-dashboard.html`, `daily-report.md`, `analytics-bundle.json`, and `analytics-data.xlsx`.

### Step 5: Present the standardized 6-section executive summary (Module 5: Team Output Standard)

Present findings in the user's language following [templates/daily-report-template.md](templates/daily-report-template.md):
1. **Executive Conclusion (一句话核心定性总结)**
2. **一、ASO 排名最新战报（核心词热度、排位升降与亮点）**
3. **二、GA4 端内活跃度与核心功能使用（完整日 DAU、启动、事件数、核心功能完成环比 + 当日实时）**
4. **三、商业化变现与付费漏斗（曝光、发起购买、付费成功、撤单核验与归因）**
5. **四、全球多语种排位全景（Top 10 优势阵营与临界/待重构阵营 + 竞品参考）**
6. **五、阶段性归因与分梯队 ASO 策略（归因诊断、梯队治理与视觉转化标准）**
7. **六、可执行优化建议与分阶段路线图（窗口门禁、P0/P1/P2 优先级动作表与三阶段执行节奏，附报告与可视化看板文件链接）**

## Cross-project evolution guidelines

This Skill's single source of truth lives at `/Users/salton/codeGit/client-ai/skills/wilder-store-aso-work-flow` and is globally symlinked across AI agents:
- When adding a new data dimension, chart type, or store channel (e.g., App Store Connect Analytics API, Apple Search Ads, custom funnel stages) while working in **any** project, implement it generically via `ProjectAnalyticsConfig` fields with backward-compatible defaults so every existing project immediately benefits without breaking.
- Keep every script modular and `< 500` lines.

## Progressive reference

- Multi-project analytical rules, attribution decision tree & ASO guardrails: [reference/workflow-spec.md](reference/workflow-spec.md)
- Complete CLI flags, `store-analytics.json` config schema & `analytics-bundle.json` contract: [reference/cli-parameters.md](reference/cli-parameters.md)
- Standardized 6-section Markdown output contract: [templates/daily-report-template.md](templates/daily-report-template.md)
- Google Ads competitor in-app banner acquisition SOP, billing/UI recovery & ROI audit: [reference/google-ads-competitor-banner.md](reference/google-ads-competitor-banner.md)

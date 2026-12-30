---
name: wilder-store-aso
description: Google Play & App Store analytics, multi-app ASO inventory/diagnosis/experiment retros, GA4 retention/purchase funnels, refund checks, ASO attribution, multi-channel Play keyword gap mining (ASO World + aso_agent), Play category demand sizing, CSL/24-bit RGB screenshot QA, review replies (reviews_sync + standalone play_reviews), Google Ads banners & visual reports. Use when checking store data ("看看数据", "日常数据分析"), multi-app ASO or retros ("批量诊断", "实验复盘"), handling reviews ("评价处理", "评论回复", "差评挽回"), auditing/rewriting listings ("多语言文案", "高密度长描述", "App Store 文案", "关键词槽"), tracking/mining keywords ("看排名", "挖竞品词", "ASO效果"), sizing Play demand ("品类市场量", "竞品日均下载", "新包增速"), building CSL ("自定义商品详情", "CSL"), auditing funnels/refunds ("转化漏斗", "有几单", "有没有退款"), running Google Ads ("投广告", "买量", "投放竞品Banner"), or ASO plans ("优化建议").
---

# wilder-store-aso

Global, project-agnostic standardized workflow for daily application store data querying, ASO full-lifecycle optimization, SERP & keyword ranking trend attribution, and visual report generation. Built on a four-source architecture (**ASO World OpenAPI + Multi-Locale Live SERP + Google Play GCS Official Reports + GA4 Daily Funnel & Play Voided Purchases**) driven by lightweight per-project configuration (`docs/aso/store-analytics.json`).

## Quick start

Run from the root of **any** app repository:

```bash
# 1) First-time setup in a new project (auto-detects package IDs, keys & Fastlane locales)
~/.agents/skills/wilder-store-aso/scripts/run.sh --init-config

# 2) Seven complete days plus today for a routine check
~/.agents/skills/wilder-store-aso/scripts/run.sh --mode full --days 8
```

`run.sh` automatically resolves the active project root from `pwd` (or `--project-root`), selects `<project>/tools/analytics/.venv/bin/python` if present or falls back to `uv run` (PEP 723 dependencies), runs the selected collectors and silently writes structured exports (never auto-starting local web servers or popping up browser pages):
- `daily-report.md` (default standardized Markdown report — SVG chart generation is retired by default; opt in via `--export-formats svg` only if explicitly requested)
- `analytics-bundle.json` & `analytics-data.xlsx` (reusable structured datasets)
- When a shared Store Hub archive folder is discovered (`--store-hub` > `WILDER_STORE_HUB` > `<parent>/store-hub` / `~/codeGit/store-hub` / `~/.local/share/wilder-store-hub` > legacy `<project>/store` or `<project>/docs/data/store`), reports and snapshots default silently to `<STORE_HUB>/temp/<app-id>/<YYYY-MM-DD>/reports/<platform>/` (keeping app repositories clean) without building or opening any webpage.

## Safety gates

- **Read-only analytics, `--init-config`, & local report exports** are safe to run immediately without confirmation.
- **Explicit user confirmation is REQUIRED before any write/mutation to production stores**:
  - Uploading metadata (`title`, `short_description`, `full_description`) or creative assets to Google Play / App Store Connect.
  - Publishing or updating developer review replies on Google Play / App Store Connect (always archive locally to `<project>/docs/comment/comment.txt` and validate `<= 350` chars on Android first).
  - Modifying subscription or one-time product prices (`PPP` adjustments) via Play Developer API.
  - Building release AAB/APK/IPA artifacts or promoting tracks.
- **Pre-Publish Live Snapshot, Asset Restore/Re-Compress, Independent Readback & Rollback Gate**: Before pushing any Play or App Store Connect metadata/asset update, (1) capture a live snapshot of **all live locales** (never assume Git tracks every live locale); (2) if repo store graphics are archived as `.webp`, run `python3 ~/.agents/skills/wilder-store-aso/scripts/store_assets_webp.py restore` to export verified 24-bit RGB `.png` before `supply`/`deliver`; (3) verify post-commit via an independent read-only readback (treating transient `503` on deleting a read-only Play verification edit as non-fatal); (4) after verified upload, run `store_assets_webp.py compress` (`cwebp -q 75 -m 6`, matching Android Studio Convert to WebP defaults) to re-archive `.png` → `.webp` before Git commit; and (5) record commit/version ID and rollback artifact path (noting `temp/` is gitignored). See [workflow-spec.md](reference/workflow-spec.md#pre-publish-snapshot-readback--rollback-gate).
- **Mandatory Four-Skill Pre-Submit Audit Gate (Before Showing Final Copy or Uploading)**: Whenever store listing copy (`title`, `short_description`, `full_description`) is drafted or revised, MUST run a full four-skill cross-audit before requesting upload confirmation:
  1. **Built-in `aso_agent.py`**: run `python3 ~/.agents/skills/wilder-store-aso/scripts/aso_agent.py check-copy` (see [reference/aso-agent-workflow.md](reference/aso-agent-workflow.md)) across all modified locales, verify zero competitor brands / hard policy errors, and transparently disclose executed vs. unconfigured external channels.
  2. **`metadata-optimization` + `pstack-unslop`**: audit international copy quality, non-Latin English noise, keyword cannibalization (zero internal word/stem duplication inside `title`, and zero primary keyword repetition between `title` and `subtitle` / `short_description`), and AI writing tells (zero overuse of em-dashes `—` and AI filler words).
  3. **`app-store-optimization` + `android-aso`**: verify field limits (`30/80/4000` on Google Play; `30/30/100` Unicode chars on iOS), enforce the canonical multi-locale title structure **`<Product Brand / Local Primary Category Noun>: <Non-Repeating Standalone-Word Subtitle with Core Differentiator (e.g., Batch)>`** (primary noun always before `:`, never inverted or verb-only; any generic object noun squeezed out by 30 chars must be front-loaded at word 1–2 of `short_description`), avoid padding prose toward 4,000 chars (prefer a **500–1,000 char core feature overview + compact structured feature-keyword bullets**, ~1,000–1,800 chars total, never raw comma-separated keyword-stuffing blocks), check keyword density vs. live top competitors, and align with recent review sentiment.
  4. **`aso` + `aso-audit`**: compute the evidence-cited multi-dimension ASO health scorecard (Title/Short, Description, Visual Assets, Ratings/Reviews, Metadata Freshness, Conversion Signals including live IAP price range).
  Always present the local diff + four-skill audit summary to the user first; only upload after explicit confirmation.
  - Configuring Google Ads billing country/payment profiles, activating live ad spend, or publishing campaigns (always verified and submitted by the user; never fabricate mismatched billing countries or competitor-trademark ad copy).
- **Zero Single-Project Hardcoding**: When evolving this Skill from any project, keep all app-specific IDs, buckets, GA4 properties, event names, and keywords inside `<project>/docs/aso/store-analytics.json` — never hardcode project secrets or package names into Skill source files.

## Instructions

For Google Play and App Store copy-only work start at [listing validation](reference/workflow-spec.md#listing-validation) (and [App Store Connect rules](reference/workflow-spec.md#app-store-connect-ios--ipados-aso--submission-rules) for iOS/iPadOS). Skip analytics setup and collection unless requested. Audit-only keeps the source untouched. For authorized edits validate saved files and apply the four-skill gate above. Protect established local phrases before fitting titles. Use `--require-title` only for universal terms and `--rules` for locale-specific title freezes, wording, placement and counts. Review decorative separators and paid-feature disclosures. Prefer natural length. Full utilization is opt-in. Drafting never authorizes upload.

For analytics, read the [daily and targeted reporting template](templates/daily-report-template.md) before choosing the query. Follow only the steps relevant to the request. For refunds, device questions and historical replays, skip unrelated collectors.

### Step 1: Resolve project config & query scope (Module 1: Multi-dimensional Query)

1. Check the project data guide and existing config (default `docs/aso/store-analytics.json`, custom path via `--config`). Resolve shared links before initializing a new project. Verify the target, GA4 property, stream, event mapping, region and time zone. Use `--init-config` only for first-time setup.
2. Select minimal CLI flags matching user intent (see [reference/cli-parameters.md](reference/cli-parameters.md)):
   - **Default daily check** ("看看数据" / `/wilder-store-aso`): `--mode full --days 8` for seven complete days plus today. Explicit dates take precedence. Bare CLI default remains `--days 3`. For dual-platform checks, run `--mode full` on Android and `--mode funnel --platform ios --stream-id <ios-stream>` on iOS to avoid redundantly scraping Google Play SERP twice.
   - **Multi-app ASO inventory, full single-app diagnosis & A/B experiment retro** ("批量诊断" / "盘点所有App" / "ASO实验复盘"): run `python3 ~/.agents/skills/wilder-store-aso/scripts/inventory.py [--parent <dir>]` and follow [reference/multi-app-aso-retro.md](reference/multi-app-aso-retro.md).
   - **DAU, New Users & Cohort Retention check** ("看看日活新增和留存" / "留存怎么样"): `--mode funnel --days 10` (or standalone `uv run scripts/ga4_retention_collector.py --project-root <root> --days 10`)
   - **Targeted optimization advice** ("优化建议" / "怎么优化"): `--mode optimize --from-bundle temp/aso/daily_reports/latest/analytics-bundle.json` (verify the cached app and date first) or `--mode optimize --days 3` (fresh live pull)
   - **Targeted rank check** ("看看美区/印尼排名"): `--mode rank --region US --locales en-US,id,hi-IN --words "..." --no-snapshot-update`
   - **ASO World & Multi-Channel Play Keyword Intelligence** ("挖竞品词" / "30天排名趋势" / "查全市场关键词"): standalone read-only `python3 ~/.agents/skills/wilder-store-aso/scripts/asoworld_keyword_intel.py <recommend|rank|history>` (`recommend` mines Top-10 live Play SERP competitors via `/Keyword/recommend` and diffs missing high-volume keywords against local Fastlane copy; `rank` checks multi-region `/Keyword/rank`; `history` pulls 30-day `/Keyword/rankHistory` curves; auto-reads token from `ASOWORLD_TOKEN` → project config → skill `.asoworld.token`); for multi-provider Play keyword research (AppBrain/AppTweak/ASOMobile/aso.best/Trends/Play Console) use `python3 ~/.agents/skills/wilder-store-aso/scripts/aso_agent.py` ([reference/aso-agent-workflow.md](reference/aso-agent-workflow.md)).
   - **Category demand & daily-download velocity probe** ("这个赛道能不能做" / "竞品每天多少下载" / "新包增速"): standalone read-only `python3 ~/.agents/skills/wilder-store-aso/scripts/category_demand_probe.py --queries "head kw:US:en_US,niche kw:US:en_US,local kw:BR:pt_BR" --top 5 [--own-pkg <pkg>]` (read [reference/category-demand-sizing.md](reference/category-demand-sizing.md) for anomaly filtering, niche classification, and mandatory evidence caveats; for full dual-store pre-build market research ("市场调研" / "市场情报调研"), use sibling skill `wilder-market-research`)
   - **Store reviews sync, Crash × Rating correlation & ASO-friendly reply drafting** ("评价处理" / "评论回复" / "差评挽回" / "评分掉了"): read [reference/review-reply-sop.md](reference/review-reply-sop.md), then pull a pre-publish snapshot via `uv run ~/.agents/skills/wilder-store-aso/scripts/reviews_sync.py --export-raw temp/reviews_raw.json`. When a rating drop or version-clustered `1–2★` crash/freeze/ANR reviews appear, **correlate immediately with `../crash-analytics/SKILL.md` and `../wilder-android-perf/SKILL.md`** (`export_play_vitals.py` / ASC Crashes) to isolate the offending version and halt staged rollout if needed; draft localized ASO-friendly replies (`<= 350` chars on Android, using `../review-management/SKILL.md` patterns) with Chinese review translations, validate and render `<project>/docs/comment/comment.txt` via `--replies-json ... --render-txt docs/comment/comment.txt`, and only after explicit user confirmation run `--publish <replies.json> --confirm` (for zero-config standalone Google Play 7-day API + GCS historical CSV replies, use `scripts/play_reviews.py` per [reference/play-reviews-reply.md](reference/play-reviews-reply.md)). Once a hotfix version stabilizes for 48–72h (`crash-free sessions >= 99.5%`), chain `../rating-prompt-strategy/SKILL.md` to recover store rating.
   - **Targeted funnel/monetization check** ("看看付费和漏斗"): `--mode funnel --days 7`
   - **Instant offline re-render**: `--mode report --from-bundle temp/aso/daily_reports/latest/analytics-bundle.json` with an isolated output directory as in Step 4

### Step 2: Execute collection & automated rank attribution (Module 3: Ranking & Attribution)

Run `scripts/run.sh` for the selected scope. For ranking and attribution, verify the following:
1. **Core Keyword Hotness vs. Rank (ASO World)**: inspect `hot` volume alongside current rank and $\Delta$ vs. baseline via `/Keyword/rank`, and verify post-update trajectory over 30 days with `asoworld_keyword_intel.py history` (`/Keyword/rankHistory`). Highlight keywords breaking into **Top 10 🔥** or **Top 20 ⚡**.
2. **Multi-Locale Live SERP & Top 10 Competitor Keyword Mining**: check primary + secondary keyword ranks across **all live store locales** (sync `locale_configs` to the full live locale set first), inspect Top 3 competitor title patterns (`双词根合流`, `去无关品类杂音`, `差异化核心能力`), and run `asoworld_keyword_intel.py recommend` across **Top 10 SERP competitors** (`/Keyword/recommend`) to absorb shared high-volume missing keywords while filtering out competitor brand terms.
3. Treat automated attribution as hypotheses. Before recommending a pivot apply the [evidence checks](reference/workflow-spec.md#evidence). Compare complete days and label partial days and source lag.

### Step 3: Formulate tiered ASO, creative, CVR & prioritized optimization recommendations (Module 2: ASO & Optimization Loop)

Apply the governance & optimization rules (detailed in [reference/workflow-spec.md](reference/workflow-spec.md)):
1. Protect ranked live listings during observation. Separate authorized local alternatives from rollout decisions.
2. Review native search intent, content quality and paid outcomes per market using Dimensions A and B.
3. **Creative Assets & Custom Store Listings (CSL)**:
   - Follow Dimension C for isolated vertical listings and locale coverage.
   - **CSL & Storefront Screenshot Spec & Asset Archival**: For CSL, generate `1` default-language (`en-US`) visual set (`5 × 1080×1920` + `1 × 1024×500`) shared across CSL locales. Across all store visuals, protect **Slots 1–3** for distinct core value propositions (composite multi-style/theme variants into 1 hero showcase rather than spending multiple top-3 slots on minor variants), wrap crisp real-device UI captures in a clean device frame with benefit headline/subtitle and brand-cohesive art backdrop, strictly forbid internal watermarks/page counters/third-party logos, enforce **24-bit RGB PNG (`bit_depth=8, color_type=2`)** for uploads, and manage Git storage via `scripts/store_assets_webp.py` (`restore` before upload, `compress` with `cwebp -q 75 -m 6` after upload).
4. **Storefront & In-App CVR**: optimize the first **167 characters** (above-the-fold full description hook), check billing disclosures against real offers and reconcile order and refund evidence separately, and audit **PPP tier alignment** (Lifetime / Yearly ratio `1.3x ~ 2.0x` in emerging markets).
5. **Prioritized Optimization & Phased Roadmap (`optimization_recommendations`)**: evaluate `window_gate` (`< 72h` metadata freeze countdown vs. green iterative window), output evidence-cited `P0 / P1 / P2` `prioritized_actions` across funnel/refund risk, ASO rank tiers, and core-feature activation, and synthesize a 3-phase execution `roadmap`.
6. **Paid UA — Competitor In-App Banner Acquisition (Google Ads Display)**: when the user requests paid ads targeting competitor app banners, read [reference/google-ads-competitor-banner.md](reference/google-ads-competitor-banner.md) first and execute in order: (1) verify competitor AdMob inventory and build an encoded Play Store `referrer` UTM URL; (2) unblock closed accounts / billing country alignment (`billing country == card & KYC country`); (3) derive Tier-1 target countries (never `All countries`) and ad schedule (`All day` after timestamp check) from real project order/finance exports, with `Location options = Presence`, `All languages`, and `Devices = Android Mobile/Tablet`; (4) create `Without guidance -> Display` campaign using `Maximize clicks` + max CPC cap (never default `Maximize conversions` on a fresh account), batch-enter verified competitor packages via `mobileapp::2-<pkg>`, and enforce `Optimized targeting = Off` (if wizard bounces back to `Enabled`, disable and save in `Ad group settings -> Edit ad group targeting` immediately after publishing); (5) launch Responsive Display Ads reusing store `featureGraphic`, screenshots, and icon, explicitly switching the CTA button language dropdown to match the target ad language (not console UI language); (6) audit `Where ads showed` at 24h and Play Console UTM CPI/CVR at Day 3–5.

### Step 4: Verify standardized Markdown & multi-format exports (Module 4: Export)

Check only the requested formats in the actual output directory: when a shared Store Hub archive folder is present (`--store-hub` > `WILDER_STORE_HUB` > `<parent>/store-hub` / `~/codeGit/store-hub` / `~/.local/share/wilder-store-hub` > legacy `<project>/store`), the runner silently writes to `<STORE_HUB>/temp/<app-id>/<YYYY-MM-DD>/reports/<platform>/versions/<timestamp>/` (and refreshes `current` and `<STORE_HUB>/temp/<app-id>/latest` symlinks), leaving the app repository clean; otherwise it falls back to `<project>/temp/aso/daily_reports/YYYY-MM-DD/`. For parallel targets, days being replayed or partial reruns, isolate each run with `--output-dir <dedicated-parent>/<run>`. Link only verified, dated files:
- `daily-report.md` (standardized Markdown report — primary default artifact; SVG charts, HTML report generation, and browser auto-open are retired by default; opt in via `--export-formats svg` only when explicitly requested), `analytics-bundle.json`, and `analytics-data.xlsx`.

### Step 5: Present the standardized executive summary (Module 5: Team Output Standard)

Use [the reporting template](templates/daily-report-template.md) as the single source for scope, tables, required evidence, and missing-data handling.

The runner generates daily tables and per-query status in Markdown (`daily-report.md`) and Excel (`analytics-data.xlsx`), including GA4 payment errors, preflight dispatch rejections, billing diagnostics, per-stream splits, and hot feature rankings when configured and registered in GA4 metadata. Use `--stream-id` and `--platform` to scope each platform separately; when a GA4 property holds multiple apps/streams, **always split tables physically by `streamId`/`streamName` (one app per table, one topic per section — never mix funnel/event columns across streams)**. See [CLI parameters](reference/cli-parameters.md) for trial events, payment/billing diagnostic dimensions and capabilities that still require separate sources.

- **“看看数据”** 默认用中文依次给出一句话总结（用大白话人话体先讲趋势、核心变化与动作，不堆砌机械指标串，明细留给下表）、**分应用/分流独立核心趋势表**、留存与质量、**热点功能与核心流程漏斗**、**地区用户分布与重点关注分级（拆清 `S 重点创收` / `A 高流量待攻` / `计费受限国` 及活跃外黑马出单国）**、ASO 排位、异常与行动，附已核验的 `daily-report.md` 报告链接。完整文件沿用统一顺序。
- **专项追问** 先答所问，按需展开逐日双表、付款中断与地区差异、使用质量、订单退款与收入、活动增量。沿用已确认的应用、端、日期与时区，用户指定的新范围优先。
- **证据边界** 逐项核对数据源、事件与分母。分清成功回调、商店实付和开发者所得。列出补查、缺测与未核验项，避免直接照抄脚本的占位零值或自动归因。

## Cross-project evolution guidelines

This Skill's single source of truth lives at `/Users/salton/codeGit/client-ai/skills/wilder-store-aso` and is globally symlinked across AI agents:
- When adding a new data dimension, chart type, or store channel (e.g., App Store Connect Analytics API, Apple Search Ads, custom funnel stages) while working in **any** project, implement it generically via `ProjectAnalyticsConfig` fields with backward-compatible defaults so every existing project immediately benefits without breaking.
- Keep every script modular and `< 500` lines.

## Progressive reference

- Multi-project analytical rules, attribution decision tree & ASO guardrails: [reference/workflow-spec.md](reference/workflow-spec.md)
- Complete CLI flags, `store-analytics.json` config schema & `analytics-bundle.json` contract: [reference/cli-parameters.md](reference/cli-parameters.md)
- Daily check-in, targeted analyses and export contract: [templates/daily-report-template.md](templates/daily-report-template.md)
- Google Play category daily-download & newcomer velocity sizing SOP: [reference/category-demand-sizing.md](reference/category-demand-sizing.md)
- Google Ads competitor in-app banner acquisition SOP, billing/UI recovery & ROI audit: [reference/google-ads-competitor-banner.md](reference/google-ads-competitor-banner.md)
- Dual-store review sync, ASO-friendly reply guidelines & publish gate: [reference/review-reply-sop.md](reference/review-reply-sop.md) and standalone Play API + GCS tool [reference/play-reviews-reply.md](reference/play-reviews-reply.md)
- Multi-app ASO inventory, single-variable A/B experiment & retro workflow: [reference/multi-app-aso-retro.md](reference/multi-app-aso-retro.md)
- Multi-channel Google Play keyword research & `check-copy` validator (`aso_agent.py`): [reference/aso-agent-workflow.md](reference/aso-agent-workflow.md)

## L2 Specialist Skill Index (Delegated Tactical Playbooks)

Keep `wilder-store-aso` as the L1 data/script engine and load matching L2 tactical skills on demand:
- **Keyword, Metadata & Localization**: `../keyword-research/SKILL.md`, `../metadata-optimization/SKILL.md`, `../android-aso/SKILL.md`, `../localization/SKILL.md`, `../seasonal-aso/SKILL.md`, `../aso-audit/SKILL.md`
- **Creative, PPO/Experiments & Store Surfaces**: `../screenshot-optimization/SKILL.md`, `../app-icon-optimization/SKILL.md`, `../app-preview-video/SKILL.md`, `../ab-test-store-listing/SKILL.md`, `../custom-product-pages/SKILL.md`, `../in-app-events/SKILL.md`, `../app-store-featured/SKILL.md`
- **Reviews, Stability × Rating Recovery**: `../review-management/SKILL.md`, `../rating-prompt-strategy/SKILL.md`, `../crash-analytics/SKILL.md`, `../wilder-android-perf/SKILL.md`
- **Paid UA, Attribution, Funnels & First-Party Metrics**: `../apple-search-ads/SKILL.md`, `../ua-campaign/SKILL.md`, `../creator-ugc-marketing/SKILL.md`, `../web-to-app-funnel/SKILL.md`, `../attribution-setup/SKILL.md`, `../app-analytics/SKILL.md`, `../asc-metrics/SKILL.md`, `../referral-program/SKILL.md`, `../press-and-pr/SKILL.md`

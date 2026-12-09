# Store Data Analytics — Standardized Multi-Project Workflow & Governance Spec

This document encodes the authoritative analytical norms, multi-source freshness rules, automated fluctuation attribution logic, and four-dimensional ASO + monetization optimization standards shared across all mobile app projects.

---

## 1. Four-Source Data Architecture & Freshness Rules

Every daily analysis reconciles up to four independent data layers configured in `<project>/docs/aso/store-analytics.json` (gracefully skipping any unconfigured source while keeping remaining modules operational):

| Layer | Data Source | Config / Auth | Freshness & Lag | Core Metrics |
| :--- | :--- | :--- | :--- | :--- |
| **1. Keyword Hotness & Rank** | ASO World OpenAPI | `ASOWORLD_TOKEN` env or config (`https://asoworld.com/openApi`) | Real-time / Hourly | Keyword `rank`, search `hot` index (`<=0` normalized to `核心长尾`) |
| **2. Global SERP & Competitors** | Google Play Live Search | Public HTTPS (`locale_configs`: `hl` + `gl`) | Real-time | Primary & secondary query ranks across all app targets, Top 3 competitors (`pkg`, `title`, `dev`, `rating`) |
| **3. Official Store Installs** | Play Console GCS Bucket | `analytics_key_path` + `gcs_bucket` | **3~4 Days Lag** | `Daily Device Installs`, `Daily Device Uninstalls`, `Active Device Installs`, top country shares |
| **4. Real-Time Funnel & Orders** | GA4 Data API + Play API | `ga4_property_id` + `play_api_key_path` | **Real-time (Minutes)** | `activeUsers` (DAU), `app_open`, `core_action`, `paywall_impression`, `purchase_start`, `purchase_success`, `voidedPurchases` |

### Mandatory Data Hygiene Rules
1. **Partial-Day Caveat (`is_partial_end_day`)**: Whenever `end_date == today` (local operator calendar), the current calendar day MUST be labeled `实时半天 (Partial Day)`. Day-over-day (`DoD`) growth percentages for DAU, app opens, and events MUST compare the **two most recent complete calendar days** (`T-1` vs `T-2`), while still highlighting same-day breakthroughs (such as a new `purchase_success` today).
2. **GCS Lag Labeling**: Never compare GCS's latest row (typically `T-4`) directly against today's GA4 DAU as if they share the same date. Always display GCS's exact `latest_date`.
3. **Configurable Event Mapping**: Each project maps its canonical GA4 events via `event_mapping` (`app_open`, `core_action`, `paywall_impression`, `purchase_start`, `purchase_cta`, `purchase_success`, `sub_purchase_success`). Never conflate user in-app utility completion (`core_action`) with Firebase `app_remove` (app uninstallation).
4. **Snapshot Immutability**: Live SERP runs write to `<project>/temp/aso/snapshots/serp_snapshot_YYYYMMDD_HHMMSS.json` and update `latest_serp.json` (with read-only fallback to legacy `<project>/docs/aso/snapshots/` if present). Historical baseline files (`serp_baseline_*.json`) are strictly read-only unless explicitly created as a new dated baseline.

---

## 2. Automated Fluctuation Attribution Decision Tree (Module 3)

When keyword ranks, DAU, or purchases fluctuate, the attribution engine correlates metrics against `<project>/docs/release_records/` and pricing scripts in deterministic priority order:

1. **Metadata Push Momentum & Freeze Window (`< 72h` after `upload-metadata`)**:
   - *Signal*: A `*-upload-metadata.md` record exists within the past 72 hours AND target keywords gained rank or entered Top 10.
   - *Attribution*: **Store Indexing Weight Climb**. Trigger mandatory **48~72h Silent Observation & Freeze Window** — do NOT re-edit the same locale's title/short description while the store algorithm is elevating its weight.
2. **Top-10 Organic Traffic Flywheel (`Rank <= 10` $\to$ `DAU & Core Action Surge`)**:
   - *Signal*: High-hotness keyword enters Top 10 AND complete-day DAU rises alongside `core_action` growth.
   - *Attribution*: **Organic Search Breakthrough Driving Real Utility Engagement** (high-intent search traffic).
3. **Paywall Exposure High, Zero Conversion (PPP Price Friction)**:
   - *Signal*: High `paywall_impression` and `purchase_start > 0`, while `purchase_success == 0`, with heavy user share in Tier-3/emerging markets (`IN`, `BR`, `ID`, `PK`, `VN`, `BD`).
   - *Attribution*: **Purchasing Power Parity (PPP) Price Barrier** (USD-anchored pricing exceeds local willingness to pay).
4. **PPP Localization Breakthrough (`ppp_pricing_active` + `purchase_success > 0` + `voided == 0`)**:
   - *Signal*: Localized PPP pricing active AND `purchase_success >= 1` with `0` `voidedPurchases`.
   - *Attribution*: **PPP Price Elasticity Unlocked** — transparent billing + localized pricing converted real demand cleanly.

---

## 3. Four-Dimensional ASO & Monetization Governance (Module 2)

### Dimension A: Tiered Keyword & Market Strategy
- **Tier 1 — Advantage Markets (`Best Rank <= 10`) — 100% Title Freeze**:
  - Markets currently in Top 10 MUST freeze primary title tokens (`<= 30` chars on Google Play / App Store). No frequent edits during weight climb.
- **Tier 2 — Doorstep Markets (`Rank #11 ~ #20`) — Surgical Short/Full Tuning**:
  - Markets knocking on Top 10: keep working title roots intact, front-load highest-volume local action verbs in the first 30 chars of `short_description` (`<= 80` chars), and purge untranslated English filler words from `full_description`.
- **Tier 3 — Unranked High-Population Markets (`Rank > 30` or `None`) — Native Reconstruction**:
  - Mirror local Top 3 competitor dual-intent patterns, remove off-category noise, and localize 100% of body copy into natural native phrasing.

### Dimension B: Copy Hygiene & Keyword Density
- **Metadata Source Auto-Discovery**: Audits either `docs/<target>/ASO_METADATA_DRAFT.json`, `docs/store_listing_metadata.json`, OR standard Fastlane directories (`{docs/fastlane,fastlane,android/fastlane}/metadata/android/<locale>/{title,short_description,full_description}.txt`).
- **First 167 Characters (Above-the-Fold Hook)**: Must state core product value proposition immediately without fluff.
- **Keyword Density & Noise**: Maintain **2.0% ~ 3.0% (`4~6x` occurrences)** for primary roots; strip `/` slashes from `short_description` (`<= 80` chars) so store tokenizers index adjacent roots cleanly; flag **English Noise Ratio (`>= 12%` non-technical ASCII words in non-English locales)**.
- **Zero-Risk Vertical Tail Expansion (Step 1)**: When the Default Store Listing already holds Top 2~5 on the primary head term, keep `title`, `short_description`, and existing paragraphs 100% frozen (`0` char diff), and insert 1 vertical hardware/use-case section verified via ASO World OpenAPI (`hot >= 1400`; purge `hot <= 0` chip/engineering jargon). Assert `0` occurrences of the primary head term inside the inserted section so total primary density stays locked at `5x`.

### Dimension C: Creative Asset & Custom Store Listing (CSL) Standard
- **Physically Isolated Custom Store Listings (Step 2 / Step 3)**:
  - For distinct high-intent hardware/persona clusters (`hot = 1,400 ~ 5,468+` in ASO World), create dedicated Google Play Custom Store Listings (targeting by search keyword groups and/or URL parameter `?listing=<csl-id>`).
  - **100% Full-Locale Coverage**: Generate CSL text metadata (`title <= 30`, `short_description <= 80` with `0` slashes, `full_description <= 4000` with `4~6x` golden density for the vertical primary keyword) across **all project-configured store locales** (e.g., all 16 locales, never a partial subset), archiving `csl_listings.json`, a copy-paste Markdown pack, and browser-agent submission prompts directly inside the active OpenSpec proposal directory.
- **CSL Exclusive Screenshot Specification & AI Generation Redlines**:
  1. **Single Default-Locale (`en-US`) Visual Set**: Produce `5` vertical screenshots (`1080×1920`) + `1` Feature Graphic (`1024×500`) in `en-US` only (shared across all locales in that CSL) and store exclusively in the proposal's `screenshots/en-US/` directory without zip archives or scratch files.
  2. **Zero Internal Watermarks or Page Numbers**: Strictly forbid `DESIGN SAMPLE`, `SCENE ILLUSTRATION`, `ORIGINAL APP UI`, `ARCHIVED CAPTURE`, page counters (`01 / 05`), or third-party brand trademarks/logos.
  3. **High-Clarity Active In-Phone UI**: Display sharp active scene previews inside the phone frame, explicit recording badge (`● REC 00:02:45 [1080p]`) on recording screens, active connected state (`1` device connected, `Streaming (Active)`, resolution/FPS/format) on diagnostics screens, and explicit hardware prerequisite footers on setup screens to prevent invalid 1-star reviews.
  4. **Mandatory 24-bit RGB PNG Encoding Gate**: Export and verify all PNGs as true **24-bit RGB (`mode=RGB`, `bit_depth=8`, `color_type=2`)**. Never use `quantize()` or save as 8-bit paletted PNG (`mode=P`, `color_type=3`), which causes visible color banding on dark studio gradients. Never mutate default store listing image directories.

### Dimension D: Monetization & Compliance Gate
- **Transparent Billing**: Ensure onboarding and paywall copy 100% matches actual Google Play / App Store billing terms (zero deceptive trial strings when trial is disabled); monitor `voidedPurchases == 0`.
- **PPP Alignment**: Keep emerging markets (`IN`, `BR`, `PK`, `ID`) aligned to local purchasing power (typical Lifetime / Yearly ratio `1.3x ~ 2.0x`).

### Dimension E: DAU, New Users & Cohort Retention Standard
- **Cohort Retention Spec**: Query GA4 `CohortSpec` anchored on `firstSessionDate` (`DAILY`, `cohortNthDay` offsets `0..7` for `D0, D1, D2, D3, D7`). Exclude `today` as a cohort anchor when `end_date == today`, and explicitly flag cohorts whose `D1` falls on the partial current day (`d1_partial=True`) so partial-day D1 is never compared directly against completed days.
- **Multi-Stream Splits**: When `ga4_stream_id` is empty (property-level multi-app or multi-flavor aggregation), automatically split daily `activeUsers` / `newUsers` and trailing 7-day `D0–D3` retention by `streamName`.

### Dimension F: Mandatory Four-Skill Pre-Submit Audit Gate
Before any store metadata update (`title`, `short_description`, `full_description`) is presented as ready or pushed to Google Play / App Store, execute all four complementary audits in sequence and resolve findings locally first:
1. **`aso-agent`**: execute `aso_agent.py check-copy` on all modified locales, check competitor-brand leakage and policy triggers, and explicitly separate verified network channels from unconfigured providers.
2. **`seo-audit`**: scan against `ai-writing-detection.md` (replace AI-tell em-dashes `—` with native punctuation and strip filler words), check multilingual translation quality, and flag single-word over-repetition in non-English locales.
3. **`app-store-optimization`**: benchmark character utilization (`<=30` / `<=80` / `<=4000`), verify high-volume competitor keyword coverage, and cross-check live review sentiment against listing promises.
4. **`aso`**: run the 6-dimension scorecard (Title/Short 20%, Description 15%, Visual Assets 25%, Ratings/Reviews 20%, Metadata & Freshness 10%, Conversion Signals 10% including live IAP price-range hygiene).
Always deliver local copy diffs + the consolidated four-skill audit report for user review before invoking any store upload script.

---

## 4. Evidence-Driven Optimization Recommendations & Phased Roadmap (`optimization_recommendations`)

Every `full` or `optimize` run synthesizes live rankings, metadata hygiene, release freeze state, and GA4/Play billing funnel metrics into deterministic, prioritized actions (`P0` / `P1` / `P2`) and a 3-phase execution roadmap:

1. **Window Gate (`window_gate`)**:
   - `< 72h` since `upload-metadata`: enters **Weight Climb Freeze Protection (`🔒`)** with remaining countdown hours; forbids mutating Top 10 market titles/short descriptions while preparing Tier 2/3 drafts offline.
   - `>= 72h` or no recent metadata push: enters **Iterative Window (`🟢`)**; permits targeted single-variable updates on non-Top-10 locales or paywall bottlenecks while keeping Top 10 title roots frozen.
2. **Priority Grading (`prioritized_actions`)**:
   - **P0 (Stop-Loss & Core Weight Protection)**: `voided_window > 0` billing mismatch, `purchase_start > 0 && purchase_success == 0` payment/PPP conversion block, and Top 10 market title freeze.
   - **P1 (High-ROI Growth Levers)**: `#11~#20` doorstep locales split into high-noise (`>=12%` English noise cleanup) vs. clean-copy (short-description verb front-loading), unranked market dual-root title reconstruction against local Top 1 competitors, `paywall_users >= 15 && purchase_start == 0` paywall hook tuning, and `core_action` coverage drop (`<20%` or DoD decline).
   - **P2 (Scale & Guardrail Maintenance)**: verified `purchase_success > 0 && voided == 0` top-of-funnel scaling while preserving proven UI screenshot & billing transparency standards.
3. **Three-Phase Execution Cadence (`roadmap`)**:
   - **Phase 1 (Day 1~2)**: Execute P0 stop-loss checks and enforce Top 10 freeze window.
   - **Phase 2 (Day 2~3)**: Prepare localized metadata diffs or paywall adjustments for human review.
   - **Phase 3 (Day 4+)**: Submit non-Top-10 updates independently and audit 72h rank & conversion lift.

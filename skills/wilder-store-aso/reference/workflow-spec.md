# Store Data Analytics — Standardized Multi-Project Workflow & Governance Spec

This document encodes the authoritative analytical norms, multi-source freshness rules, automated fluctuation attribution logic, and four-dimensional ASO + monetization optimization standards shared across all mobile app projects.

---

## 1. Four-Source Data Architecture & Freshness Rules

Every daily analysis reconciles up to four independent data layers configured via `--config` or `<project>/docs/aso/store-analytics.json` (gracefully skipping any unconfigured source while keeping remaining modules operational):

| Layer | Data Source | Config / Auth | Freshness & Lag | Core Metrics |
| :--- | :--- | :--- | :--- | :--- |
| **1. Keyword Hotness, Rank & Competitor Intel** | ASO World OpenAPI | `ASOWORLD_TOKEN` env, config, or local gitignored skill `.asoworld.token` (`https://asoworld.com/openApi`) | Record observation time | `/Keyword/rank` (`rank`, `hot`, 24h diff), `/Keyword/recommend` (own + Top-10 competitor keyword gap mining), `/Keyword/rankHistory` (30-day ranking curve). Missing or nonpositive heat cannot establish demand |
| **2. Global SERP & Competitors** | Google Play Live Search | Public HTTPS (`locale_configs`: `hl` + `gl`) | Check live vs cached per row | Primary & secondary query ranks across all app targets, Top 3 competitors (`pkg`, `title`, `dev`, `rating`) |
| **3. Official Store Installs** | Play Console GCS Bucket | `analytics_key_path` + `gcs_bucket` | Use the actual `latest_date` | `Daily Device Installs`, `Daily Device Uninstalls`, `Active Device Installs`, top country shares |
| **4. Daily Funnel & Voids** | GA4 Data API + Play API | `analytics_key_path`, `ga4_property_id`, `ga4_stream_id`, `play_api_key_path` | Daily GA4 rows and available Play voids | Active users, mapped events, and `voidedPurchases`. Verify paid orders separately |

### Mandatory Data Hygiene Rules
1. **Partial days and scope**: Apply the [reporting template](../templates/daily-report-template.md) before comparing dates or presenting automated results. Check `is_partial_end_day` against the property's calendar. Today's daily total is provisional. Use a separate real-time query for a rolling minute window.
2. **GCS Lag Labeling**: Never compare GCS's latest row directly against today's GA4 DAU as if they share the same date. Always display GCS's exact `latest_date`.
3. **Configurable Event Mapping & Metadata Check**: Each project maps its canonical GA4 events via `event_mapping` (`app_open`, `core_action`, `paywall_impression`, `purchase_start`, `purchase_cta`, `purchase_success`, `sub_purchase_success`, plus optional `purchase_error_dim`, `purchase_dispatch_event`, `billing_diagnostic_event`, `billing_stage_dim`, `billing_code_dim`, `billing_subcode_dim`). Before grouping by optional diagnostic dimensions, check GA4 `metadata` to flag unregistered custom dimensions explicitly rather than conflating missing Admin definitions with zero failures. Never conflate user in-app utility completion (`core_action`) with Firebase `app_remove` (app uninstallation).
4. **Snapshot Immutability**: Live SERP runs write to `<project>/temp/aso/snapshots/serp_snapshot_YYYYMMDD_HHMMSS.json` and update `latest_serp.json` (with read-only fallback to legacy `<project>/docs/aso/snapshots/` if present). Historical baseline files (`serp_baseline_*.json`) are strictly read-only unless explicitly created as a new dated baseline.

---

## 2. Automated Fluctuation Attribution Decision Tree (Module 3)

### Evidence

仅 DAU 增长且无来源数据时不得断言搜索驱动。

- 先记包名、商店、国家、语种、版本、时区、实际生效时间和数据截至日。按配置核对 GA4 property 与 streamId 的应用及平台映射。自定义查询也要带目标流过滤，逐流抽查结果。总览和明细流不一致时分列。无流配置可保留属性汇总，无法拆分时不得推断单端结果。
- 按同一市场、同一词对比等长且星期结构一致的完整窗口。列每词排名、覆盖分母及缺测项。best_rank 只代表最佳词。竞品累计安装、热度指数、搜索量和本应用新增分别列示。热度缺失不代表没有需求。
- 对照商店搜索访客、安装、GA4 首次打开、核心操作、发起购买、成功事件、商店订单和退款。逐项注明人数、次数、人日和去重口径。total_purchases_window 是两类成功事件每日取较大值再求和的代理指标。按订单号去重关联扣款及退款，区分部分退款、测试、续订。无法关联就分别报告，缺数不填零。
- 按首次使用日期分新老用户，比较相同成熟期的新客付费率和每新增净收入，列分子、分母及样本限制。核查版本、试用、渠道、价格和节假日变化。发起无成功先查回传、取消、商品可用性和错误。没有关键词到订单的关联证据时，排名上涨与成交变化只能并列观察，不能断言某词用户不付费或定价已生效。
- 提审后 72 小时内排名提升，保持原有 48–72 小时观察保护，单列提审与上线日期。按市场给出直接试投、修订后试投、保留线上三组，列控制组、观察期、事先约定的回滚指标及原稿。优先小范围或独立 CSL 验证，避免同时改价、改图和改文案。无授权只交付建议。

## 3. Four-Dimensional ASO & Monetization Governance (Module 2)

### Dimension A: Tiered Keyword & Market Strategy
- **Tier 1 — Advantage Markets (`Best Rank <= 10`) — Freeze Discipline**:
  - Markets solidly in **Top 5 (`<= 5`)** MUST enforce **100% full-listing freeze** (`title`, `short_description`, `full_description`) during broad multi-locale rewrites so top-ranked anchors are never disturbed.
  - Markets in **`#6 ~ #10`** MUST freeze working primary title roots (`<= 30` chars on Google Play / App Store) unless fixing a verified typo, stray foreign token, or missing local root; prioritize short/full description upgrades backed by Top-10 competitor `/Keyword/recommend` gaps.
- **Core Acquisition Positioning vs. Retention Utilities Rule**:
  - Keep `title` (`<= 30`), `short_description` (`<= 80`), and `store-analytics.json` core keyword monitors strictly focused on the app's **primary acquisition category** (e.g., batch uninstaller). Secondary utilities added for retention (e.g., large file/photo cleanup or speed test) MUST NOT appear in titles or short descriptions unless the user explicitly approves a category pivot; mention them concisely in a single sentence in the second half of `full_description` only.
- **Full Live-Locale Sync Before Multi-Locale Optimization**:
  - Before optimizing listings after locale expansion, fetch the store's live locale list first, sync `locale_configs` in `store-analytics.json` to cover **all live locales**, and run live SERP across every live locale so newly expanded Top-5 markets are frozen rather than overwritten.
- **Tier 2 — Doorstep Markets (`Rank #11 ~ #20`) — Surgical Short/Full Tuning**:
  - Markets knocking on Top 10: keep working title roots intact, front-load highest-volume local action verbs in the first 30 chars of `short_description` (`<= 80` chars), and purge untranslated English filler words from `full_description`.
- **Tier 3 — Unranked High-Population Markets (`Rank > 30` or `None`) — Native Reconstruction**:
  - Mirror local Top 3 competitor dual-intent patterns, remove off-category noise, and localize 100% of body copy into natural native phrasing.
- **Unranked / Rank-Drop Monitoring Sanity Gate**:
  - Before treating any locale as unranked/dropped or proposing title/copy edits, inspect the locale's current live `title` and run a live SERP check on its actual primary keywords first. Rule out stale monitoring queries in `store-analytics.json` (e.g., leftover experiment keywords after a pivot) before recommending any store copy mutation.
- **Locale Coverage & Expansion**: Unconfigured territories fall back to the store's default locale (typically `en-US`). Expand into additional locales selectively in batches prioritized by `existing organic traffic × local purchasing power (ARPU) × native keyword gap`, rather than blind bulk translation across all territories.
- **Title-Demotion Cross-Field Fallback**: Before intentionally removing any ranked keyword from `title`, verify that the exact phrase still appears in `short_description` and `full_description` (unless explicitly retired) so its search ranking does not cliff-drop to unranked.

### Dimension B: Copy Hygiene & Keyword Density
- **Canonical Multi-Locale Title Structure & Cross-Field Zero-Duplication Rule**:
  1. **Unified `<Primary Name>: <Differentiated Non-Repeating Subtitle>` Pattern**: Across all non-frozen locales, `title` (`<= 30` chars) MUST place the **product brand / local primary category head noun** before the colon (`:`), followed by **standalone high-intent single words carrying the core differentiator modifier** (e.g., `Batch` / `批量` / `一括` / `em Lote` / `Пакетно` + core action/target). Never invert (`Subtitle: Name`), omit the primary noun in favor of bare verb phrases, or drop the core differentiator modifier.
  2. **Zero Internal Word/Stem Duplication in `title`**: Never repeat exact words, singular/plural stems (e.g., `App` + `Apps`), or two-character CJK roots inside a 30-char title.
  3. **Zero Primary Keyword Repetition Between `title` and `short_description` + Immediate Fallback**: `short_description` (`<= 80` chars) MUST NOT parrot `title` head keywords; front-load complementary action synonyms and secondary high-volume category roots. Whenever the 30-char budget squeezes a generic target noun (e.g., `Apps` / `Aplicaciones` / `Приложений`) out of `title` to preserve `<Primary Name> + <Core Differentiator (Batch)> + <Action>`, immediately anchor that exact target noun in the first 1–2 words of `short_description` so combined `Title + Short` indexing stays complete.
- **Metadata Source Auto-Discovery**: Audits either `docs/<target>/ASO_METADATA_DRAFT.json`, `docs/store_listing_metadata.json`, OR standard Fastlane directories (`{docs/fastlane,fastlane,android/fastlane}/metadata/android/<locale>/{title,short_description,full_description}.txt`).
### Listing validation

1. 先确定默认详情或独立 CSL、目标语种、只审查或允许本地改稿。按 language 对齐改前线上快照、磁盘原稿与候选，保留三者及逐语种差异。全量以已核实的线上语种集为准，不能按本地目录数缩减。缺失时先从同一详情可信快照恢复到隔离草稿，不覆盖未提交改动。没有基线时只能声明检查了本地范围。分批时仅对同一批次的独立目录和快照比对。
2. 将保留词、替换词、禁用词及适用字段按语种列明。明确要求移除时检查三个字段全文及本地别名。仅调整主打时可在后文保留相关次要用途。复核标题、短描、首段及前 167 字符的卖点、硬件前提、付费边界和后文一致性。用本地搜索证据核对词序及同义词，保留必要技术缩写。逐词统计次数供审校，勿按统一密度填词。英文杂音率只用于定位复查。
3. 默认检查上限。自然表达、保留词和事实准确性优先。中日韩标题可先试 18–24 字符，按实际设备检查截断，正文合并重复场景。仅明确要求占满且不冲突时逐字段精确达标，标题和短描用自然短语重写，长描用完整的场景、操作、兼容限制和排障段落调整长度。逐句复核，不截断、不堆词、不用空白或不可见字符补位。与冻结冲突时单列本地候选和线上保留稿。无法自然满足则报告差值并停止提交。
4. 从项目根运行以下只读检查，使用 Python 3.9+ 标准库。SKILL 指向本技能根目录。快照为 JSON 数组，基线至少含 language，候选每行含 language、title、shortDescription、fullDescription。其他来源在隔离目录转换后核对原件。

```bash
python3 "$SKILL/scripts/check_listing.py" --metadata-dir docs/fastlane/metadata/android
# 仅在有对应要求和快照时使用这些可选参数，替换示例路径与禁词
python3 "$SKILL/scripts/check_listing.py" --metadata-dir docs/fastlane/metadata/android \
  --baseline before.json --candidate after.json --exact --exclude retired-term
```

#### 按语种保护主词与付费说明

- 先对照可信快照和逐词排位，记录必须保留的完整本地主词。不能为塞入通用词而截短单词、引入歧义或擅自改成英文。空间不足时，优先保留已验证的原标题，把次要意图自然移至短描述。英文替代须有当地证据或明确批准。逐语种记录例外、依据及最终字段。
- 检查标题与正文小节名，去掉纯装饰的 `&`、`|`、`+`、`/`，保留合乎语法的冒号、复合词连字符和本地标点。技术名、品牌和单位可能需要符号，不做机械全局替换。仅在明确全字段禁用时逐个传 `--exclude '&'` 等，参数须加引号。
- 短描述突出核心用途，不暗示付费功能免费。若上一版提前出现套餐名，按本次要求决定是否移至正文首段，明确具体功能、付费条件和试用资格。必要限定不可因追求转化被隐藏。核对权益入口、试用限制及诊断数据处理。正文过短可补使用场景、操作和排障。篇幅、词频和套餐名位置只按项目约定验收，不推断特定次数或符号能改变排名。
- 全语种共同词用可重复的 `--require-title TERM`，忽略大小写，两侧不能紧邻 ASCII 字母或数字。存在例外时，将有差异的条件逐语种写入本地 UTF-8 JSON，避免全局条件与例外冲突。以一个笔记应用为例，以下仅演示字段，替换为实际批次规则。

```json
{
  "fr-FR": {
    "title": {"freeze": true, "require": ["Bloc-notes"], "exclude": ["&", "|"]},
    "short_description": {"require": ["notes"], "exclude": ["Plus"]},
    "lead": {"require": ["Plus"]},
    "full_description": {"length": [300, 1800], "counts": {"notes": [2, 5]}}
  },
  "de-DE": {"title": {"require": ["Notizbuch"]}}
}
```

```bash
python3 "$SKILL/scripts/check_listing.py" --metadata-dir docs/fastlane/metadata/android \
  --baseline before.json --candidate after.json --rules listing-rules.json
```

- 可选规则与全局参数叠加。未列语种仍执行原有检查。用基线检查全量覆盖，另核对每个例外是否出现在输出的 `checks` 中。`freeze` 仅用于标题，须有对应基线原文，含换行逐字比较。`lead` 截至首个空行，单换行不分段。前 167 字符仍单独走读。
- `require` 列表须全部命中，`exclude` 列表须全部缺席。两者和 `counts` 按大小写折叠后的非重叠字面匹配计数，词项以英数字开头或结尾时，该侧不能紧邻 ASCII 英数字。无自动分词、词形还原或同义替换。全局 `--exclude` 仍按子串。长度与次数均用闭区间，检查实际命中位置和语义，尤其是混排、否定句与试用条件。
- 若规则语种不在目录中、字段拼错、键重复、区间无效或冻结缺基线，退出 2，先核对项目和快照再重跑。退出 1 时按语种纠正文案或还原冻结字段，重新生成候选并完整复验。不得直接去掉保护项来获得通过。

输出 JSON 列出覆盖差异、各字段字符数、UTF-16 单元数和问题。默认去除外围空白计数，按 UTF-16 上限保守检查。精确模式还要求码点数达标且无外围空白。候选逐字比对含换行。禁词为不区分大小写的子串，可重复指定。退出 0 表示结构通过，1 表示文案或覆盖差异，2 表示输入错误。核实误报、修正来源再重跑，保留原稿。仍需主文件四项审校与人工核验，不等于商店已接收。

回归示例：短但合法的旧稿默认通过、精确模式失败。删掉基线语种、替换等长字符或正文残留禁词均须失败。冻结标题等长改词、完整主词被缩写、套餐名仅在第二段出现时，上述相应规则须失败。恢复原词和首段说明后通过。未配规则的其他语种保持原判定。

### Dimension C: Creative Asset & Custom Store Listing (CSL) Standard
- **Physically Isolated Custom Store Listings (Step 2 / Step 3)**:
  - For distinct high-intent hardware/persona clusters, create dedicated Google Play Custom Store Listings (targeting by search keyword groups and/or URL parameter `?listing=<csl-id>`).
  - **100% Full-Locale Coverage**: Generate CSL text metadata (`title <= 30`, `short_description <= 80` with `0` slashes, `full_description <= 4000`) across **all project-configured store locales** (e.g., all 16 locales, never a partial subset), archiving `csl_listings.json`, a copy-paste Markdown pack, and browser-agent submission prompts directly inside the active OpenSpec proposal directory.
- **CSL Exclusive Screenshot Specification & AI Generation Redlines**:
  1. **Single Default-Locale (`en-US`) Visual Set**: Produce `5` vertical screenshots (`1080×1920`) + `1` Feature Graphic (`1024×500`) in `en-US` only (shared across all locales in that CSL) and store exclusively in the proposal's `screenshots/en-US/` directory without zip archives or scratch files.
  2. **Zero Internal Watermarks or Page Numbers**: Strictly forbid `DESIGN SAMPLE`, `SCENE ILLUSTRATION`, `ORIGINAL APP UI`, `ARCHIVED CAPTURE`, page counters (`01 / 05`), or third-party brand trademarks/logos.
  3. **High-Clarity Active In-Phone UI**: Display sharp active scene previews inside the phone frame, explicit recording badge (`● REC 00:02:45 [1080p]`) on recording screens, active connected state (`1` device connected, `Streaming (Active)`, resolution/FPS/format) on diagnostics screens, and explicit hardware prerequisite footers on setup screens to prevent invalid 1-star reviews.
  4. **Slot 1–3 High-Density & Framed Real-Capture Composition**: Never spend multiple top-3 above-the-fold screenshot slots on minor visual variants of the same feature (e.g., 3 skins/themes across Slots 1–3); composite multi-style variety into a single hero showcase so Slots 1–3 each communicate a distinct core value proposition. Wrap crisp real-device UI captures inside a clean device frame paired with benefit headline/subtitle typography and brand-cohesive art backdrops—never bare unframed screenshots or generic flat templates.
  5. **Mandatory 24-bit RGB PNG Upload & Post-Publish WebP Archival Lifecycle**: Store uploads (`fastlane supply` / `deliver` / ASC) MUST receive true **24-bit RGB PNG (`mode=RGB`, `bit_depth=8`, `color_type=2`)** (never `quantize()` or 8-bit paletted `mode=P`, `color_type=3`; or sRGB `4:4:4` JPEG `quality=90` if JPEG is explicitly chosen). To prevent multi-locale store PNGs from bloating Git repositories, archive Fastlane image dirs in Git as SHA-deduplicated `.webp` encoded with Google `libwebp` (`cwebp -q 75 -m 6`, matching Android Studio's Convert to WebP defaults) using `scripts/store_assets_webp.py`:
     - **Before upload**: `python3 "$SKILL/scripts/store_assets_webp.py" restore` (verifies `bit_depth=8, color_type=2` and exact pixel dimensions before replacing `.webp`).
     - **After verified upload & readback**: `python3 "$SKILL/scripts/store_assets_webp.py" compress [--backup-dir temp/store-kit-png]` (verifies `WEBP` format and identical pixel dimensions before removing `.png`, optionally archiving lossless PNGs under gitignored `temp/`). Never mutate default store listing image directories without explicit approval.

### Dimension D: Monetization & Compliance Gate
- **Transparent Billing**: Ensure `onboarding-optimization` and `paywall-optimization` copy 100% matches actual Google Play / App Store billing terms. Check trial availability, actual charges and refunds independently, aligning timezone boundaries across `Play Sales` (UTC), `App Store Sales` (`America/Los_Angeles`), and GA4 property days. An empty voids response cannot confirm billing accuracy.
- **PPP Alignment**: Keep emerging markets (`IN`, `BR`, `PK`, `ID`) aligned to local purchasing power (typical Lifetime / Yearly ratio `1.3x ~ 2.0x`).

### Dimension E: DAU, New Users & Cohort Retention Standard
- **Cohort Retention Spec**: Query GA4 `CohortSpec` anchored on `firstSessionDate` (`DAILY`, `cohortNthDay` offsets `0..7` for `D0, D1, D2, D3, D7`). Exclude `today` as a cohort anchor when `end_date == today`, and explicitly flag cohorts whose `D1` falls on the partial current day (`d1_partial=True`) so partial-day D1 is never compared directly against completed days.
- **Multi-Stream Splits**: When `ga4_stream_id` is empty (property-level multi-app or multi-flavor aggregation), check `daily_rows[].streams` and `retention.by_stream`. The latter can supply recent D0/D1 by stream name. Validate the stream ID mapping and query each stream separately for D2/D3/D7 or funnel details.

### Dimension F: Mandatory Four-Skill Pre-Submit Audit Gate
Before any store metadata update (`title`, `short_description`, `full_description`) is presented as ready or pushed to Google Play / App Store, execute all four complementary audits in sequence and resolve findings locally first:
1. **`aso-agent`**: execute `aso_agent.py check-copy` on all modified locales, check competitor-brand leakage and policy triggers, and explicitly separate verified network channels from unconfigured providers. When invoking `check-copy` per locale, supply a single-locale `variants` payload matching `context.target.language` with `platform="android"`, `store="google_play"`, and an ISO-2 `country` code (mapping regional tags like `es-419 -> MX`).
2. **`metadata-optimization` + `pstack-unslop`**: eliminate internal word/stem cannibalization across `title` and `subtitle` / `short_description`, strip non-Latin English noise and AI writing tells (replace AI-tell em-dashes `—` with native punctuation and strip filler words), check multilingual translation fluency, and flag single-word over-repetition in non-English locales.
3. **`app-store-optimization` + `android-aso`**: benchmark character utilization (`<=30` / `<=80` / `<=4000` on Play; `<=30` / `<=30` / `<=100` Unicode chars on iOS), verify high-volume competitor keyword coverage, and cross-check live review sentiment against listing promises.
4. **`aso` + `aso-audit`**: run the multi-dimension evidence-cited ASO health scorecard (Title/Short, Description, Visual Assets, Ratings/Reviews, Metadata & Freshness, Conversion Signals including live IAP price-range hygiene).
Always deliver local copy diffs + the consolidated four-skill audit report for user review before invoking any store upload script.

### App Store Connect (iOS / iPadOS) ASO & Submission Rules
- **Unicode Character Limits (Never UTF-8 Bytes)**: Count `name` (`<= 30`), `subtitle` (`<= 30`), `keywords` (`<= 100`), `promotionalText` (`<= 170`), and `description` (`<= 4000`) by **Unicode characters**, never UTF-8 byte length. Counting bytes truncates CJK, Cyrillic, Arabic, Thai, and Indic `keywords` to ~35–50 chars and wastes half the search index budget.
- **No Cross-Platform Vocabulary Leakage**: Never mirror Android-specific terms (`Android`, `Google Play`, `OTG`) into App Store metadata or screenshots; adapt hardware phrasing to Apple platform terms (e.g., `USB-C`, `UVC`, `iPadOS`).
- **Version Review Lock**: `name`, `subtitle`, `keywords`, and `description` cannot be edited while an App Store version is in `WAITING_FOR_REVIEW` or `IN_REVIEW` (only `promotionalText` is editable live). Stage changes locally for the next `PREPARE_FOR_SUBMISSION` version unless the user authorizes withdrawing review.
- **China Mainland MIIT ICP App Name Lock**: For apps distributed in China Mainland with an MIIT ICP filing, changing `name` (in `zh-Hans` or `primaryLocale`) can block submission with `HTTP 409 STATE_ERROR.ICP_NUMBER_MIIT_APP_NAME_MISMATCH`. Check prior release records and live `appInfoLocalizations` first, and treat ICP-bound names as frozen unless the user explicitly updates the filing.
- **ASC REST API Build Query Quirk**: `GET /v1/apps/{app_id}/builds?filter[version]=...` fails with `HTTP 400 PARAMETER_ERROR.ILLEGAL`. Query `GET /v1/builds?filter[app]={app_id}&filter[version]={build_number}` instead.
- **Screenshots**: Follow the unified `scripts/store_assets_webp.py` lifecycle (`restore` to true 24-bit RGB `.png` before uploading to ASC, `compress` back to `.webp` after verified upload), verify screenshot visuals match the caption and active UI state, and confirm every uploaded asset reaches `COMPLETE` via readback before submitting.

### Pre-Publish Snapshot, Readback & Rollback Gate
1. **Live Full-Locale Pre-Publish Snapshot**: Immediately before pushing any Play or App Store Connect metadata update, fetch and archive a live snapshot of **all currently live locales** directly from the store API. Never assume local Git history covers every live locale.
2. **Pre-Publish Asset Restore (When Archived as WebP)**: Run `store_assets_webp.py status`; if Fastlane store graphics are stored as `.webp`, run `store_assets_webp.py restore` before invoking `supply` / `deliver` so uploads receive verified 24-bit RGB `.png` files.
3. **Independent Post-Publish Readback**: After committing a Play Edit or syncing an ASC version, open a fresh read-only request (new read-only Play Edit or fresh ASC GET) to verify 100% locale text match (and `COMPLETE` asset state for screenshots). Treat transient `HTTP 503` when deleting a read-only Play verification edit as non-fatal (uncommitted edits expire automatically server-side).
4. **Post-Publish Asset Re-Compression & Rollback Evidence**: After upload and readback pass, run `store_assets_webp.py compress` (`cwebp -q 75 -m 6`) to re-archive Fastlane `.png` assets into `.webp` before Git commit. Record the store Commit/Version ID, live locale count, snapshot path, and rollback procedure/script in the active change record, explicitly noting when snapshots or lossless PNG backups are saved under gitignored `temp/` vs. committed `docs/`.

---

## 4. Evidence-Driven Optimization Recommendations & Phased Roadmap (`optimization_recommendations`)

Treat `optimization_recommendations` as candidate actions. Before presenting them, verify source status, sample size, baseline, and release history. Cached bundles and missing upload history cannot establish a live change window. The following gates guide analysis only. Store changes still require explicit approval.

1. **Window Gate (`window_gate`)**:
   - `< 72h` since `upload-metadata`: enters **Weight Climb Freeze Protection (`🔒`)** with remaining countdown hours; forbids mutating Top 10 market titles/short descriptions while preparing Tier 2/3 drafts offline.
   - After a verified 72-hour observation window or a confirmed absence of recent metadata changes, consider one change at a time outside the Top 10. Unknown release history remains unverified.
2. **Priority Grading (`prioritized_actions`)**:
   - **P0 (Stop-Loss & Core Weight Protection)**: Investigate returned voids or starts without recorded success. Check event filters, cancellations, product availability and order evidence before attributing a payment failure or price issue. Protect established titles during observation.
   - **P1 (High-ROI Growth Levers)**: `#11~#20` doorstep locales split into high-noise (`>=12%` English noise cleanup) vs. clean-copy (short-description verb front-loading), unranked market dual-root title reconstruction against local Top 1 competitors, `paywall_users >= 15 && purchase_start == 0` paywall hook tuning, and `core_action` coverage drop (`<20%` or DoD decline).
   - **P2 (Scale & Guardrail Maintenance)**: Consider a limited growth test only after checking paid outcomes, refund coverage and acquisition quality. Success events alone do not justify scaling.
3. **Three-Phase Execution Cadence (`roadmap`)**:
   - **Phase 1 (Day 1~2)**: Execute P0 stop-loss checks and enforce Top 10 freeze window.
   - **Phase 2 (Day 2~3)**: Prepare localized metadata diffs or paywall adjustments for human review.
   - **Phase 3 (Day 4+)**: Submit non-Top-10 updates independently and audit 72h rank & conversion lift.

# Store Review Sync & ASO-Friendly Reply SOP

Standard operating procedure for pulling full-history Google Play + App Store reviews, rewriting or drafting high-EQ ASO-friendly developer replies, archiving daily logs to `<project>/docs/comment/comment.txt`, and optionally publishing authorized replies via official APIs.

## 1. Three-Source Data Collection & Deduplication

Never rely on Google Play Developer API `reviews.list` alone for full-history audits — it only returns reviews created or modified within roughly the last 7 days. Always merge all configured sources via `scripts/reviews_sync.py`:

| Source | Coverage | Writable via API? | Key Quirk |
| --- | --- | --- | --- |
| **Google Play GCS (`reviews/reviews_<pkg>_YYYYMM.csv`)** | Full monthly history (text reviews + star-only ratings) | No (historical) | Files are often **UTF-16** with BOM; decode UTF-16 first when BOM `\xff\xfe`/`\xfe\xff` is present, else UTF-8-SIG. Extract `reviewId` from `Review Link`. |
| **Google Play Developer API (`reviews.list`)** | Recent (~7 days) reviews | **Yes** (`reviews.reply`) | Authoritative latest text & developer reply; overrides GCS row on `reviewId` collision and marks `api_writable=true`. `Reviewer Language` metadata can diverge from actual review text (e.g., `no`/`de` user writing English) — always detect language from the review body. |
| **App Store Connect API (`v1/apps/<id>/customerReviews?include=response`)** | Full history for configured iOS/iPadOS app | **Yes** (`POST v1/customerReviewResponses`) | `POST /v1/customerReviewResponses` is a native **upsert** (creates or replaces an existing response cleanly; do not use `PATCH` or delete-then-create). `territory` reflects storefront region, not guaranteed review language — always match the actual language of the review text. Configure optional `asc_key_path` / `asc_app_id` in `store-analytics.json` when multiple apps share one Apple Developer account. |

- **Deduplication**: Key Android text reviews by `reviewId` (keeping the latest `updated_at` and preferring Play API fields when present). Keep star-only ratings without text as separate records keyed by timestamp + device + star rating.
- **Star-only ratings**: Google Play does not support developer replies on star-only ratings without text. When the user requests full coverage, archive them under each date with a clear note rather than dropping them silently.

## 2. ASO-Friendly Reply Guidelines

When rewriting existing replies or drafting new replies:

1. **Preserve truth & existing commitments**:
   - Ground every rewritten reply in the facts, troubleshooting steps, and real shipped capabilities from the existing reply or verified app behavior.
   - Never fabricate unreleased features or fake discounts.
   - Remove policy-risky advice (e.g., never instruct users to switch Google Play country/region to exploit PPP pricing).
2. **Match the user's actual review language**:
   - Check the language of the review body itself (not only `Reviewer Language` or `territory` metadata).
   - Never reply in Chinese to English/German/Spanish/Russian/Arabic/etc. reviews.
3. **Structure (Empathy → Solve → ASO Keywords → Warm 5-Star Nudge)**:
   - **Empathy & Thanks**: Warmly thank 5★ users or sincerely apologize to 1–4★ users.
   - **Active Problem Solving (1–4★)**: Give concrete next steps (e.g., check settings, update to latest version, send diagnostics/details via in-app feedback/email; remind users to mask personal/payment info in screenshots).
   - **Natural ASO Keyword Integration**: Weave 2–4 localized core keywords from `<project>/docs/aso/store-analytics.json` (`core_keywords` / `locale_configs`) naturally into the sentence — no robotic keyword stuffing.
   - **Friendly Tone & Emojis**: Include 1–3 warm, natural emojis (e.g., `😊`, `🙏`, `🛠️`, `✨`, `⭐`) so the reply feels human and reassuring.
   - **Polite 5-Star Request**: For 1–4★ reviews, gently ask the user to consider updating to 5 stars once the issue is resolved; for 5★ reviews, express gratitude and invite future suggestions.
4. **Hard Platform Character Limits**:
   - **Google Play**: strictly **≤ 350 characters** (enforced by `reviews_sync.py --validate-replies`).
   - **App Store**: API allows up to 5970 characters, but keep replies concise (~180–350 characters) for readability.

## 3. Standard Deliverable, Publish Gate & Post-Publish Readback

1. **Snapshot & render locally first**:
   - Pull all sources read-only via `reviews_sync.py --export-raw temp/reviews_raw.json` (this file also serves as the pre-publish rollback snapshot of all original `existing_reply` values).
   - Prepare a rich replies JSON (`{review_id: {"reply": "...", "reply_zh": "...", "user_text_zh": "..."}}`), then validate and render `<project>/docs/comment/comment.txt` in one command:
     ```bash
     uv run ~/.agents/skills/wilder-store-aso-work-flow/scripts/reviews_sync.py \
       --raw-json temp/reviews_raw.json \
       --replies-json temp/replies.json \
       --render-txt docs/comment/comment.txt
     ```
   - Every non-Chinese review must include **both the target-language reply (for publishing) and a Chinese translation side-by-side** (plus Chinese gloss of the user's review) so reviewers can audit effortlessly.
2. **Production publish gate**: Never call `--publish <replies.json> --confirm` without explicit user approval after reviewing `docs/comment/comment.txt`. Remember that Android reviews older than ~7 days (`api_writable=false`) cannot be updated via Play API and must be updated manually in Google Play Console if desired.
3. **Post-publish independent readback & propagation disclosure**:
   - `--publish <replies.json> --confirm` automatically runs an independent read-only readback (`verify_readback`) across Play API + App Store Connect to confirm `N/N matched verbatim` (also runnable standalone via `--verify-readback <replies.json>`).
   - Clearly disclose to the user that while API readback is immediate, App Store storefront display typically takes minutes to a few hours to refresh publicly.

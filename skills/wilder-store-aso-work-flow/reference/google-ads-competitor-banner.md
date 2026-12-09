# Google Ads Competitor In-App Banner Acquisition SOP

Standardized, project-agnostic playbook for placing display banner ads inside competitor mobile apps via Google Ads, grounded in real-world revenue data, account/compliance guardrails, and post-launch ROI verification.

> **Scope**: Applies to any Android (Google Play) or cross-platform mobile app project seeking targeted paid acquisition inside competitor apps that monetize via Google AdMob / Google Mobile Ads. Always replace `<...>` placeholders from the active project's own configuration, store metadata, and order/finance exports.

---

## 1. Pre-Flight Checks: Verify Ad Source & Attribution

Before creating a campaign, confirm both traffic availability and install tracking:

1. **Verify Competitor Ad Network**:
   - Check each target competitor package on AppBrain (`Libraries / Ad Networks`) or inspect `<competitor-domain>/app-ads.txt`.
   - Only apps integrating **Google AdMob / Google Mobile Ads** (typically free, ad-supported editions — skip paid ad-free Pro editions) can receive bids from Google Ads Display placements.
   - If a primary competitor uses AppLovin MAX / Unity Ads / Mintegral / Pangle exclusively, target it through that network or a bundle-whitelist DSP instead.
2. **Verify Attribution & Build UTM Landing URL**:
   - Link **Google Play** and **Firebase (GA4)** under Google Ads `Tools -> Data Manager / Linked accounts` (or configure an MMP such as Tenjin / AppsFlyer / Adjust for multi-channel or iOS tracking).
   - Construct an encoded Google Play `referrer` UTM URL so Play Console `User acquisition` isolates installs from this campaign:
     ```text
     https://play.google.com/store/apps/details?id=<app_package_id>&referrer=utm_source%3Dgoogle_display%26utm_medium%3Dbanner%26utm_campaign%3D<campaign_tag>
     ```
3. **Set a High-Intent Control Benchmark (Recommended)**:
   - In-app banners carry higher accidental-tap rates than store search. When budget allows, run a parallel **Google App Campaign (UAC / tCPI)** on Android or **Apple Search Ads (ASA)** on iOS to benchmark true CPI and retention against Display placements.

---

## 2. Google Ads Account & Billing Unblock Checklist

Use these recovery branches when onboarding or unlocking billing:

| Symptom / Blocker | Root Cause | Recovery Action |
| :--- | :--- | :--- |
| Billing page shows `"您的账号访问权限级别不涵盖结算信息"` / `"Access level doesn't include billing"` and clicking **Fix it** only flashes | (1) Account is `(Closed / Cancelled)`; (2) Multi-Google-account session collision; (3) User has `Standard` role or belongs to an MCC; (4) Google Payments Profile (`pay.google.com`) lacks user | Check top-right account menu first. If `(已关闭 / Closed)`, go to `Admin -> Preferences -> Account status` to reactivate. If it says **cannot be reactivated**, click **`+ Create new Google Ads account`** directly. Otherwise test in Incognito with the single admin email, check `Admin -> Access and security` (`Users` & `Managers`), or add the user as Admin in `pay.google.com -> Settings -> Manage payments users`. |
| New account creation forces a Smart Campaign wizard with no **Skip** button | Guided onboarding flow defaults to Smart Mode | If a bottom **Skip campaign creation** / **Switch to Expert Mode** link exists, click it. Otherwise enter the app name and store URL, pick the lowest budget to finish billing setup, and **immediately pause the auto-created campaign** upon entering the full dashboard. |
| Account setup pre-fills a foreign billing country (e.g., proxy exit region) | Auto-detected from VPN/proxy IP; **country, time zone, and currency are immutable after creation** | **Never click Continue blindly.** Billing country MUST match the issuing country of your payment card and future Advertiser Verification ID/business license. Mismatches trigger `Suspicious Payments` suspensions. |
| Expected billing country (e.g., Mainland China) is missing from the dropdown | Search/sorting difference or regional self-serve restriction | Type the English name (`China`) or localized variant (`中国大陆`). If self-serve creation genuinely omits the country, do **not** bind a domestic card under a mismatched country — either use an authorized regional agency account or matching local banking + legal verification documents. |

---

## 3. Data-Driven Targeting Decisions (Before Touching Campaign Settings)

Derive country, language, and schedule settings from **actual project order/finance records** (e.g., Play Console sales CSV / order exports) rather than intuition:

1. **Country Selection (Strict Tier Separation)**:
   - Aggregate net paid orders (excluding refunds), pre-tax USD revenue, revenue share, and average order value (AOV) by buyer country.
   - **Never select `All countries and territories`**: Display CPC algorithms automatically drain 80%+ of budget into low-CPC emerging markets with low AOV, starving Tier-1 markets.
   - Group **high-AOV Tier-1 markets** (e.g., top revenue/AOV countries from project sales data) into the primary campaign; test high-volume/low-AOV emerging markets only in a separate campaign with lower CPC caps.
   - Expand **`Location options`** and switch from default `Presence or interest` to **`Presence: People in or regularly in your included locations`**.
2. **Language Setting**:
   - Clear pre-selected single language tags (leave as **`All languages`**) when targeting multi-language Tier-1 countries or high-AOV regions with diverse device UI languages, so qualified users inside competitor apps are not excluded by OS language.
3. **Ad Schedule (Audit Order Timestamps First)**:
   - Convert paid order timestamps to buyers' local time and day-of-week before restricting hours.
   - Utility/hardware/consumer apps frequently convert heavily on **weekends and evening after-work hours**, and multi-timezone Tier-1 campaigns span 9+ hours naturally.
   - Because in-app placement ads only serve when a user actively opens a competitor app (zero opens = zero spend), keep **`All day`** as the default unless post-launch data proves a low-quality time window.
4. **Device & OS Guardrail (Android Play Campaigns)**:
   - Expand **`More settings -> Devices`** -> **`Set specific targeting for devices`**.
   - Check only **Mobile phones** and **Tablets** (uncheck Computers & TV screens), and restrict **Operating systems** strictly to **Android**.
5. **EU Political Ads Declaration**:
   - When targeting any EU country, select **`No, this campaign doesn't have EU political ads`** (required field).

---

## 4. Campaign Setup Step-by-Step (Prevent Budget Leakage)

1. **Goal & Campaign Type**:
   - Goal: **`Create a campaign without a guidance`** (do **not** select `App promotion`, which forbids manual competitor app placement targeting).
   - Type: **`Display`**.
   - *UI Quirk*: If the form shows a red error requiring at least one conversion goal on a brand-new account, click **`Add goal`** and pick a temporary placeholder (e.g., `Engagement`) to advance — bidding will still be switched to click-based on the next screen.
   - Business website: paste the encoded UTM Play Store URL from Section 1.
2. **Budget & Bidding (Never Keep Default `Maximize conversions`)**:
   - On new accounts without active conversion tracking, default `Maximize conversions` causes either zero impressions or erratic overspending.
   - Click **`Or, select a bid strategy directly (not recommended)`** -> choose **`Maximize clicks`** and check **`Set a maximum cost per click bid limit`** (or `Manual CPC` with eCPC unchecked).
   - Start conservatively for a 3–7 day test: daily budget around **\$7–\$15 USD equivalent**, initial max CPC cap around **\$0.10–\$0.15 USD equivalent** for Tier-1 markets (adjust upward only if 24h impressions remain near zero).
3. **Batch Competitor App Placement Targeting**:
   - Go to **`Targeting -> Add targeting -> Placements -> Enter`** tab.
   - Paste target competitor packages one per line using exact placement syntax:
     - Android: `mobileapp::2-<competitor_package_id>`
     - iOS: `mobileapp::1-<apple_store_id>`
   - Pull verified package IDs from the project's ASO ranking snapshots / competitor research (`docs/aso/`, `docs/ASO_KEYWORD_RESEARCH.md`) plus top adjacent-category free apps so the combined weekly impression estimate is healthy enough to spend the test budget.
   - Click **`Add placements`**. Clear any unrecognized entries (apps without AdMob inventory) and click **`Done`** on the blue header bar.
   - Do **not** stack extra Audience / Keyword / Topic constraints on top of narrow App Placements, or intersection filtering will starve impressions.
4. **Disable `Optimized targeting` (Critical — Including Post-Publish Bug Recovery)**:
   - Uncheck **`Use optimized targeting`** at the bottom of the Targeting step. Otherwise Google ignores the competitor whitelist and spends budget on unrelated games/websites.
   - **Known Google Ads UI Bug**: In the new campaign wizard, unchecking `Use optimized targeting` can still bounce back to **`Enabled`** on the final `Campaign review` screen.
   - **Verified Recovery Path**: Publish the campaign (new ads enter review and do not spend immediately), then immediately navigate to **`Campaigns -> Ad groups -> Ad group 1 -> Ad group settings -> Edit ad group targeting`**, set **`Optimized targeting`** to **`Off / Disabled`**, and click **`Save`**. Verify the summary reads `Optimized targeting: Off` and status is `Eligible`.

---

## 5. Responsive Display Ad Creative & CTA Redlines

Prefer **Responsive Display Ads** for initial competitor banner testing: Google automatically adapts assets across `320×50`, `320×100`, `300×250`, and native banner slots, multiplying eligible inventory without manual multi-size slicing.

1. **Reuse Existing Store Assets**:
   - **Landscape image (`1.91:1`)**: project's localized `featureGraphic.png` (`1024×500`).
   - **Square image (`1:1`)**: cropped primary app UI screenshot (`phoneScreenshots/01.png` etc.).
   - **Logo (`1:1`)**: high-resolution `1024×1024` / `512×512` app icon.
2. **Copy Limits & Policy Redlines**:
   - Business name `<= 25` chars; up to 5 short headlines `<= 30` chars each; 1 long headline `<= 90` chars; 3 descriptions `<= 90` chars each.
   - **Strict Policy Redlines**: Never mention competitor brand names/trademarks or use misleading claims (e.g., claiming `"100% Free / No Ads"` if the free tier has limits or ads).
3. **CTA Button Language Redline (Frequent Trap in Localized Console UI)**:
   - Under **`More options -> Call to action text`**, explicitly choose **`Install`** or **`Download`** (filters accidental taps better than `Automated`).
   - **Check the language dropdown next to the CTA button**: when operating Google Ads in Chinese (or another non-target UI language), the CTA language defaults to the console UI language (e.g., `简体中文`), which renders Chinese button text inside English/European ads. **Always switch the CTA language dropdown to the target ad copy language (e.g., `English`)**.
4. **EEA Consent Banner on Review Screen**:
   - If targeting EU countries, a yellow notice about EEA user consent signals for ad personalization is expected; pure placement-based contextual targeting is not blocked by it.

---

## 6. Post-Launch Audit Cadence & Stop-Loss Thresholds

- **24 Hours**:
  - Verify ad approval (`Eligible`) and non-zero impressions. If impressions remain `0`, raise max CPC cap gradually (e.g., +30%–50%).
  - Open **`Insights and reports -> Where ads showed`** to verify **100% of impressions** landed inside the whitelisted competitor apps (immediately audit `Optimized targeting` if any unrelated app/site appears).
- **Day 3–5**:
  - Review per-app spend and CTR in `Where ads showed`; exclude individual competitor apps that burn budget with abnormal accidental-click patterns.
  - Cross-check **Google Play Console -> User acquisition** filtered by `<campaign_tag>` to compute true `Click -> Install CVR` and true `CPI = Total Spend / Actual Installs`.
  - **Accidental-Tap Stop-Loss**: If `Click -> Install CVR` stays `< 1%–2%`, lower CPC cap, tighten creative clarity, or shift primary budget to Google App Campaigns (UAC) / Apple Search Ads (ASA).
  - **Scaling Path**: Once a Tier-1 cluster proves profitable CPI/ROAS, clone the campaign to remaining high-AOV countries from the project's sales ranking (adjusting ad copy/CTA language for non-English markets where needed).

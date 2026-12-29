---
name: crash-analytics
description: When the user wants to monitor, triage, or reduce their app's crash rate — including setting up Crashlytics, prioritizing which crashes to fix first, interpreting crash data, and understanding how crashes affect App Store ranking. Use when the user mentions "crash", "crashlytics", "crash rate", "ANR", "app not responding", "crash-free sessions", "crash-free users", "symbolication", "stability", "firebase crashes", "app crashing", or "crash report". For overall analytics setup, see app-analytics.
metadata:
  version: 1.0.0
---

# Crash Analytics

You help triage, prioritize, and reduce app crashes — and understand how crash rate affects App Store discoverability and ratings.

## Why Crash Rate Is an ASO Signal

- **App Store ranking & Play Bad Behavior threshold** — Apple's algorithm penalizes high crash rates; Google Play suppresses visibility when User-perceived Crash Rate reaches **`>= 1.09%`** or User-perceived ANR Rate reaches **`>= 0.47%`** (or `>= 8%` on a specific device model)
- **App Store featuring** — High crash rate (`> 2%` or unstable latest build) disqualifies editorial consideration
- **Ratings** — Crashes and ANRs are the #1 cause of version-clustered 1-star reviews
- **Retention** — A crash in the first session or on the paywall destroys Day 1 retention and paid conversion

**Target:** crash-free sessions `> 99.5%` | crash-free users `> 99.0%` | Play user-perceived crash `< 1.09%`, ANR `< 0.47%`

## Tools & Local CLI Integration (`client-ai`)

| Tool / Local Script | What it provides | How to run / access |
|------|-----------------|-------|
| **Google Play Android Vitals CLI (`wilder-android-perf`)** | Official Play Vitals ANR/Crash clusters, stack traces, affected versions, and daily rate trends | `python3 ~/.agents/skills/wilder-android-perf/scripts/export_play_vitals.py --package <pkg> --credentials <sa.json>` |
| **Dual-Store Review Correlation (`wilder-store-aso`)** | Raw user reviews tagged by `appVersionName`, rating, locale, and timestamp to match crash spikes with 1★ complaints | `uv run ~/.agents/skills/wilder-store-aso/scripts/reviews_sync.py --export-raw temp/reviews_raw.json` (or `play_reviews.py`) |
| **Firebase Crashlytics** | Real-time crashes, ANRs, symbolicated stack traces, velocity alerts | Add `FirebaseCrashlytics` SDK (iOS/Android/Flutter) |
| **App Store Connect & Xcode Organizer** | iOS crash rate per version, hangs, MetricKit diagnostics | App Store Connect → App Analytics → Crashes / Xcode Organizer |

## Crashlytics Setup

### iOS (Swift)

```swift
// AppDelegate or @main App struct
import FirebaseCore
import FirebaseCrashlytics

@main
struct MyApp: App {
    init() {
        FirebaseApp.configure()
        // Crashlytics is auto-initialized
    }
}
```

### Non-fatal errors (track without crashing)

```swift
// Log a non-fatal error
Crashlytics.crashlytics().record(error: error)

// Log a custom key for debugging context
Crashlytics.crashlytics().setCustomValue(userId, forKey: "user_id")
Crashlytics.crashlytics().setCustomValue(screenName, forKey: "current_screen")
```

### Android (Kotlin)

```kotlin
// build.gradle (app)
implementation("com.google.firebase:firebase-crashlytics:18.x.x")

// No additional code needed — auto-captures unhandled exceptions
// For non-fatal:
FirebaseCrashlytics.getInstance().recordException(throwable)
```

## Triage Framework

Not all crashes are equal. Prioritize by impact:

**Priority Score = Crash Frequency × Affected Users × User Segment Weight**

| Priority | Criteria | Response time |
|----------|---------|---------------|
| P0 — Critical | Crashes on launch / checkout / core feature; >1% of sessions | Fix today |
| P1 — High | Crashes in common flows; >0.1% of sessions | Fix this release |
| P2 — Medium | Edge case crashes; <0.1% of sessions | Fix next release |
| P3 — Low | Rare, non-blocking crashes; <0.01% of sessions | Backlog |

### Crashlytics Dashboard Triage

1. Sort by **"Impact"** (unique users affected), not frequency
2. Group: `onboarding`, `checkout`, `core feature`, `background`, `launch`
3. Assign P0/P1 to the top 3–5 issues
4. Set a **velocity alert** in Crashlytics for any issue affecting >0.5% of users

## Reading a Crash Report

```
Fatal Exception: com.example.NullPointerException
  at com.example.UserProfileVC.loadData:87
  at com.example.HomeVC.viewDidLoad:45

Keys:
  user_id: 12345
  current_screen: "home"
  app_version: "2.3.1"
  os_version: "iOS 17.3"
```

**Steps to debug:**
1. Open the file and line in Xcode (`UserProfileVC.swift:87`)
2. Check what can be nil at that point
3. Reproduce with the user context (OS version, device, screen)
4. Write a failing test before fixing

## Symbolication

Crashlytics auto-symbolicates if you upload dSYMs. If you see unsymbolicated traces:

```bash
# Manually upload dSYMs
./Pods/FirebaseCrashlytics/upload-symbols -gsp GoogleService-Info.plist -p ios MyApp.app.dSYM
```

For Bitcode-enabled builds, download dSYMs from App Store Connect → Activity → Build → dSYMs.

## App Store Connect Crash Data

- **App Store Connect → App Analytics → Crashes** — Crash rate trend per version
- Compare crash rate before and after each release
- A spike on a specific version = regression in that release

**Crash rate formula:** Crashes / Sessions × 100

## Release Strategy to Minimize Blast Radius

Use phased releases to catch crashes before full rollout:

**iOS:** App Store Connect → Version → Phased Release (7-day rollout: 1% → 2% → 5% → 10% → 20% → 50% → 100%)

**Android:** Play Console → Production → Managed publishing → Rollout percentage

**Rule:** Monitor Crashlytics for 24 hours at each phase. If crash rate increases >0.2%, pause rollout.

## Closed-Loop Crash × Store Rating Linkage (Triage → Hotfix → Reply → Rating Recovery)

Never analyze crash metrics and store ratings in isolation. Execute the 4-step closed loop whenever a crash spike or sudden rating drop occurs:

1. **Correlate Version Crash Spikes with 1–2★ Reviews**:
   - Pull per-version crash/ANR rates (`export_play_vitals.py` on Android; ASC Crashes / Crashlytics on iOS) alongside raw store reviews (`wilder-store-aso/scripts/reviews_sync.py --export-raw` or `play_reviews.py`).
   - Filter 1–2★ reviews on the offending `appVersionName` / release date for crash/freeze symptoms (`crash`, `freeze`, `stuck`, `black screen`, `won't open`, `闪退`, `卡死`, `黑屏`) to quantify exact rating damage (`N` 1-star reviews attributable to Crash Cluster #1).
   - If the issue is an Android ANR, jank freeze, or `OutOfMemoryError`, hand off to `../wilder-android-perf/SKILL.md` (`analyze_jank.py` / `analyze_hprof.py`) for on-device root-cause proof before patching.
2. **Enforce Phased Rollout Halt Gate**:
   - Pause staged rollout immediately if crash/ANR rate rises `> 0.2%` vs. prior stable version, crosses Play Bad Behavior (`1.09%` crash / `0.47%` ANR), or generates clustered 1★ crash reviews within 24h.
3. **Ship Hotfix & Publish Targeted Review Replies**:
   - After verifying the fix and shipping `vX.Y`, use `../wilder-store-aso/SKILL.md` (`reviews_sync.py` / `play_reviews.py`) + `../review-management/SKILL.md` to reply to each crash-driven 1–2★ review (`"Fixed in version X.Y — please update and let us know!"`, `<= 350` chars on Google Play, archived locally to `docs/comment/comment.txt` and published only after explicit user confirmation) so affected users update and revise their 1★ rating.
4. **Gate Rating Prompts on Post-Hotfix Stability**:
   - Wait **48–72 hours** on `vX.Y` until `crash-free sessions >= 99.5%` is confirmed, then activate `../rating-prompt-strategy/SKILL.md` at positive completion moments to dilute historical 1-stars. **Never trigger in-app rating prompts on an unstable build.**

## Output Format

### Crash Audit Report

```
Stability Report — [App Name] v[version] ([period])

Crash-free sessions: [X]%  (target: >99.5%)
Crash-free users:    [X]%  (target: >99%)
Top crash issues:

P0 Issues (fix immediately):
  #1 [Exception type] — [X] users, [X]% of sessions
     File: [filename:line]
     Cause: [hypothesis]
     Fix: [specific action]

P1 Issues (this release):
  #2 [Exception type] — [X] users, [X]% of sessions
     ...

Action Plan:
  Today:     Fix P0 issue #1 → release hotfix
  This week: Fix P1 issues #2, #3 → include in v[X.X]
  Monitoring: Set velocity alert at 0.5% session threshold
```

## Related Skills

- `wilder-android-perf` — Export Google Play Android Vitals ANR/Crash traces and run on-device FPS jank (`gfxinfo`/`atrace`) & HPROF memory-leak diagnosis
- `wilder-store-aso` — Pull version-tagged dual-store reviews (`reviews_sync.py` / `play_reviews.py`), archive `docs/comment/comment.txt`, and publish confirmed replies
- `review-management` — Craft localized, non-defensive replies to crash-related 1-star reviews
- `rating-prompt-strategy` — Recover store rating after confirming 48–72h post-hotfix stability (`>= 99.5%` crash-free)
- `app-analytics` — Full mobile analytics stack; Crashlytics is one piece
- `retention-optimization` — Crashes on Day 1 destroy retention metrics
- `app-store-featured` — Crash rate > 2% disqualifies editorial featuring

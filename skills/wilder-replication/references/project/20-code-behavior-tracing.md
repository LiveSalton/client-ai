# Code and Behavior Tracing

## Source discovery

Use the target repository’s preferred code-index tool first. When CodeGraph exists, query the named entry, callers, callees, dynamic boundaries, and source. Otherwise use `rg` and direct reads.

Never stop at the class named by the user. Trace:

```text
route/entry
→ page/controller/fragment/widget
→ shared components and resources
→ state owner/view model/provider
→ repository/service/SDK adapter
→ API/storage/configuration
→ result/event/navigation
→ lifecycle and cleanup
```

## Flutter reference scan

Inspect all applicable inputs:

- GoRouter/Navigator/FlutterBoost entry and arguments;
- Widget tree, shared widgets, Theme tokens, ScreenUtil rules, SafeArea and keyboard behavior;
- Riverpod/State/Controller/ViewModel branches and one-shot effects;
- Repository/API, environment selection, persistence, platform channels;
- ARB/localization keys and dynamic placeholders;
- asset declarations, intrinsic sizes, fit, alpha bounds, placeholders;
- default, loading, empty, error, selected, disabled, focused, and restored states;
- app lifecycle, tab keep-alive, background/foreground, dispose.

## Reference-project scan

Inspect both implementation and constraints:

- module graph and dependency direction;
- route contract and target page lifecycle;
- application composition and object creation time;
- environment/build variant and persistence behavior;
- network/SDK initialization and reinitialization rules;
- manifest, Gradle/Xcode settings, permissions, security config;
- error handling, cleanup, retries, and process restoration;
- runtime evidence proving the pattern is actually used.

Classify each finding as:

- `copy-outcome`: target should reproduce the result;
- `adapt-pattern`: target should adapt the idea to its architecture;
- `do-not-copy`: conflicts with target rules or is unrelated;
- `unknown`: requires more evidence.

## State and scenario extraction

Enumerate scenarios from:

- every `if`, `switch`, sealed state/effect, enum, guard, and error mapping;
- every route result and callback;
- every loading, empty, retry, validation, permission, and cancellation branch;
- configuration and environment changes;
- repeated tap, rotation, background/foreground, attach/detach, and process recreation where relevant.

For each scenario record preconditions, actions, reference outcome, evidence IDs, and cleanup/result.

## Interaction surface closure

For page and flow replication, inventory actionable descendants before declaring the named page traced:

```text
surface
→ actionable element
→ click/gesture/system action
→ state owner and data boundary
→ result surface or terminal effect
→ back/result callback
→ lifecycle cleanup and restored state
```

Required audits:

1. **Action → result:** every click, long press, back action, external intent, permission request, retry, and selection identifies at least one scenario and result surface.
2. **Surface → entry:** every dialog, sheet, pushed page, WebView, system chooser, external app handoff, toast/error surface, and restored state identifies the scenario that opens it.
3. **Return closure:** every non-terminal result records dismiss/back/result behavior and the visible surface after return.
4. **Failure closure:** unavailable handlers, load failures, cancellation, duplicate taps, and missing external apps remain explicit scenarios rather than disappearing behind a generic catch.
5. **Persistence closure:** any setting or selection records its default, storage key/boundary, validation/clamping, process restoration, and UI refresh owner.

A page-class trace that does not cover its actionable descendants is incomplete even when its initial screenshot matches.

## Two-pass audit

1. Top-down: entry to effects and dependencies.
2. Bottom-up: each rendered element/action/runtime event back to its source owner.

The passes must converge. A visible element without a source owner or a source branch without a scenario is incomplete.

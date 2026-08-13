# Target Mapping and Deviations

## Preserve outcomes, adapt implementation

Do not mechanically translate framework trees. Map reference semantics to the target repository’s architecture, components, tokens, routes, data boundaries, and lifecycle.

## Mapping record

For every reference item record:

| field | meaning |
| --- | --- |
| `reference_id` | Stable item ID. |
| `reference_value` | Verified source/runtime fact. |
| `target_owner` | File, symbol, resource, route, module, or platform owner. |
| `target_value` | Intended target behavior/value. |
| `conversion_rule` | Exact, adapted, platform-native, or intentionally omitted. |
| `verification_method` | Source check by default; user-supplied screenshot or runtime trace only when the evidence mode permits it. |
| `deviation_id` | Required when target differs. |

Surface mappings use the same inventory with `reference_surface_id`. Map page/dialog/system-surface ownership separately from the action that opens it; an action and its result are not one atomic item.

## Flutter to Android/iOS visual mapping

For a Flutter reference that targets Android and iOS, set `ui_blueprint_required: true` and put the one UI Blueprint in the Reference Packet. Use the same `element_id` in Flutter evidence, Android mapping, iOS mapping, and the final diff report.

For schema v3, put execution-sensitive facts in `integration_contracts`: `network` records each reference/target configuration owner, base URL, endpoint path and resolved URL; `animation` records owner, full normalized timeline, easing, start/stop trigger and repeat mode; `asset_sources` records the reference asset, target source set, runtime path and collision policy. These fields are validator-gated rather than prose reminders.

The Blueprint records only parameters relevant to its element type, but it records all of those parameters. In particular:

- Flutter `SafeArea`, root `Stack`/background and `SystemUiOverlayStyle` map to native system-bar background coverage, edge-to-edge policy, insets and icon appearance.
- Flutter `Icon` maps to an app-owned vector/path or an approved platform-native equivalent. Record source, rendered frame, visible bounds and every state; an approximate system glyph is an unapproved deviation.
- Flutter `AnimationController`, `TweenSequence`, `Animated*`, transform and painter animation map to target property, keyframes, normalized timing weights, controller interpolation, per-segment easing, repeat and start/stop lifecycle. A static rest position or Android/iOS default interpolator is not equivalent motion.
- Flutter localized text maps by semantic key and resolved locale value, then records its target frame, font, color and line behavior. Equal key names alone do not prove equal displayed copy.

For Android, map Flutter logical values directly to `dp`/`sp` under the repository unit policy. For iOS, map the same values to points. Do not add design-width conversion solely for migration.

## Deviation register

Each deviation requires:

- ID and affected reference IDs;
- reason: platform, target architecture, security, accessibility, product decision, or unavailable dependency;
- exact before/after behavior;
- risk and rollback;
- user/product approval status.

Unapproved deviations block implementation for critical items.

## Bidirectional audit

### Reference → Target

- Every in-scope reference item has a target owner.
- Every state and scenario has an implementation/verification owner.
- Every verified surface has a target owner, including system choosers, external handoffs, failure feedback, and restored states.
- No asset, copy, error, lifecycle, or environment rule silently disappears.
- Every network-backed scenario records both the relative endpoint and the final resolved scheme/host/base URL; a feature-specific client must not silently inherit an unrelated generic client.
- Every repeated animation records the first-play trigger and full timing calculation, not only its rest values or duration.

### Target → Reference

- Every new target page element, action, state, service, dependency, route, dialog, WebView, system chooser, external handoff, and feedback surface maps to a reference item/surface or approved deviation.
- Target-only behavior uses a deviation marked `approved`.
- Convenience additions, invented copy, default framework styling, and hidden architecture changes fail the audit.

## Implementation slicing

Slice by a verifiable region or scenario, not arbitrary file count. A slice should include its UI/state/data/lifecycle result and the comparison evidence required by the confirmed evidence mode. Re-run mapping after each slice when shared state or routing changes.

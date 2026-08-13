# Reference Contract and Packet

## Contract fields

Define these fields before inventory:

| field | requirement |
| --- | --- |
| `scope_id` | Stable task/page/flow identifier. |
| `mode` | exact, behavioral, visual, architecture-adapted, or selective. |
| `reference_kind` | project, executable app, Flutter, Android, iOS, Figma, screenshot, video, or legacy version. |
| `in_scope` | Explicit dimensions, pages, regions, actions, states, and platforms. |
| `out_of_scope` | Explicit exclusions. |
| `allowed_differences` | Platform-native or target-architecture adaptations. |
| `authority_by_dimension` | Which artifact wins for each dimension. |
| `acceptance_owner` | User/product/engineering owner for final acceptance. |
| `evidence_mode` | `source_only` (default), `source_plus_user_visual`, or explicitly authorized `runtime_opt_in`. |

## Frozen reference identity

Record:

- repository root, remote when relevant, branch, and commit/revision;
- exact entry route, page class, symbol, Figma node, screenshot, or video;
- platform scope, source configuration, locale/theme assumptions, and relevant feature flags;
- runtime build/device/viewport fields only for explicit `runtime_opt_in`;
- account role, feature flags, permissions, and data prerequisites;
- capture timestamp and capture method.

## Reference Packet JSON

New packets use `schema_version: 3`. Version 2 remains accepted for existing packets, but new work that includes network, repeating animation, assets, or authorized runtime evidence must use v3 so the validator can gate resolved hosts, motion semantics, asset source sets, and contradiction resolution.

Use JSON so the bundled validators require no third-party parser. The packet must contain:

```json
{
  "schema_version": 3,
  "contract": {
    "scope_id": "auth-phone",
    "mode": "exact",
    "reference_kind": "flutter",
    "in_scope": ["visual", "behavior", "lifecycle"],
    "out_of_scope": [],
    "allowed_differences": [],
    "authority_by_dimension": {"visual_styling": "runtime capture"},
    "acceptance_owner": "user",
    "evidence_mode": "source_only",
    "user_confirmed": false
  },
  "reference": {
    "kind": "flutter",
    "root": "/absolute/path",
    "revision": "commit-or-snapshot-id",
    "entry_points": ["route-or-symbol"],
    "source_context": {
      "platform": "android",
      "locale": "en",
      "theme": "light",
      "data_prerequisites": "none",
      "inspected_at": "ISO-8601 timestamp"
    }
  },
  "dimensions": [],
  "evidence": [],
  "surfaces": [],
  "reference_items": [],
  "scenarios": [],
  "deviations": [],
  "target_inventory": [],
  "gate": {"implementation_allowed": false}
}
```

Detailed records are validated by `scripts/validate_reference_packet.py` and `scripts/validate_traceability.py`.
From the skill root, start from `references/reference-packet.example.json`; replace every example value and keep explicit `not_applicable` records instead of deleting dimensions.

## Interaction surface graph

Schema v2 adds `surfaces` and cross-links actions to scenarios:

- A surface is a page, dialog, bottom sheet, overlay, WebView, system chooser, external handoff, toast/error feedback, or restored visible state.
- Every non-root verified surface names `parent_surface_id` and `entry_scenario_id`.
- Every verified interaction item uses `item_type: "interaction"` and a non-empty `scenario_ids` list.
- Every verified scenario names `entry_surface_id`, `reference_item_ids`, `result_surface_ids`, `cleanup_result`, `target_owner`, and `target_expected`.
- A terminal effect that does not render a target-owned page is still represented as a surface, such as `system-share-chooser`, `mail-client`, or `unavailable-toast`.
- `target_inventory` maps both reference items and reference surfaces. A target entry names exactly one of `reference_item_id`, `reference_surface_id`, or `deviation_id`.

This graph is closed only when every interaction reaches a result and every child/result surface has an entry scenario.

## Required dimensions

Evaluate every dimension even when it is out of scope:

- structure/layout
- visual styling
- content/i18n
- assets/fonts/icons
- states and branches
- interactions and accessibility
- navigation and route results
- data/API/storage
- environment/build/runtime configuration
- system UI, keyboard, permissions
- lifecycle, concurrency, cleanup
- animation/timing
- errors, empty/loading/retry
- platform differences
- runtime acceptance

Out-of-scope dimensions use `not_applicable` plus a reason. Critical in-scope dimensions require evidence. In `source_only` and `source_plus_user_visual`, `runtime_acceptance` is normally `not_applicable` with an explicit reason; it must not block implementation. Runtime fields and runtime completion checks become mandatory only for `runtime_opt_in`.

# Completeness Gate

## Coverage before confidence

Do not average away missing information. Coverage answers “did we inspect it?” Confidence answers “how reliable is the evidence?” A critical missing dimension blocks even when every inspected item is high confidence.

## Dimension record

Each dimension requires:

- `id`
- `critical`
- `status`: verified, unknown, conflict, or not_applicable
- `reason`
- `evidence_ids`
- `confidence`
- `next_action`

Rules:

- Critical `verified` requires at least one evidence ID.
- Critical `unknown` or `conflict` blocks implementation.
- `not_applicable` requires a reason and cannot hide an in-scope dimension.
- Confidence must be between 0 and 1 and cannot replace evidence.

## Atomic item record

Create an item for each visible element, state, action, route result, protocol/config rule, lifecycle transition, asset, or accessibility requirement in scope.

Each item requires:

- stable `id` and `dimension_id`;
- `critical` and `status`;
- reference value and evidence IDs;
- target owner and target value before implementation;
- verification method and verification state;
- deviation ID when behavior intentionally differs.

For schema v2, each item also declares `item_type`. Interaction items require non-empty `scenario_ids`; listing a click handler without its resulting scenario fails the gate.

## Visual Blueprint gate

When the contract declares `ui_blueprint_required: true`, the packet contains one `ui_blueprint` list and `target_platforms`. This is the visual subset of the packet, not a parallel document.

- Every Blueprint element has a stable `id`, an `element_type`, source parameters, and target parameters for every declared target platform.
- Every Blueprint element has at least one verified atomic reference item using its `element_id`.
- A verified visual item must name a valid Blueprint `element_id`; generic summary items must use `item_type: "summary"` and cannot satisfy Blueprint coverage.
- The validator checks the relevant parameter fields by element type. Missing parameters are a blocked gate; “same as reference” and inferred framework defaults are not values.

Required parameter sets:

| element_type | required parameters |
| --- | --- |
| `system_bar` | `background`, `edge_to_edge`, `content_insets`, `icon_appearance` |
| `text` | `copy_key`, `resolved_copy`, `frame`, `font`, `color`, `lines` |
| `icon` | `source`, `frame`, `visible_bounds`, `states` |
| `image` | `source`, `intrinsic_size`, `frame`, `fit`, `alpha_bounds` |
| `container` | `frame`, `padding`, `fill`, `border`, `radius`, `shadow` |
| `motion` | `target`, `property`, `keyframes`, `duration`, `repeat`, `lifecycle` |

## Surface graph gate

Each page, dialog, sheet, overlay, WebView, system/external handoff, feedback surface, and restored visible state is a `surface` record.

- Root surfaces have `parent_surface_id: null` and `entry_scenario_id: null`.
- Non-root verified surfaces require a valid parent and entry scenario.
- Every verified surface has source evidence and a Target → Reference mapping.
- Every verified interaction item and scenario cross-reference each other.
- Every verified scenario has a valid entry surface, at least one reference item, at least one result surface, and a concrete cleanup/return result.

Missing child surfaces, orphan result surfaces, actions without scenarios, scenarios without actions, or unmapped verified surfaces block implementation.

## Scenario gate

Every critical scenario requires:

- preconditions and actions;
- reference outcome and evidence;
- target expected outcome;
- verification method;
- target verification result required by the confirmed evidence mode.

## Implementation gate

Implementation is allowed only when:

- the user confirmed the contract;
- frozen identity fields are present;
- no critical dimension, item, or scenario is unknown/conflict;
- every critical reference item has target mapping or approved deviation;
- every verified interaction and result surface is closed and target-mapped;
- target-only items have approved deviations;
- the repository specification is synchronized when required.

## Completion gate

Completion additionally requires:

- critical scenarios have complete target source verification in `source_only`;
- visual items use user-provided comparable captures in `source_plus_user_visual`; raster-only unknowns are reported when screenshots were not supplied;
- critical scenarios have runtime evidence only in `runtime_opt_in`;
- behavior/lifecycle/config source traces match or have approved deviations;
- source, user-visual, compile/build, runtime, and user acceptance are reported separately;
- the acceptance owner explicitly accepts the required scope.

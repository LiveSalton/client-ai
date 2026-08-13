# Diff and Acceptance

## Compare four surfaces

| surface | compare |
| --- | --- |
| Visual | Bounds, hierarchy, text baseline, assets, crop, colors, system UI, states, motion. |
| Behavioral | Actions, state transitions, errors, retries, route results, duplicate-action handling. |
| Integration | Environment, network destination, persistence, SDK/session initialization, permissions. |
| Lifecycle | Create/attach/resume/background/restore/detach/dispose order and resource cleanup. |

For page families, acceptance follows the complete surface graph. Matching the root page does not pass while a child dialog, pushed page, system chooser, failure surface, return path, or cleanup result is unexecuted.

## Repair loop

1. Select one failed item or scenario.
2. Identify whether the reference fact, target mapping, or implementation is wrong.
3. Update the packet/specification first when the fact or mapping changed.
4. Apply the smallest target fix.
5. Re-check only the affected source scenario; compare user-provided visuals or runtime evidence only when the evidence mode includes them.
6. Re-run packet and traceability validators.
7. Repeat until the gate passes or the item becomes a user decision.

Do not restart or rewrite an entire page for one localized mismatch unless the mapping itself is invalid.

## Evidence levels

- `static`: source/resource/specification checks only.
- `compiled`: target type/build checks passed.
- `user_visual`: source was compared with screenshots/video supplied by the user.
- `runtime`: target scenario executed with capture/log evidence after explicit opt-in.
- `compared`: reference and target evidence of the same permitted level were directly compared.
- `accepted`: named acceptance owner approved the required scope.

Never promote one level into another.

## Final report

Report:

- contract and frozen reference;
- passed/blocked coverage dimensions;
- implemented slices;
- approved deviations;
- visual, behavioral, integration, and lifecycle differences;
- evidence level per critical scenario;
- remaining unknowns and smallest next action;
- user acceptance state.

Do not claim “复刻完成” while a critical difference required by the confirmed evidence mode is unresolved. Do not invent a runtime requirement for a source-only contract.

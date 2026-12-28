# Governance

## Reference is not one artifact

A screenshot proves visible pixels for one state. A page class proves only part of a source graph. A sample project proves what that project does, not what the target is allowed to copy. Combine evidence by dimension.

## Replication modes

| mode | meaning | default evidence |
| --- | --- | --- |
| `exact` | Match all declared dimensions and scenarios. | Complete source/resource trace; user screenshots only for unresolved visual facts. |
| `behavioral` | Match actions, state transitions, results, errors, and lifecycle. | Complete code and configuration trace by default. |
| `visual` | Match visible layout, assets, copy, states, motion, and system surfaces. | Source/layout/resources plus user-provided screenshots when needed. |
| `architecture-adapted` | Reproduce a pattern while obeying target constraints. | Reference architecture trace plus target rules and deviations. |
| `selective` | Match only named dimensions or components. | Explicit in/out scope. |

Do not infer a single mode from the word “参考”. Propose a dimension contract.

## Formal state

- If the repository uses OpenSpec, opsx, ADRs, or another governed specification system, store the contract, packet summary, deviations, and acceptance there.
- Keep raw captures and generated diffs in the repository-approved artifact/temp location.
- Do not create a second roadmap or progress source inside the skill.
- Preserve project-specific write, build, test, review, and release gates.

## Evidence modes

| mode | behavior |
| --- | --- |
| `source_only` | Default. Inspect reference and target code/resources only; do not launch either app. |
| `source_plus_user_visual` | Add screenshots, video, or measurements supplied by the user. Do not capture the user's screen. |
| `runtime_opt_in` | Launch/capture only after the user explicitly requests runtime comparison and repository gates permit it. |

Runtime availability never silently upgrades the evidence mode. A connected emulator or device is not authorization to use it.

## Authority is per dimension

Do not use one global evidence priority.

| dimension | preferred authority |
| --- | --- |
| Current visible UI | User-provided screenshot when available; otherwise current source/layout/resources with unresolved raster-only facts disclosed |
| Intended design | Approved Figma/design spec |
| Behavior and state | Current source and complete transitive behavior trace; runtime only when opted in |
| Network/configuration | Current code and build configuration; observed destination only when opted in |
| Architecture | Target repository rules first; reference project is advisory |
| Copy/i18n | Current localization source; user screenshot may confirm rendered output |
| Lifecycle | Actual host/container code; runtime callbacks/logs only when opted in |

When authorities conflict, record the conflict and obtain a decision.

## Evidence integrity

- Record exact file/symbol/line, URL/node, screenshot path, log capture, or video timestamp.
- Separate `reference_value`, `target_value`, and `runtime_value`.
- Mark inference explicitly; it cannot satisfy a critical source fact or an explicitly requested visual/runtime gate.
- Do not expose credentials, tokens, signatures, private user data, or sensitive logs in the packet.

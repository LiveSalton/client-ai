---
name: reference-replication
description: Build evidence-complete replicas from a reference project, executable app, Flutter implementation, native implementation, Figma file, screenshot, video, or legacy version. Use when the user says 参照项目, 参照 Flutter, 按旧版实现, 完全复刻, 像参考物一样, or requests visual, behavioral, architectural, lifecycle, configuration, or cross-platform parity with an existing implementation.
---

# Reference Replication

Treat a reference as an evidence graph, not as one screenshot or one source file. Source code, layouts, resources, configuration, and static assets are the default authority. Do not launch, build, install, or run the reference or target unless the user explicitly opts into runtime comparison. When visual facts cannot be resolved from source, request user-provided screenshots instead of starting an emulator or accessing the user's screen.

## Hard gates

1. Define what “reference” means before editing code. Separate visual, behavior, state, data, navigation, lifecycle, configuration, architecture, assets, copy, accessibility, and platform-difference scope.
2. Freeze the reference identity: repository/path, revision, entry point, platform scope, source configuration, locale/theme assumptions, data prerequisites, and inspection time. Record runtime identity only when runtime comparison is explicitly opted in.
3. Build one Reference Packet. Never rely on chat memory or a prose summary as the only evidence.
4. Trace the complete in-scope path from entry to render, action, state owner, data boundary, result, navigation, lifecycle, and cleanup.
5. Close the interaction surface graph. Every actionable element must identify its entry surface, scenario, result surface or terminal effect, return path, and cleanup. A page is not inventoried while any child dialog, pushed page, system chooser, external handoff, error feedback, or restored state is missing.
6. Use `verified`, `unknown`, `conflict`, or `not_applicable` for every required field. Blank, “same as reference”, “default”, and silent inference are invalid.
7. Any critical `unknown` or `conflict` blocks implementation. Average confidence cannot override missing critical coverage.
8. Confirm deviations before implementation. A target addition without reference evidence is an invention and requires an approved deviation.
9. Implement in small regions or scenarios. Re-run the completeness gate whenever new evidence or a conflict appears.
10. Completion follows the confirmed evidence mode. Source-only work requires complete source/resource traceability and target source verification; visual acceptance uses screenshots supplied or explicitly approved by the user; runtime acceptance is required only after explicit runtime opt-in.
11. Keep the repository’s existing specification system as the formal source of truth. Do not create a competing project-progress document.
12. When visual parity is in scope, use the single UI Blueprint as the atomic visual mapping source. A broad entry such as “match the core visual” cannot replace element-level mapping for system bars, text, icons, images, containers, or motion.
13. When user-supplied or explicitly authorized runtime logs, video, or observations contradict a source-only target mapping, mark the affected critical item `conflict`, record the redacted evidence, and repair only after tracing the concrete target owner. Do not retain `verified` merely because the reference source is clear.

## Read routing

- Always read `references/00-governance.md` and `references/10-reference-contract.md`.
- For a source project, Flutter/native implementation, SDK sample, or legacy codebase, read `references/20-code-behavior-tracing.md`.
- For UI, screenshots, Figma, system bars, keyboard, animation, or gesture parity, read `references/30-runtime-visual-capture.md`.
- Before planning or implementation, read `references/40-completeness-gate.md`.
- Before target mapping or code edits, read `references/50-target-mapping.md`.
- Before claiming completion, read `references/60-diff-acceptance.md`.
- When visual parity is in scope and `ui-pixel-replication-by-wilder` is available, use it for the visual Blueprint branch after the broader Reference Contract is frozen.

## Workflow

### R0 — Contract

Write the replication mode and a dimension-by-dimension contract. Propose the contract and stop for confirmation when “reference” is ambiguous.

### R1 — Freeze

Record exact reference identity and source context. Record runtime context only for `runtime_opt_in`. If a source revision or in-scope source configuration cannot be established, mark the affected dimensions `blocked`.

### R2 — Inventory

Collect source, layouts, assets, strings, routes, state branches, data boundaries, and build configuration. For every networked flow, resolve the reference and target's final scheme/host/base URL, relative endpoint, session/signing client, and upload client separately; matching a relative endpoint alone is insufficient. For every motion mapping, resolve controller interpolation, per-segment easing, normalized timing weights, first-play trigger, repeat mode, and cancellation lifecycle. Add screenshots, video, logs, or executable evidence only when the user supplies them or explicitly opts in. Follow transitive code paths rather than stopping at the named page class.

Build the interaction surface graph at the same time: root page → actionable element → scenario → dialog/page/system surface/terminal effect → return or cleanup. Run both an action-to-result audit and a surface-to-entry audit.

### R3 — Completeness audit

Create a schema-v3 Reference Packet for new work and run:

```bash
python3 scripts/validate_reference_packet.py <reference-packet.json>
python3 scripts/validate_traceability.py <reference-packet.json>
```

Do not code while either validator reports a blocked gate.

Schema v3 makes the integration facts that caused common false positives executable: an in-scope network flow must record both final resolved hosts and configuration owners; repeating motion must record its complete timeline, easing, start and stop triggers; in-scope assets must record their source-set/runtime path and collision policy; a contradictory authorized runtime observation blocks until it has a target-owner resolution with evidence.

### R4 — Map

Map every atomic reference item and scenario to a target owner, target value, verification method, and approved deviation if necessary. Perform both Reference → Target and Target → Reference checks.

For visual work, the UI Blueprint is part of the Reference Packet, not a second progress document. Each visual item names its `element_id`; its element type determines the required parameters. Do not merge unrelated system-bar, icon, copy, and motion facts into one generic item.

### R5 — Confirm

Confirm scope, deviations, unresolved non-critical items, and implementation slices with the user. In repositories with OpenSpec/opsx, write these into the active change before editing code.

### R6 — Implement

Implement one region or scenario at a time. Preserve target architecture constraints; reproduce reference outcomes rather than mechanically translating framework structure.

### R7 — Verify and compare

For `source_only`, compare reference and target owners, values, routes, resources, and cleanup paths directly in code. For `source_plus_user_visual`, compare against user-provided images. For `runtime_opt_in`, capture both apps under the confirmed runtime context. For supplied images, use:

```bash
python3 scripts/compare_screenshots.py reference.png target.png --output-dir <dir>
```

Never start an emulator, install an APK, or access a physical device merely because visual parity is in scope. Ask the user for a screenshot when source evidence cannot decide a visual fact.

### R8 — Repair and accept

Repair only the failed region/scenario, refresh the packet, rerun gates, and obtain user acceptance. When repair follows runtime evidence, preserve a redacted log/video locator and report source verification separately from outstanding device acceptance. Keep unexecuted device scenarios explicitly pending.

## Required outputs

- Reference Contract
- frozen reference identity
- Reference Packet
- source evidence inventory, plus only user-supplied or explicitly opted-in visual/runtime evidence
- scenario matrix
- atomic Reference → Target traceability
- deviation register
- completeness gate result
- implementation slices
- visual/behavior/lifecycle diff report
- source, user-visual, build, runtime, and user-acceptance status reported separately without promoting one level into another

## Stop conditions

- The requested reference dimension is ambiguous.
- The reference source cannot be identified or inspected, or a user-required visual fact lacks the requested screenshot.
- A critical state, action, route result, environment rule, system UI behavior, or lifecycle transition lacks evidence.
- Source and any user-supplied visual/runtime evidence conflict without an authority decision.
- Target architecture constraints conflict with the reference and no deviation is approved.
- The target has invented behavior or UI without a traceable reference item.

When blocked, report the precise missing artifact, its impact, and the smallest evidence-gathering action. Never fill the gap by guessing.

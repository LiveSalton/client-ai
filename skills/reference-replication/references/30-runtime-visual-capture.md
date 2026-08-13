# User Visual Evidence and Optional Runtime Capture

## Default: do not run either app

Read source, layouts, resources, assets, routes, and configuration first. Do not start an emulator, install an app, use a physical device, or access the user's computer screen unless the user explicitly requests runtime comparison. The existence of an executable app is not consent to run it.

When raster-only facts such as text wrapping, shader output, system bars, keyboard placement, animation frames, or platform rendering cannot be established from source, ask the user for the smallest relevant screenshot or video. Record it as user-supplied visual evidence.

## User-supplied visual matrix

For each critical scenario capture as applicable:

- full-screen screenshot at a frozen viewport;
- focused crop for typography, icon alpha bounds, shadows, and image crop;
- short video for animation, gesture, keyboard, navigation, and loading transitions;
- network destination and stable response classification without secrets;
- lifecycle trace for create/attach/resume/pause/detach/dispose;
- accessibility tree or labels for critical controls;
- status bar, navigation bar, safe-area, IME, font scale, and orientation context.

## Visual branch

When available, use `ui-pixel-replication-by-wilder` after the broad contract is confirmed. Its UI Blueprint should become the visual subset of this packet; do not maintain duplicate element IDs.

At minimum record:

- viewport and coordinate space;
- all visible element bounds and hierarchy;
- text metrics and baseline;
- asset intrinsic size, rendered frame, fit/crop, and alpha bbox;
- colors, opacity, border, radius, shadow;
- default, pressed, focused, selected, disabled, loading, empty, and error states;
- system bars, Safe Area/WindowInsets, keyboard resize/padding behavior;
- animation duration, easing, start/end frames, and reduced-motion behavior.
- for repeating motion, normalized keyframe timing, controller interpolation, first-play timing, repeat restart behavior, and pause/stop cancellation.
- for network-backed scenarios, final scheme/host/base URL, relative endpoint, response class, and the credential-free request stage that failed.

## Runtime contradiction protocol

When a user supplies a runtime symptom, video, screenshot, or explicitly authorizes log collection that conflicts with a target source mapping, do not treat it as anecdotal. Add redacted evidence to the packet, mark the affected item and scenario `conflict`, and trace the target's concrete renderer, animator, configuration resolver, or network client. The repair may return the item to `verified` only after the target mapping itself is updated; runtime visual acceptance remains pending unless the contract explicitly includes it.

## Comparable evidence

When the user supplies both reference and target images, compare them with the same:

- logical scenario and data;
- viewport/aspect ratio and orientation;
- locale, theme, font scale, environment, and permissions;
- keyboard/system-bar state;
- image/network completion state.

If only reference screenshots are supplied, implement against source plus those images and leave target visual acceptance to the user. If no screenshots are supplied, use source-derived geometry and disclose visual facts that remain raster-dependent.

## Optional runtime branch

Only `runtime_opt_in` permits launching and capturing apps. Confirm the exact apps, device/emulator, build/install authority, state-reset scope, and evidence paths before running. Runtime absence is not a blocker in the other evidence modes.

## Screenshot diff

Use `scripts/compare_screenshots.py` to generate:

- side-by-side image;
- 50% overlay;
- amplified absolute-difference image;
- mean absolute channel error and changed-pixel ratio.

Pixel metrics are evidence, not the only verdict. Text rasterization and platform-native rendering require element-level review and approved tolerances.

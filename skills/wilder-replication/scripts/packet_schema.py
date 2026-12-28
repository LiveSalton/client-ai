"""Schema constants for Reference Packet v1/v2/v3 validation."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

ALLOWED_STATUS = {"verified", "unknown", "conflict", "not_applicable"}
REQUIRED_TOP_LEVEL = {
    "schema_version",
    "contract",
    "reference",
    "dimensions",
    "evidence",
    "reference_items",
    "scenarios",
    "deviations",
    "gate",
}
REQUIRED_V2_TOP_LEVEL = {"surfaces", "target_inventory"}
REQUIRED_V3_TOP_LEVEL = {"integration_contracts", "runtime_observations"}
REQUIRED_DIMENSIONS = {
    "structure_layout",
    "visual_styling",
    "content_i18n",
    "assets_fonts_icons",
    "states_branches",
    "interactions_accessibility",
    "navigation_routes",
    "data_api_storage",
    "environment_build_runtime",
    "system_ui_keyboard_permissions",
    "lifecycle_concurrency_cleanup",
    "animation_timing",
    "errors_empty_loading_retry",
    "platform_differences",
    "runtime_acceptance",
}
REQUIRED_RUNTIME_FIELDS = {
    "platform",
    "build_variant",
    "environment",
    "device_or_viewport",
    "locale",
    "theme",
    "account_role",
    "data_prerequisites",
    "captured_at",
}
REQUIRED_SOURCE_FIELDS = {
    "platform",
    "locale",
    "theme",
    "data_prerequisites",
    "inspected_at",
}
ALLOWED_EVIDENCE_MODES = {
    "source_only",
    "source_plus_user_visual",
    "runtime_opt_in",
}
BLUEPRINT_PARAMETER_KEYS = {
    "system_bar": {"background", "edge_to_edge", "content_insets", "icon_appearance"},
    "text": {"copy_key", "resolved_copy", "frame", "font", "color", "lines"},
    "icon": {"source", "frame", "visible_bounds", "states"},
    "image": {"source", "intrinsic_size", "frame", "fit", "alpha_bounds"},
    "container": {"frame", "padding", "fill", "border", "radius", "shadow"},
    "motion": {"target", "property", "keyframes", "duration", "repeat", "lifecycle"},
}
V3_MOTION_PARAMETER_KEYS = BLUEPRINT_PARAMETER_KEYS["motion"] | {
    "timeline",
    "easing",
    "start_trigger",
    "stop_trigger",
}
REQUIRED_NETWORK_CONTRACT_FIELDS = {
    "reference_config_owner",
    "target_config_owner",
    "reference_base_url",
    "target_base_url",
    "endpoint_path",
    "resolved_reference_url",
    "resolved_target_url",
    "evidence_ids",
}
REQUIRED_ANIMATION_CONTRACT_FIELDS = {
    "reference_owner",
    "target_owner",
    "timeline",
    "easing",
    "start_trigger",
    "stop_trigger",
    "repeat_mode",
    "evidence_ids",
}
REQUIRED_ASSET_SOURCE_FIELDS = {
    "logical_asset",
    "reference_source",
    "target_source_set",
    "target_runtime_path",
    "collision_policy",
    "evidence_ids",
}

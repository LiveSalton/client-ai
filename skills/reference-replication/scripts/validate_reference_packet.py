#!/usr/bin/env python3
"""Validate the structure and implementation gate of a Reference Packet."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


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


def load_packet(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("packet root must be a JSON object")
    return value


def require_text(obj: dict[str, Any], key: str, where: str, errors: list[str]) -> None:
    if not isinstance(obj.get(key), str) or not obj[key].strip():
        errors.append(f"{where}.{key} must be non-empty text")


def collect_unique_ids(
    values: Any, where: str, errors: list[str]
) -> tuple[list[dict[str, Any]], set[str]]:
    if not isinstance(values, list):
        errors.append(f"{where} must be a list")
        return [], set()
    items: list[dict[str, Any]] = []
    ids: set[str] = set()
    for index, value in enumerate(values):
        location = f"{where}[{index}]"
        if not isinstance(value, dict):
            errors.append(f"{location} must be an object")
            continue
        item_id = value.get("id")
        if not isinstance(item_id, str) or not item_id.strip():
            errors.append(f"{location}.id must be non-empty text")
        elif item_id in ids:
            errors.append(f"duplicate id {item_id!r} in {where}")
        else:
            ids.add(item_id)
        items.append(value)
    return items, ids


def validate_status(item: dict[str, Any], where: str, errors: list[str]) -> None:
    status = item.get("status")
    if status not in ALLOWED_STATUS:
        errors.append(f"{where}.status must be one of {sorted(ALLOWED_STATUS)}")
    if status in {"unknown", "conflict", "not_applicable"}:
        require_text(item, "reason", where, errors)


def require_parameters(
    value: Any,
    keys: set[str],
    where: str,
    errors: list[str],
) -> None:
    if not isinstance(value, dict):
        errors.append(f"{where} must be an object")
        return
    for key in sorted(keys):
        if value.get(key) in (None, "", [], {}):
            errors.append(f"{where}.{key} must be recorded")


def validate(path: Path) -> tuple[list[str], list[str]]:
    packet = load_packet(path)
    errors: list[str] = []
    blockers: list[str] = []

    schema_version = packet.get("schema_version")
    if schema_version not in {1, 2, 3}:
        errors.append("schema_version must be 1, 2, or 3")
    is_v2 = schema_version in {2, 3}
    is_v3 = schema_version == 3

    required_top_level = REQUIRED_TOP_LEVEL | (REQUIRED_V2_TOP_LEVEL if is_v2 else set()) | (REQUIRED_V3_TOP_LEVEL if is_v3 else set())
    missing = sorted(required_top_level - packet.keys())
    if missing:
        errors.append(f"missing top-level fields: {', '.join(missing)}")

    contract = packet.get("contract")
    if not isinstance(contract, dict):
        errors.append("contract must be an object")
        contract = {}
    for key in ("scope_id", "mode", "reference_kind", "acceptance_owner"):
        require_text(contract, key, "contract", errors)
    if is_v2:
        require_text(contract, "evidence_mode", "contract", errors)
    evidence_mode = contract.get("evidence_mode", "runtime_opt_in")
    if evidence_mode not in ALLOWED_EVIDENCE_MODES:
        errors.append(
            f"contract.evidence_mode must be one of {sorted(ALLOWED_EVIDENCE_MODES)}"
        )
    for key in ("in_scope", "out_of_scope", "allowed_differences", "authority_by_dimension"):
        value = contract.get(key)
        if not isinstance(value, (list, dict)):
            errors.append(f"contract.{key} must be a list or object")
    blueprint_required = contract.get("ui_blueprint_required") is True
    target_platforms = contract.get("target_platforms", [])
    if blueprint_required:
        if not isinstance(target_platforms, list) or not target_platforms:
            errors.append("contract.target_platforms must be a non-empty list when ui_blueprint_required is true")
            target_platforms = []
        elif any(not isinstance(platform, str) or not platform.strip() for platform in target_platforms):
            errors.append("contract.target_platforms must contain non-empty platform names")
    if contract.get("user_confirmed") is not True:
        blockers.append("contract.user_confirmed is not true")

    reference = packet.get("reference")
    if not isinstance(reference, dict):
        errors.append("reference must be an object")
        reference = {}
    for key in ("kind", "root", "revision"):
        require_text(reference, key, "reference", errors)
    entry_points = reference.get("entry_points")
    if not isinstance(entry_points, list) or not entry_points:
        errors.append("reference.entry_points must be a non-empty list")
    if evidence_mode == "runtime_opt_in":
        runtime_context = reference.get("runtime_context")
        if not isinstance(runtime_context, dict):
            errors.append("reference.runtime_context must be an object for runtime_opt_in")
            runtime_context = {}
        for key in sorted(REQUIRED_RUNTIME_FIELDS):
            value = runtime_context.get(key)
            if value in (None, "", [], {}):
                errors.append(f"reference.runtime_context.{key} must be recorded")
    elif evidence_mode in {"source_only", "source_plus_user_visual"}:
        source_context = reference.get("source_context")
        if not isinstance(source_context, dict):
            errors.append("reference.source_context must be an object for source-based evidence modes")
            source_context = {}
        for key in sorted(REQUIRED_SOURCE_FIELDS):
            value = source_context.get(key)
            if value in (None, "", [], {}):
                errors.append(f"reference.source_context.{key} must be recorded")

    evidence, evidence_ids = collect_unique_ids(packet.get("evidence"), "evidence", errors)
    for index, item in enumerate(evidence):
        where = f"evidence[{index}]"
        for key in ("kind", "locator", "captured_at"):
            require_text(item, key, where, errors)

    blueprint_ids: set[str] = set()
    if blueprint_required:
        blueprint, blueprint_ids = collect_unique_ids(packet.get("ui_blueprint"), "ui_blueprint", errors)
        if not blueprint:
            errors.append("ui_blueprint must contain at least one element when ui_blueprint_required is true")
        for index, element in enumerate(blueprint):
            where = f"ui_blueprint[{index}]"
            element_type = element.get("element_type")
            keys = V3_MOTION_PARAMETER_KEYS if is_v3 and element_type == "motion" else BLUEPRINT_PARAMETER_KEYS.get(element_type)
            if keys is None:
                errors.append(f"{where}.element_type must be one of {sorted(BLUEPRINT_PARAMETER_KEYS)}")
                continue
            require_parameters(element.get("reference_parameters"), keys, f"{where}.reference_parameters", errors)
            target_parameters = element.get("target_parameters")
            if not isinstance(target_parameters, dict):
                errors.append(f"{where}.target_parameters must be an object")
                continue
            for platform in target_platforms:
                require_parameters(
                    target_parameters.get(platform),
                    keys,
                    f"{where}.target_parameters.{platform}",
                    errors,
                )

    dimensions, dimension_ids = collect_unique_ids(
        packet.get("dimensions"), "dimensions", errors
    )
    missing_dimensions = sorted(REQUIRED_DIMENSIONS - dimension_ids)
    if missing_dimensions:
        errors.append(f"dimensions are not fully evaluated: {', '.join(missing_dimensions)}")
    for index, item in enumerate(dimensions):
        where = f"dimensions[{index}]"
        validate_status(item, where, errors)
        if item.get("critical") is not True and item.get("critical") is not False:
            errors.append(f"{where}.critical must be boolean")
        confidence = item.get("confidence")
        if not isinstance(confidence, (int, float)) or isinstance(confidence, bool) or not 0 <= confidence <= 1:
            errors.append(f"{where}.confidence must be a number between 0 and 1")
        refs = item.get("evidence_ids", [])
        if not isinstance(refs, list):
            errors.append(f"{where}.evidence_ids must be a list")
            refs = []
        for ref in refs:
            if ref not in evidence_ids:
                errors.append(f"{where} references missing evidence {ref!r}")
        if item.get("status") == "verified" and not refs:
            errors.append(f"{where} is verified but has no evidence")
        if item.get("critical") is True and item.get("status") in {"unknown", "conflict"}:
            blockers.append(f"critical dimension {item.get('id', index)!r} is {item.get('status')}")

    scenarios, scenario_ids = collect_unique_ids(
        packet.get("scenarios"), "scenarios", errors
    )

    surfaces: list[dict[str, Any]] = []
    surface_ids: set[str] = set()
    if is_v2:
        surfaces, surface_ids = collect_unique_ids(
            packet.get("surfaces"), "surfaces", errors
        )
        if not surfaces:
            errors.append("surfaces must contain at least one surface for schema v2")
        for index, item in enumerate(surfaces):
            where = f"surfaces[{index}]"
            validate_status(item, where, errors)
            require_text(item, "surface_type", where, errors)
            if item.get("critical") is not True and item.get("critical") is not False:
                errors.append(f"{where}.critical must be boolean")
            refs = item.get("evidence_ids", [])
            if not isinstance(refs, list):
                errors.append(f"{where}.evidence_ids must be a list")
                refs = []
            for ref in refs:
                if ref not in evidence_ids:
                    errors.append(f"{where} references missing evidence {ref!r}")
            if item.get("status") == "verified" and not refs:
                errors.append(f"{where} is verified but has no evidence")
            parent_id = item.get("parent_surface_id")
            entry_scenario_id = item.get("entry_scenario_id")
            if (parent_id is None) != (entry_scenario_id is None):
                errors.append(
                    f"{where} must set both parent_surface_id and entry_scenario_id, or set both to null for a root surface"
                )
            if parent_id is not None and parent_id not in surface_ids:
                errors.append(f"{where}.parent_surface_id uses missing surface {parent_id!r}")
            if entry_scenario_id is not None and entry_scenario_id not in scenario_ids:
                errors.append(
                    f"{where}.entry_scenario_id uses missing scenario {entry_scenario_id!r}"
                )
            if item.get("critical") is True and item.get("status") in {"unknown", "conflict"}:
                blockers.append(f"critical surface {item.get('id', index)!r} is {item.get('status')}")

    reference_items, reference_item_ids = collect_unique_ids(
        packet.get("reference_items"), "reference_items", errors
    )
    mapped_blueprint_ids: set[str] = set()
    for index, item in enumerate(reference_items):
        where = f"reference_items[{index}]"
        validate_status(item, where, errors)
        if item.get("critical") is not True and item.get("critical") is not False:
            errors.append(f"{where}.critical must be boolean")
        if item.get("dimension_id") not in dimension_ids:
            errors.append(f"{where}.dimension_id does not identify a dimension")
        if item.get("status") == "verified":
            require_text(item, "reference_value", where, errors)
        if is_v2:
            require_text(item, "item_type", where, errors)
            if item.get("item_type") == "interaction":
                linked_scenarios = item.get("scenario_ids")
                if not isinstance(linked_scenarios, list) or not linked_scenarios:
                    errors.append(
                        f"{where}.scenario_ids must be a non-empty list for an interaction item"
                    )
                else:
                    for scenario_id in linked_scenarios:
                        if scenario_id not in scenario_ids:
                            errors.append(
                                f"{where}.scenario_ids uses missing scenario {scenario_id!r}"
                            )
        refs = item.get("evidence_ids", [])
        if not isinstance(refs, list):
            errors.append(f"{where}.evidence_ids must be a list")
            refs = []
        for ref in refs:
            if ref not in evidence_ids:
                errors.append(f"{where} references missing evidence {ref!r}")
        if item.get("status") == "verified" and not refs:
            errors.append(f"{where} is verified but has no evidence")
        if item.get("critical") is True and item.get("status") in {"unknown", "conflict"}:
            blockers.append(f"critical item {item.get('id', index)!r} is {item.get('status')}")
        element_id = item.get("element_id")
        if element_id is not None:
            if not blueprint_required:
                errors.append(f"{where}.element_id requires contract.ui_blueprint_required")
            elif element_id not in blueprint_ids:
                errors.append(f"{where}.element_id uses missing Blueprint element {element_id!r}")
            elif item.get("status") == "verified":
                mapped_blueprint_ids.add(element_id)

    if blueprint_required:
        for element_id in sorted(blueprint_ids - mapped_blueprint_ids):
            errors.append(f"ui_blueprint element {element_id!r} has no verified reference item mapping")

    for index, item in enumerate(scenarios):
        where = f"scenarios[{index}]"
        validate_status(item, where, errors)
        if item.get("critical") is not True and item.get("critical") is not False:
            errors.append(f"{where}.critical must be boolean")
        require_text(item, "preconditions", where, errors)
        require_text(item, "action", where, errors)
        require_text(item, "reference_expected", where, errors)
        if is_v2:
            require_text(item, "cleanup_result", where, errors)
            require_text(item, "target_owner", where, errors)
            entry_surface_id = item.get("entry_surface_id")
            if entry_surface_id not in surface_ids:
                errors.append(
                    f"{where}.entry_surface_id uses missing surface {entry_surface_id!r}"
                )
            linked_items = item.get("reference_item_ids")
            if not isinstance(linked_items, list) or not linked_items:
                errors.append(f"{where}.reference_item_ids must be a non-empty list")
            else:
                for reference_item_id in linked_items:
                    if reference_item_id not in reference_item_ids:
                        errors.append(
                            f"{where}.reference_item_ids uses missing item {reference_item_id!r}"
                        )
            result_surface_ids = item.get("result_surface_ids")
            if not isinstance(result_surface_ids, list) or not result_surface_ids:
                errors.append(f"{where}.result_surface_ids must be a non-empty list")
            else:
                for surface_id in result_surface_ids:
                    if surface_id not in surface_ids:
                        errors.append(
                            f"{where}.result_surface_ids uses missing surface {surface_id!r}"
                        )
        refs = item.get("evidence_ids", [])
        if not isinstance(refs, list):
            errors.append(f"{where}.evidence_ids must be a list")
            refs = []
        for ref in refs:
            if ref not in evidence_ids:
                errors.append(f"{where} references missing evidence {ref!r}")
        if item.get("status") == "verified" and not refs:
            errors.append(f"{where} is verified but has no evidence")
        if item.get("critical") is True and item.get("status") in {"unknown", "conflict"}:
            blockers.append(f"critical scenario {item.get('id', index)!r} is {item.get('status')}")

    if is_v3:
        integration_contracts = packet.get("integration_contracts")
        if not isinstance(integration_contracts, dict):
            errors.append("integration_contracts must be an object for schema v3")
            integration_contracts = {}

        def validate_contract_list(name: str, fields: set[str]) -> None:
            values = integration_contracts.get(name)
            if not isinstance(values, list) or not values:
                errors.append(f"integration_contracts.{name} must be a non-empty list for schema v3")
                return
            for index, value in enumerate(values):
                require_parameters(value, fields, f"integration_contracts.{name}[{index}]", errors)
                if isinstance(value, dict):
                    for evidence_id in value.get("evidence_ids", []):
                        if evidence_id not in evidence_ids:
                            errors.append(f"integration_contracts.{name}[{index}] references missing evidence {evidence_id!r}")

        dimension_status = {item.get("id"): item.get("status") for item in dimensions}
        if dimension_status.get("environment_build_runtime") != "not_applicable":
            validate_contract_list("network", REQUIRED_NETWORK_CONTRACT_FIELDS)
        if dimension_status.get("animation_timing") != "not_applicable":
            validate_contract_list("animation", REQUIRED_ANIMATION_CONTRACT_FIELDS)
        if dimension_status.get("assets_fonts_icons") != "not_applicable":
            validate_contract_list("asset_sources", REQUIRED_ASSET_SOURCE_FIELDS)

        observations, _ = collect_unique_ids(packet.get("runtime_observations"), "runtime_observations", errors)
        known_ids = dimension_ids | scenario_ids | reference_item_ids | surface_ids
        for index, observation in enumerate(observations):
            where = f"runtime_observations[{index}]"
            if observation.get("outcome") not in {"consistent", "contradicts"}:
                errors.append(f"{where}.outcome must be consistent or contradicts")
            affected_ids = observation.get("affected_ids")
            if not isinstance(affected_ids, list) or not affected_ids:
                errors.append(f"{where}.affected_ids must be a non-empty list")
            else:
                for affected_id in affected_ids:
                    if affected_id not in known_ids:
                        errors.append(f"{where}.affected_ids uses missing id {affected_id!r}")
            evidence_refs = observation.get("evidence_ids")
            if not isinstance(evidence_refs, list) or not evidence_refs:
                errors.append(f"{where}.evidence_ids must be a non-empty list")
            else:
                for evidence_id in evidence_refs:
                    if evidence_id not in evidence_ids:
                        errors.append(f"{where}.evidence_ids references missing evidence {evidence_id!r}")
            if observation.get("outcome") == "contradicts":
                resolution = observation.get("resolution")
                if not isinstance(resolution, dict):
                    blockers.append(f"runtime observation {observation.get('id', index)!r} contradicts target mapping without resolution")
                elif resolution.get("status") not in {"open", "resolved"}:
                    errors.append(f"{where}.resolution.status must be open or resolved")
                elif resolution.get("status") == "open":
                    blockers.append(f"runtime observation {observation.get('id', index)!r} remains unresolved")
                else:
                    require_parameters(resolution, {"target_owner", "target_evidence_ids"}, f"{where}.resolution", errors)
                    for evidence_id in resolution.get("target_evidence_ids", []):
                        if evidence_id not in evidence_ids:
                            errors.append(f"{where}.resolution references missing evidence {evidence_id!r}")

    deviations, _ = collect_unique_ids(packet.get("deviations"), "deviations", errors)
    for index, item in enumerate(deviations):
        where = f"deviations[{index}]"
        for key in ("reference_item_id", "target_change", "reason"):
            require_text(item, key, where, errors)
        if item.get("approved") is not True:
            blockers.append(f"deviation {item.get('id', index)!r} is not approved")

    gate = packet.get("gate")
    if not isinstance(gate, dict):
        errors.append("gate must be an object")
        gate = {}
    declared_allowed = gate.get("implementation_allowed")
    if not isinstance(declared_allowed, bool):
        errors.append("gate.implementation_allowed must be boolean")
    computed_allowed = not errors and not blockers
    if declared_allowed is True and not computed_allowed:
        errors.append("gate.implementation_allowed is true while blockers or schema errors exist")
    if declared_allowed is False and computed_allowed:
        blockers.append("gate.implementation_allowed is false")

    return errors, blockers


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    args = parser.parse_args()
    try:
        errors, blockers = validate(args.packet)
    except ValueError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    for error in errors:
        print(f"ERROR: {error}")
    for blocker in blockers:
        print(f"BLOCKED: {blocker}")
    if errors:
        print(f"Reference Packet invalid: {len(errors)} error(s), {len(blockers)} blocker(s).")
        return 1
    if blockers:
        print(f"Reference Packet valid but implementation blocked: {len(blockers)} blocker(s).")
        return 2
    print("Reference Packet valid; implementation gate is open.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

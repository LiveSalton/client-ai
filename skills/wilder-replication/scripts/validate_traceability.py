#!/usr/bin/env python3
"""Validate bidirectional traceability in a Reference Packet."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def load_packet(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("packet root must be a JSON object")
    return value


def has_text(item: dict[str, Any], key: str) -> bool:
    return isinstance(item.get(key), str) and bool(item[key].strip())


def index_by_id(values: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(values, list):
        return {}
    return {
        item["id"]: item
        for item in values
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }


def validate(packet: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    is_v2 = packet.get("schema_version") == 2
    reference_items = index_by_id(packet.get("reference_items"))
    scenarios = index_by_id(packet.get("scenarios"))
    surfaces = index_by_id(packet.get("surfaces")) if is_v2 else {}
    deviations = index_by_id(packet.get("deviations"))

    for item_id, item in reference_items.items():
        if item.get("status") != "verified":
            continue
        deviation_id = item.get("deviation_id")
        if deviation_id:
            deviation = deviations.get(deviation_id)
            if deviation is None:
                errors.append(f"reference item {item_id!r} uses missing deviation {deviation_id!r}")
            elif deviation.get("approved") is not True:
                errors.append(f"reference item {item_id!r} uses unapproved deviation {deviation_id!r}")
        else:
            for field in ("target_owner", "target_value", "verification_method"):
                if not has_text(item, field):
                    errors.append(f"verified reference item {item_id!r} is missing {field}")
        if is_v2 and item.get("item_type") == "interaction":
            scenario_ids = item.get("scenario_ids")
            if not isinstance(scenario_ids, list) or not scenario_ids:
                errors.append(f"interaction item {item_id!r} has no scenarios")
            else:
                for scenario_id in scenario_ids:
                    scenario = scenarios.get(scenario_id)
                    if scenario is None:
                        errors.append(
                            f"interaction item {item_id!r} uses missing scenario {scenario_id!r}"
                        )
                    elif item_id not in scenario.get("reference_item_ids", []):
                        errors.append(
                            f"interaction item {item_id!r} and scenario {scenario_id!r} are not linked in both directions"
                        )

    scenario_values = packet.get("scenarios")
    if not isinstance(scenario_values, list):
        errors.append("scenarios must be a list")
    else:
        for index, scenario in enumerate(scenario_values):
            if not isinstance(scenario, dict) or scenario.get("status") != "verified":
                continue
            scenario_id = scenario.get("id", index)
            fields = ["target_expected", "verification_method"]
            if is_v2:
                fields.extend(["target_owner", "cleanup_result"])
            for field in fields:
                if not has_text(scenario, field):
                    errors.append(f"verified scenario {scenario_id!r} is missing {field}")
            if is_v2:
                for item_id in scenario.get("reference_item_ids", []):
                    item = reference_items.get(item_id)
                    if item is None:
                        errors.append(
                            f"scenario {scenario_id!r} uses missing reference item {item_id!r}"
                        )
                    elif scenario_id not in item.get("scenario_ids", []):
                        errors.append(
                            f"scenario {scenario_id!r} and reference item {item_id!r} are not linked in both directions"
                        )

    inventory = packet.get("target_inventory")
    mapped_reference_items: set[str] = set()
    mapped_surfaces: set[str] = set()
    if not isinstance(inventory, list):
        errors.append("target_inventory must be a list for Target -> Reference audit")
    else:
        seen: set[str] = set()
        for index, target in enumerate(inventory):
            if not isinstance(target, dict):
                errors.append(f"target_inventory[{index}] must be an object")
                continue
            target_id = target.get("id")
            if not isinstance(target_id, str) or not target_id.strip():
                errors.append(f"target_inventory[{index}].id must be non-empty text")
            elif target_id in seen:
                errors.append(f"duplicate target inventory id {target_id!r}")
            else:
                seen.add(target_id)
            if not has_text(target, "owner"):
                errors.append(f"target_inventory[{index}].owner must be non-empty text")
            reference_id = target.get("reference_item_id")
            reference_surface_id = target.get("reference_surface_id") if is_v2 else None
            deviation_id = target.get("deviation_id")
            link_count = sum(bool(value) for value in (reference_id, reference_surface_id, deviation_id))
            if link_count != 1:
                errors.append(
                    f"target inventory {target_id or index!r} must name exactly one reference_item_id, reference_surface_id, or deviation_id"
                )
            elif reference_id and reference_id not in reference_items:
                errors.append(f"target inventory {target_id or index!r} uses missing reference item {reference_id!r}")
            elif reference_id:
                mapped_reference_items.add(reference_id)
            elif reference_surface_id and reference_surface_id not in surfaces:
                errors.append(
                    f"target inventory {target_id or index!r} uses missing reference surface {reference_surface_id!r}"
                )
            elif reference_surface_id:
                mapped_surfaces.add(reference_surface_id)
            elif deviation_id:
                deviation = deviations.get(deviation_id)
                if deviation is None:
                    errors.append(f"target inventory {target_id or index!r} uses missing deviation {deviation_id!r}")
                elif deviation.get("approved") is not True:
                    errors.append(f"target inventory {target_id or index!r} uses unapproved deviation {deviation_id!r}")

    if is_v2:
        for item_id, item in reference_items.items():
            if (
                item.get("status") == "verified"
                and not item.get("deviation_id")
                and item_id not in mapped_reference_items
            ):
                errors.append(f"verified reference item {item_id!r} has no target inventory mapping")
        for surface_id, surface in surfaces.items():
            if surface.get("status") == "verified" and surface_id not in mapped_surfaces:
                errors.append(f"verified reference surface {surface_id!r} has no target inventory mapping")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    args = parser.parse_args()
    try:
        errors = validate(load_packet(args.packet))
    except ValueError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        print(f"Traceability blocked: {len(errors)} error(s).")
        return 2
    print("Traceability valid in both directions.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

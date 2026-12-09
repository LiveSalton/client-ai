#!/usr/bin/env python3
"""Portable delivery-record checks; never execute project code or approve a design."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

PLATFORMS = ("android", "ios", "flutter")
PARITY = ("components", "tokens", "icons", "interactions", "navigation", "persistence")
STAGES = ("web", "design", "implementation", "acceptance")


def read_json(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object: " + str(path))
    return data


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class Gate:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        self.errors = []

    def need(self, condition, message):
        if not condition:
            self.errors.append(message)
        return bool(condition)

    def text(self, value):
        return isinstance(value, str) and bool(value.strip())

    def strings(self, value):
        return (isinstance(value, list) and bool(value)
                and all(self.text(v) for v in value) and len(value) == len(set(value)))

    def number(self, value):
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

    def obj(self, value, label):
        if not self.need(isinstance(value, dict), label + " must be an object"):
            return {}
        return value

    def array(self, value, label, nonempty=False):
        if not self.need(isinstance(value, list), label + " must be a list"):
            return []
        if nonempty:
            self.need(bool(value), label + " must not be empty")
        return value

    def path(self, value, label, existing=True):
        if not self.need(self.text(value), label + " needs a project-relative path"):
            return None
        relative = Path(value)
        if not self.need(not relative.is_absolute(), label + " must be relative"):
            return None
        path = (self.root / relative).resolve()
        if not self.need(path != self.root and self.root in path.parents,
                         label + " escapes project root"):
            return None
        if existing and not self.need(path.exists(), label + " is missing: " + value):
            return None
        return path

    def artifact(self, value, label):
        path = self.path(value, label)
        if path is not None:
            self.need(path.is_file() and path.stat().st_size > 0, label + " must be a nonempty file")
        return path

    def artifacts(self, value, label):
        paths = self.array(value, label, nonempty=True)
        for i, item in enumerate(paths):
            self.artifact(item, label + "[" + str(i) + "]")
        return paths

    def checks(self, value, label, required=()):
        checks = self.array(value, label, nonempty=True)
        ids = []
        for item in checks:
            item = self.obj(item, label + " item")
            ident = item.get("id")
            self.need(self.text(ident), label + " item needs id")
            ids.append(ident) if self.text(ident) else None
            self.need(item.get("status") == "pass", label + " contains an incomplete check")
            self.need(self.text(item.get("evidence")), label + " check needs evidence")
        self.need(len(ids) == len(set(ids)), label + " has duplicate ids")
        self.need(set(required) <= set(ids), label + " missing ids: " + ", ".join(sorted(set(required) - set(ids))))
        return ids

    def bindings(self, item, targets, label, materialized=()):
        bindings = self.obj(item.get("bindings"), label + ".bindings")
        for target in targets:
            value = bindings.get(target)
            if self.need(self.text(value) and "::" in value, label + " needs " + target + " file::symbol binding"):
                if target in materialized:
                    self.artifact(value.split("::", 1)[0], label + ".bindings." + target)

    def contract(self, path, targets, materialized):
        contract = read_json(path)
        for kind in ("components", "tokens", "icons"):
            items = self.array(contract.get(kind), kind, nonempty=kind != "icons")
            ids = []
            for raw in items:
                item = self.obj(raw, kind + " item")
                ident = item.get("id")
                self.need(self.text(ident), kind + " item needs id")
                if self.text(ident):
                    ids.append(ident)
                if kind != "icons":
                    self.bindings(item, targets, kind, materialized)
                if kind == "components":
                    self.need(self.text(item.get("reuse")), "component needs existing source or new-component reason")
                    self.need(self.strings(item.get("states")), "component needs explicit states")
                elif kind == "tokens":
                    self.token(item)
                else:
                    self.need(self.text(item.get("source")), "icon needs source and license reference")
                    for target in targets:
                        asset = self.obj(item.get(target), "icon." + target)
                        resource = self.path(asset.get("path"), "icon." + target + ".path")
                        if resource and resource.is_dir():
                            self.need(any(p.is_file() for p in resource.rglob("*")), "icon asset container is empty")
                        elif resource:
                            self.need(resource.stat().st_size > 0, "icon file is empty")
                        self.need(asset.get("variant") in ("template", "original"), "icon rendering variant missing")
            self.need(len(ids) == len(set(ids)), kind + " has duplicate IDs")
        matrix = self.obj(contract.get("validation_matrix"), "validation_matrix")
        views = self.array(matrix.get("viewports"), "viewports", True)
        pairs = []
        for view in views:
            view = self.obj(view, "viewport")
            w, h = view.get("width"), view.get("height")
            if self.need(self.number(w) and self.number(h) and w > 0 and h > 0, "invalid viewport dimensions"):
                pairs.append((w, h))
        self.need(len(set(pairs)) >= 2, "need at least two viewport configurations")
        scales = self.array(matrix.get("font_scales"), "font_scales", True)
        valid = [v for v in scales if self.number(v) and v > 0]
        self.need(len(valid) == len(scales) and len(set(valid)) >= 2 and 1 in valid,
                  "font scales need normal (1) and a distinct enlarged value")
        self.need(any(v > 1 for v in valid), "need an enlarged font scale")
        for key in ("themes", "locales"):
            self.need(self.strings(matrix.get(key)), "matrix needs unique nonempty " + key)
        themes = matrix.get("themes")
        if self.strings(themes):
            for token in contract.get("tokens", []):
                if isinstance(token, dict) and token.get("kind") == "color" and isinstance(token.get("canonical"), dict):
                    self.need(set(themes) <= set(token["canonical"]), "color missing supported theme value")
        return contract

    def token(self, item):
        kind, value = item.get("kind"), item.get("canonical")
        if kind == "color":
            values = list(value.values()) if isinstance(value, dict) else [value]
            self.need(bool(values) and all(isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{8}", v) for v in values),
                      "color canonical must be sRGB #RRGGBBAA (or a theme map)")
        elif kind in ("dimension", "duration"):
            value = self.obj(value, "canonical")
            self.need(self.number(value.get("value")) and value.get("unit") == ("lu" if kind == "dimension" else "ms"),
                      "invalid canonical dimension/duration unit or value")
        elif kind == "typography":
            value = self.obj(value, "typography")
            self.need(self.text(value.get("family")), "typography needs family")
            for key in ("size_lu", "weight", "line_height"):
                self.need(self.number(value.get(key)) and value[key] > 0, "typography needs " + key)
        elif kind == "opacity":
            self.need(self.number(value) and 0 <= value <= 1, "invalid opacity")
        else:
            self.need(False, "unknown token kind: " + str(kind))

    def web(self, doc, materialized=()):
        self.need(type(doc.get("schema_version")) is int and doc["schema_version"] == 1, "unsupported schema_version")
        self.need(self.text(doc.get("feature_id")), "feature_id is required")
        scope = self.obj(doc.get("scope"), "scope")
        self.artifact(scope.get("requirements_file"), "requirements_file")
        self.need(self.strings(scope.get("acceptance_ids")), "acceptance_ids must be unique nonempty strings")
        platforms = self.obj(scope.get("platforms"), "scope.platforms")
        targets = ["web"]
        for target in PLATFORMS:
            platform = self.obj(platforms.get(target), "scope." + target)
            required = platform.get("required")
            self.need(isinstance(required, bool), target + ".required must be boolean")
            if required is True:
                targets.append(target)
            elif required is False:
                self.need(self.text(platform.get("reason")) and self.text(platform.get("user_evidence")),
                          target + " exclusion needs reason and user scope evidence")
        self.need(len(targets) > 1, "at least one client target must be required")
        design = self.obj(doc.get("design"), "design")
        entry = self.artifact(design.get("entry"), "Web entry")
        if entry:
            self.need(entry.suffix.lower() in (".html", ".htm"), "Web entry must be HTML")
        self.need(isinstance(design.get("preview_url"), str) and re.match(r"^https?://\S+$", design["preview_url"]),
                  "actual preview_url is required")
        self.artifacts(design.get("files"), "design.files")
        self.artifacts(design.get("preview_evidence"), "preview_evidence")
        self.checks(design.get("checks"), "Web checks", ("interactions", "states", "responsive"))
        path = self.artifact(design.get("contract"), "design contract")
        contract = self.contract(path, targets, ["web", *materialized]) if path and path.is_file() else {}
        return targets, contract

    def file_hashes(self, paths):
        result = {}
        for name in paths:
            path = self.path(name, "snapshot artifact")
            if path is None:
                continue
            files = sorted(path.rglob("*")) if path.is_dir() else [path]
            for child in files:
                resolved = child.resolve()
                if not self.need(self.root in resolved.parents, "snapshot symlink escapes project root"):
                    continue
                if child.is_file():
                    result[child.relative_to(self.root).as_posix()] = hashlib.sha256(child.read_bytes()).hexdigest()
        return dict(sorted(result.items()))

    @staticmethod
    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()

    def binding_paths(self, contract, target):
        for group in ("components", "tokens"):
            for item in contract.get(group, []):
                binding = item.get("bindings", {}).get(target)
                if self.text(binding) and "::" in binding:
                    yield binding.split("::", 1)[0]

    def snapshot(self, doc, targets, contract):
        design = doc["design"]
        paths = [doc["scope"]["requirements_file"], design["entry"], design["contract"], *design["files"]]
        paths.extend(self.binding_paths(contract, "web"))
        for icon in contract.get("icons", []):
            paths.extend(icon[t]["path"] for t in targets)
        files = self.file_hashes(paths)
        # Restarting a preview server or refreshing verification notes is not a design change.
        metadata = {k: design[k] for k in ("entry", "files", "contract")}
        digest = self.digest({"feature_id": doc["feature_id"], "scope": doc["scope"], "design": metadata, "files": files})
        return {"files": files, "digest": digest}

    def source_paths(self, doc, target, files):
        # Shared theme/component bindings are dependencies even when unchanged by this task.
        path = self.path(doc.get("design", {}).get("contract"), "design contract")
        paths = list(files)
        if path and path.is_file():
            paths.extend(self.binding_paths(read_json(path), target))
        return paths

    def check(self, doc, stage):
        materialized = [t for t in PLATFORMS if doc.get("scope", {}).get("platforms", {}).get(t, {}).get("required") is True] if stage in ("implementation", "acceptance") else []
        targets, contract = self.web(doc, materialized)
        if self.errors or stage == "web":
            return
        current = self.snapshot(doc, targets, contract)
        self.need(doc["design"].get("snapshot") == current, "design snapshot missing or stale; freeze and seek current user approval")
        approval = self.obj(doc["design"].get("approval"), "design.approval")
        self.need(approval.get("by") == "user", "only an actual user design approval may be recorded")
        self.need(self.text(approval.get("quote")) and self.text(approval.get("evidence")), "approval needs real quote and traceable source")
        self.need(approval.get("design_digest") == current["digest"], "approval must refer to current design digest")
        if stage == "design":
            return
        impl = self.obj(doc.get("implementation"), "implementation")
        acceptance = doc["scope"]["acceptance_ids"]
        for target in targets[1:]:
            item = self.obj(impl.get(target), "implementation." + target)
            files = self.artifacts(item.get("files"), target + ".files")
            self.need(item.get("design_digest") == current["digest"], target + " design digest is stale")
            source_digest = self.digest(self.file_hashes(self.source_paths(doc, target, files)))
            self.need(item.get("source_digest") == source_digest, target + " source_digest missing or stale")
            ids = self.checks(item.get("checks"), target + " checks")
            self.need(bool(set(ids) & set(acceptance)), target + " checks must cover an acceptance ID")
            parity = self.obj(item.get("parity"), target + ".parity")
            for key in PARITY:
                check = self.obj(parity.get(key), target + ".parity." + key)
                self.need(check.get("status") == "pass" and self.text(check.get("evidence")), target + " parity incomplete: " + key)
            if stage == "acceptance":
                self.artifacts(item.get("runtime_evidence"), target + ".runtime_evidence")
                self.need(item.get("runtime_source_digest") == source_digest, target + " runtime evidence is stale")
                self.checks(item.get("runtime_checks"), target + " runtime_checks", acceptance)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("init", "snapshot", "check", "implementation-digest"))
    parser.add_argument("--root", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--stage", choices=STAGES)
    parser.add_argument("--platform", choices=PLATFORMS)
    args = parser.parse_args(argv)
    try:
        gate = Gate(args.root)
        manifest = gate.path(args.manifest, "manifest", existing=args.command != "init")
        if gate.errors:
            raise ValueError("; ".join(gate.errors))
        if args.command == "init":
            contract = manifest.with_name(manifest.stem + ".contract.json")
            if manifest.exists() or contract.exists():
                raise ValueError("refusing to overwrite existing receipt or contract")
            assets = Path(__file__).resolve().parents[1] / "assets"
            doc = read_json(assets / "feature-flow.template.json")
            doc["design"]["contract"] = contract.relative_to(gate.root).as_posix()
            manifest.parent.mkdir(parents=True, exist_ok=True)
            write_json(contract, read_json(assets / "design-contract.template.json"))
            write_json(manifest, doc)
        else:
            doc = read_json(manifest)
            if args.command == "check":
                if not args.stage:
                    raise ValueError("check requires --stage")
                gate.check(doc, args.stage)
            elif args.command == "implementation-digest":
                if not args.platform:
                    raise ValueError("implementation-digest requires --platform")
                item = gate.obj(doc.get("implementation", {}).get(args.platform), "platform implementation")
                files = gate.artifacts(item.get("files"), "implementation.files")
                digest = gate.digest(gate.file_hashes(gate.source_paths(doc, args.platform, files)))
                if not gate.errors:
                    print(json.dumps({"source_digest": digest}))
                    return 0
            else:
                targets, contract = gate.web(doc)
                if not gate.errors:
                    doc["design"]["snapshot"] = gate.snapshot(doc, targets, contract)
                if not gate.errors:
                    doc["design"]["approval"] = None
                    write_json(manifest, doc)
        if gate.errors:
            print(json.dumps({"status": "BLOCKED", "errors": gate.errors}, ensure_ascii=False))
            return 1
        result = {"status": "PASS", "command": args.command, "stage": args.stage}
        if args.command == "snapshot":
            result["design_digest"] = doc["design"]["snapshot"]["digest"]
            result["approval_cleared"] = True
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(json.dumps({"status": "ERROR", "message": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

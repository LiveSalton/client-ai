"""Run-scoped inputs and network evidence; no application defaults."""
import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

def normalized(word):
    return " ".join(unicodedata.normalize("NFKC", word).strip().casefold().split())


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    serialized = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        handle.write(serialized)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def validate_context(context):
    target = context.get("target", {})
    for key in ("package_name", "country", "language"):
        if not isinstance(target.get(key), str) or not target[key].strip():
            raise ValueError("context.target requires " + key)
    if target.get("platform") != "android" or target.get("store") != "google_play":
        raise ValueError("Only Android / Google Play contexts are supported")
    if not re.fullmatch(r"[A-Za-z]{2}", target["country"]):
        raise ValueError("country requires ISO-2")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", target["package_name"]):
        raise ValueError("Invalid Android package name")
    if not re.fullmatch(r"[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{2,8})*", target["language"]):
        raise ValueError("language requires an explicit locale or language code")
    for seed in context.get("seeds", []):
        value = seed.get("relevance")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100 or not seed.get("basis"):
            raise ValueError("Each seed requires relevance 0-100 and a functional basis")
    keys = [normalized(seed["keyword"]) for seed in context.get("seeds", [])]
    if any(not key for key in keys) or len(keys) != len(set(keys)):
        raise ValueError("Duplicate normalized context seeds")
    return target


def seed_rows(context):
    validate_context(context)
    return [{"keyword": item["keyword"], "normalized": normalized(item["keyword"]),
             "origin": "PRODUCT_SEED", "feature": {"score": item["relevance"],
             "basis": item["basis"]}, "cluster": item.get("cluster"), "evidence": []}
            for item in context.get("seeds", [])]



def validate_network_evidence(document):
    for row in document.get("keywords", []):
        for obs in row.get("evidence", []):
            if obs.get("acquisition") != "network":
                raise ValueError("Only observations acquired in network queries are accepted")
            if not obs.get("query_ref") or not obs.get("source_ref"):
                raise ValueError("Network observations require query_ref and source_ref")


def redact_credentials(value, secrets=()):
    if isinstance(value, dict):
        return {key: "[redacted]" if any(term in key.lower() for term in ("token", "authorization", "api_key", "secret")) else redact_credentials(item, secrets) for key, item in value.items()}
    if isinstance(value, list):
        return [redact_credentials(item, secrets) for item in value]
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(secret, "[redacted]")
    return value

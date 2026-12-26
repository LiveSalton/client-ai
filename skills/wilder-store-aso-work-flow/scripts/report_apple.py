"""Optional Apple transaction and refund lookup for known transaction IDs."""
import base64
import json
import subprocess
import time
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


def _b64(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _jwt(cfg, root):
    now = int(time.time())
    header = {"alg": "ES256", "kid": cfg["key_id"], "typ": "JWT"}
    payload = {"iss": cfg["issuer_id"], "iat": now - 30, "exp": now + 900,
               "aud": "appstoreconnect-v1", "bid": cfg["app_identifier"]}
    message = ".".join(_b64(json.dumps(x, separators=(",", ":")).encode()) for x in (header, payload))
    key = Path(cfg["key_filepath"]).expanduser()
    if not key.is_absolute():
        key = root / key
    der = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(key)],
                         input=message.encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout
    if len(der) < 8 or der[0] != 0x30:
        raise ValueError("invalid signature")
    i = 2 if der[1] < 128 else 2 + (der[1] & 127)
    if der[i] != 2:
        raise ValueError("invalid signature")
    n = der[i + 1]
    r = der[i + 2:i + 2 + n].lstrip(b"\0")
    i += 2 + n
    if der[i] != 2:
        raise ValueError("invalid signature")
    n = der[i + 1]
    s = der[i + 2:i + 2 + n].lstrip(b"\0")
    return message + "." + _b64(r.rjust(32, b"\0") + s.rjust(32, b"\0"))


def collect_apple_history(root, app_id, config_path, ids_path):
    if not config_path or not ids_path:
        return {"status": "unconfigured", "lookups": []}
    try:
        def path(value):
            p = Path(value).expanduser()
            return p if p.is_absolute() else root / p
        cfg = json.loads(path(config_path).read_text())
        if cfg["app_identifier"] != app_id:
            raise ValueError("bundle mismatch")
        ids = json.loads(path(ids_path).read_text())
        if not isinstance(ids, list) or not all(isinstance(i, str) and i.isdigit() for i in ids):
            raise ValueError("transaction IDs must be a JSON list of digit strings")
        token = _jwt(cfg, root)
        out = []
        for index, transaction in enumerate(dict.fromkeys(ids), 1):
            entry = {"lookup": index}
            for label, endpoint in (("orders", "history"), ("refunds", "refund/lookup")):
                try:
                    revision, total, seen = "", 0, set()
                    for _ in range(50):
                        url = f"https://api.storekit.apple.com/inApps/v2/{endpoint}/{quote(transaction, safe='')}"
                        if revision:
                            url += "?" + urlencode({"revision": revision})
                        req = Request(url, headers={"Authorization": "Bearer " + token})
                        with urlopen(req, timeout=30) as response:
                            result = json.load(response)
                        total += len(result.get("signedTransactions", []))
                        if not result.get("hasMore"):
                            break
                        revision = result.get("revision", "")
                        if not revision or revision in seen:
                            raise ValueError("invalid revision")
                        seen.add(revision)
                    else:
                        raise ValueError("page limit")
                    entry[label] = {"status": "ok", "count": total}
                except Exception as exc:
                    entry[label] = {"status": "error", "message": type(exc).__name__}
            out.append(entry)
        all_ok = bool(out) and all(item[key]["status"] == "ok" for item in out for key in ("orders", "refunds"))
        return {"status": "ok" if all_ok else ("partial" if out else "unconfigured"), "lookups": out,
                "scope": "仅覆盖提供的交易所属客户，同一客户多条输入可能重复；仅统计 Apple 返回的签名条数，未解码验签或核对金额。"}
    except Exception as exc:
        return {"status": "error", "message": type(exc).__name__, "lookups": []}

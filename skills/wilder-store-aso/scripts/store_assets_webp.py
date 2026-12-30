#!/usr/bin/env python3
"""Dual-store Fastlane asset WebP <-> 24-bit RGB PNG lifecycle tool.

Pre-publish (`restore`): convert archived `.webp` store assets back into verified
24-bit RGB `.png` (`bit_depth=8`, `color_type=2`) required by Google Play `supply`
and App Store Connect `deliver`.
Post-publish (`compress`): compress `.png` store assets into SHA-deduplicated
`.webp` using Google `libwebp` (`cwebp -q 75 -m 6`, matching Android Studio's
Convert to WebP defaults) so multi-locale copies stay tiny in Git.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Iterable

PNG_SIG = b"\x89PNG\r\n\x1a\n"
FASTLANE_CANDIDATES = ("docs/fastlane", "fastlane", "android/fastlane", "ios/fastlane")


def discover_asset_dirs(root: Path, explicit_paths: list[str] | None) -> list[Path]:
    if explicit_paths:
        dirs: list[Path] = []
        for raw in explicit_paths:
            p = Path(raw)
            if not p.is_absolute():
                p = root / p
            if not p.exists():
                raise FileNotFoundError(f"Path not found: {p}")
            dirs.append(p.resolve())
        return sorted(set(dirs))

    found: set[Path] = set()
    for rel in FASTLANE_CANDIDATES:
        base = root / rel
        if not base.is_dir():
            continue
        android_meta = base / "metadata" / "android"
        if android_meta.is_dir():
            for img_dir in android_meta.glob("*/images"):
                if img_dir.is_dir():
                    found.add(img_dir.resolve())
        screenshots = base / "screenshots"
        if screenshots.is_dir():
            found.add(screenshots.resolve())
    return sorted(found)


def iter_images(dirs: Iterable[Path], suffix: str) -> list[Path]:
    ext = suffix.lower()
    files: set[Path] = set()
    for d in dirs:
        if d.is_file() and d.suffix.lower() == ext:
            files.add(d)
        elif d.is_dir():
            for p in d.rglob("*"):
                if p.is_file() and p.suffix.lower() == ext:
                    files.add(p)
    return sorted(files)


def verify_png_rgb24(data: bytes) -> tuple[int, int]:
    if len(data) < 26 or data[:8] != PNG_SIG or data[12:16] != b"IHDR":
        raise ValueError("Invalid PNG header")
    width, height, bit_depth, color_type = struct.unpack(">IIBB", data[16:26])
    if bit_depth != 8 or color_type != 2:
        raise ValueError(f"Expected 24-bit RGB PNG (depth=8, type=2), got depth={bit_depth}, type={color_type}")
    return width, height


def _require_pillow():
    try:
        from PIL import Image  # type: ignore
        return Image
    except ImportError as exc:
        raise RuntimeError("Pillow is required (`pip install pillow` or `uv run --with pillow ...`).") from exc


def _image_size(path_or_bytes: Path | bytes) -> tuple[int, int, str]:
    Image = _require_pillow()
    src = io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, bytes) else path_or_bytes
    with Image.open(src) as im:
        return im.size[0], im.size[1], (im.format or "").upper()


def _encode_webp(src: Path, quality: int, method: int, cwebp_bin: str | None) -> tuple[bytes, str]:
    if cwebp_bin:
        data = subprocess.check_output(
            [cwebp_bin, "-quiet", "-q", str(quality), "-m", str(method), str(src), "-o", "-"]
        )
        return data, "cwebp"
    Image = _require_pillow()
    buf = io.BytesIO()
    with Image.open(src) as im:
        im.save(buf, format="WEBP", quality=quality, method=method)
    return buf.getvalue(), "pillow-libwebp"


def _encode_png_rgb24(src: Path) -> bytes:
    Image = _require_pillow()
    buf = io.BytesIO()
    with Image.open(src) as im:
        rgb = im.convert("RGB")
        rgb.save(buf, format="PNG", optimize=True)
    data = buf.getvalue()
    verify_png_rgb24(data)
    return data


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def run_status(dirs: list[Path]) -> dict:
    pngs = iter_images(dirs, ".png")
    webps = iter_images(dirs, ".webp")

    def summarize(paths: list[Path]) -> tuple[int, float, int, float]:
        total = 0
        uniq: dict[str, int] = {}
        for p in paths:
            raw = p.read_bytes()
            total += len(raw)
            uniq[hashlib.sha256(raw).hexdigest()] = len(raw)
        return len(paths), round(total / 1048576, 2), len(uniq), round(sum(uniq.values()) / 1048576, 2)

    pn, pmb, pu, pumb = summarize(pngs)
    wn, wmb, wu, wumb = summarize(webps)
    return {
        "action": "status",
        "dirs_scanned": len(dirs),
        "png": {"count": pn, "disk_mb": pmb, "unique_blobs": pu, "unique_mb": pumb},
        "webp": {"count": wn, "disk_mb": wmb, "unique_blobs": wu, "unique_mb": wumb},
        "ready_for_store_upload": (wn == 0 and pn > 0),
    }


def run_compress(
    dirs: list[Path],
    quality: int,
    method: int,
    keep_source: bool,
    dry_run: bool,
    backup_dir: Path | None,
    root: Path,
    require_cwebp: bool,
) -> dict:
    root = root.resolve()
    pngs = iter_images(dirs, ".png")
    if not pngs:
        return {"action": "compress", "status": "noop", "converted": 0, "dirs_scanned": len(dirs)}
    cwebp_bin = shutil.which("cwebp")
    if require_cwebp and not cwebp_bin:
        raise RuntimeError("`cwebp` not found in PATH. Install `webp` (e.g. `brew install webp`) or pass --allow-pillow-fallback.")

    cache: dict[str, tuple[bytes, tuple[int, int], str]] = {}
    before_bytes = 0
    after_bytes = 0
    uniq_out: dict[str, int] = {}
    encoder_used = ""

    for src in pngs:
        raw = src.read_bytes()
        before_bytes += len(raw)
        h = hashlib.sha256(raw).hexdigest()
        w, ht, _ = _image_size(raw)
        if h not in cache:
            out_bytes, encoder_used = _encode_webp(src, quality, method, cwebp_bin)
            ow, oh, ofmt = _image_size(out_bytes)
            if ofmt != "WEBP" or (ow, oh) != (w, ht):
                raise ValueError(f"WebP verification failed for {src}: fmt={ofmt}, size={(ow, oh)} != {(w, ht)}")
            cache[h] = (out_bytes, (w, ht), encoder_used)
        out_bytes, _, encoder_used = cache[h]
        after_bytes += len(out_bytes)
        uniq_out[hashlib.sha256(out_bytes).hexdigest()] = len(out_bytes)
        if not dry_run:
            if backup_dir:
                rel = src.relative_to(root) if src.is_relative_to(root) else Path(src.name)
                bpath = backup_dir / rel
                bpath.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, bpath)
            _atomic_write(src.with_suffix(".webp"), out_bytes)
            if not keep_source:
                src.unlink()

    return {
        "action": "compress",
        "status": "dry_run" if dry_run else "ok",
        "encoder": encoder_used,
        "quality": quality,
        "method": method,
        "converted": len(pngs),
        "unique_encoded": len(cache),
        "disk_before_mb": round(before_bytes / 1048576, 2),
        "disk_after_mb": round(after_bytes / 1048576, 2),
        "git_unique_mb": round(sum(uniq_out.values()) / 1048576, 2),
        "kept_source": keep_source,
    }


def run_restore(dirs: list[Path], keep_source: bool, dry_run: bool) -> dict:
    webps = iter_images(dirs, ".webp")
    if not webps:
        return {"action": "restore", "status": "noop", "restored": 0, "dirs_scanned": len(dirs)}

    cache: dict[str, tuple[bytes, tuple[int, int]]] = {}
    before_bytes = 0
    after_bytes = 0

    for src in webps:
        raw = src.read_bytes()
        before_bytes += len(raw)
        h = hashlib.sha256(raw).hexdigest()
        w, ht, fmt = _image_size(raw)
        if fmt != "WEBP":
            raise ValueError(f"Expected WEBP source, got {fmt}: {src}")
        if h not in cache:
            png_bytes = _encode_png_rgb24(src)
            pw, ph = verify_png_rgb24(png_bytes)
            if (pw, ph) != (w, ht):
                raise ValueError(f"PNG dimension mismatch for {src}: {(pw, ph)} != {(w, ht)}")
            cache[h] = (png_bytes, (pw, ph))
        png_bytes, _ = cache[h]
        after_bytes += len(png_bytes)
        if not dry_run:
            _atomic_write(src.with_suffix(".png"), png_bytes)
            if not keep_source:
                src.unlink()

    return {
        "action": "restore",
        "status": "dry_run" if dry_run else "ok",
        "restored": len(webps),
        "unique_decoded": len(cache),
        "png_format": "RGB 24-bit (bit_depth=8, color_type=2)",
        "disk_before_mb": round(before_bytes / 1048576, 2),
        "disk_after_mb": round(after_bytes / 1048576, 2),
        "kept_source": keep_source,
    }


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=argparse.SUPPRESS, help="Project root for auto-discovering Fastlane image dirs.")
    common.add_argument("--paths", action="append", default=argparse.SUPPRESS, help="Explicit asset dir or file (repeatable).")

    p = argparse.ArgumentParser(
        description="Store Fastlane assets WebP <-> 24-bit RGB PNG lifecycle tool.",
        parents=[common],
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", parents=[common], help="Inspect current PNG vs WebP counts and upload readiness.")

    pc = sub.add_parser("compress", parents=[common], help="Post-publish: compress PNGs to SHA-deduplicated WebP.")
    pc.add_argument("--quality", type=int, default=75, help="WebP quality (default: 75, Android Studio default).")
    pc.add_argument("--method", type=int, default=6, help="WebP compression method 0..6 (default: 6).")
    pc.add_argument("--keep-source", action="store_true", help="Keep original .png files after writing .webp.")
    pc.add_argument("--backup-dir", help="Optional dir (e.g. temp/store-kit-backup) to archive lossless PNGs.")
    pc.add_argument("--allow-pillow-fallback", action="store_true", help="Fallback to Pillow libwebp if cwebp is absent.")
    pc.add_argument("--dry-run", action="store_true", help="Measure without modifying files.")

    pr = sub.add_parser("restore", parents=[common], help="Pre-publish: restore WebP assets to verified 24-bit RGB PNG.")
    pr.add_argument("--keep-source", action="store_true", help="Keep .webp files after writing .png.")
    pr.add_argument("--dry-run", action="store_true", help="Verify decoding without modifying files.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(getattr(args, "root", ".")).resolve()
    paths = getattr(args, "paths", None)
    try:
        dirs = discover_asset_dirs(root, paths)
        if args.cmd == "status":
            res = run_status(dirs)
        elif args.cmd == "compress":
            backup = Path(args.backup_dir).resolve() if args.backup_dir else None
            res = run_compress(
                dirs,
                quality=args.quality,
                method=args.method,
                keep_source=args.keep_source,
                dry_run=args.dry_run,
                backup_dir=backup,
                root=root,
                require_cwebp=not args.allow_pillow_fallback,
            )
        else:
            res = run_restore(dirs, keep_source=args.keep_source, dry_run=args.dry_run)
    except FileNotFoundError as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Create deterministic visual-diff artifacts for two screenshots."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--allow-resize", action="store_true")
    parser.add_argument("--threshold", type=int, default=16)
    args = parser.parse_args()

    if not 0 <= args.threshold <= 255:
        parser.error("--threshold must be between 0 and 255")

    reference = Image.open(args.reference).convert("RGBA")
    target = Image.open(args.target).convert("RGBA")
    original_target_size = target.size
    resized = False
    if reference.size != target.size:
        if not args.allow_resize:
            parser.error(
                f"image sizes differ: reference={reference.size}, target={target.size}; "
                "capture comparable screenshots or pass --allow-resize explicitly"
            )
        target = target.resize(reference.size, Image.Resampling.LANCZOS)
        resized = True

    args.output_dir.mkdir(parents=True, exist_ok=True)
    diff = ImageChops.difference(reference, target)
    emphasized = ImageEnhance.Contrast(diff).enhance(4.0)
    overlay = Image.blend(reference, target, 0.5)
    side_by_side = Image.new("RGBA", (reference.width * 2, reference.height))
    side_by_side.paste(reference, (0, 0))
    side_by_side.paste(target, (reference.width, 0))

    diff.save(args.output_dir / "diff.png")
    emphasized.save(args.output_dir / "diff_emphasized.png")
    overlay.save(args.output_dir / "overlay.png")
    side_by_side.save(args.output_dir / "side_by_side.png")

    if hasattr(diff, "get_flattened_data"):
        pixels = list(diff.get_flattened_data())
    else:
        pixels = list(diff.getdata())
    total_pixels = len(pixels)
    absolute_sum = sum(sum(pixel[:3]) for pixel in pixels)
    changed_pixels = sum(max(pixel[:3]) > args.threshold for pixel in pixels)
    metrics = {
        "reference": str(args.reference.resolve()),
        "target": str(args.target.resolve()),
        "reference_size": list(reference.size),
        "target_original_size": list(original_target_size),
        "target_resized": resized,
        "threshold": args.threshold,
        "mean_absolute_rgb_error": round(absolute_sum / (total_pixels * 3), 6),
        "changed_pixel_ratio": round(changed_pixels / total_pixels, 6),
        "pixel_count": total_pixels,
    }
    metrics_path = args.output_dir / "metrics.json"
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"Artifacts written to {args.output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

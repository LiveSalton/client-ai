"""Summarize actual presentation intervals per interaction; never bridge idle gaps."""
import argparse
import json
import math
from pathlib import Path


def p95(values):
    return round(sorted(values)[math.ceil(len(values) * .95) - 1], 2)


def summarize(data, hz, warmup, window_ms):
    if not math.isfinite(hz) or hz <= 0 or warmup < 0 or window_ms <= 0:
        raise ValueError("Invalid refresh rate, warmup or time window.")
    samples = data["samples"][warmup:]
    if not samples:
        raise ValueError("No measured samples after warmup.")
    gaps, build, raster, counts, coverage = [], [], [], [], []
    for index, sample in enumerate(samples):
        period = sample.get("period_ns")
        if period is not None and abs(period * hz / 1e9 - 1) > .03:
            raise ValueError(f"Sample {index}: refresh period disagrees with --hz.")
        start_us = sample.get("t")  # optional VM monotonic marker on matching device clock
        stamps = sorted({n for n in sample["sf"] if isinstance(n, int)
                         and 0 < n < 2**63 - 1 and (start_us is None or n >= start_us * 1000)})
        stamps = [n for n in stamps if n - stamps[0] <= window_ms * 1_000_000]
        if len(stamps) < 2:
            raise ValueError(f"Sample {index}: fewer than two valid presents.")
        counts.append(len(stamps))
        coverage.append(round((stamps[-1] - stamps[0]) / 1e6, 2))
        gaps.extend((b - a) / 1e6 for a, b in zip(stamps, stamps[1:]))
        if start_us is not None and data.get("events"):
            next_index = warmup + index + 1
            next_us = (data["samples"][next_index]["t"] if next_index < len(data["samples"])
                       else start_us + window_ms * 1000 + 1_000_000)
            frames = [e for e in data["events"] if start_us <= e["startTime"] < next_us]
            if not frames:
                raise ValueError(f"Sample {index}: no engine frames after marker.")
            first = min(e["startTime"] for e in frames)
            for event in frames:
                if event["startTime"] - first < window_ms * 1000:
                    build.append(event["build"] / 1000)
                    raster.append(event["raster"] / 1000)
    slow = sum(dt > 1500 / hz for dt in gaps)
    return {"samples": len(samples), "window_ms": window_ms, "frame_budget_ms": round(1000/hz, 3),
            "present_counts": counts, "covered_ms_per_sample": coverage, "intervals": len(gaps), "present_fps": round(1000*len(gaps)/sum(gaps), 1),
            "present_gap_p95_ms": p95(gaps), "worst_gap_ms": round(max(gaps), 2),
            "long_intervals": slow, "long_interval_pct": round(100*slow/len(gaps), 2),
            "ui_p95_ms": p95(build) if build else None, "raster_p95_ms": p95(raster) if raster else None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--hz", required=True, type=float)
    parser.add_argument("--warmup", default=2, type=int)
    parser.add_argument("--window-ms", default=240, type=int)
    args = parser.parse_args()
    try:
        print(json.dumps(summarize(json.loads(args.trace.read_text()), args.hz, args.warmup,
                                   args.window_ms), indent=2, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError) as error:
        parser.exit(2, f"Invalid trace: {error}\n")

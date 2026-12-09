"""Capture Android presentation timestamps for two user-selected tap targets."""
import argparse
import json
import shlex
import subprocess
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("serial", "package", "layer"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--points", type=int, nargs=4, required=True,
                        metavar=("AX", "AY", "BX", "BY"))
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--samples", type=int, default=12)
    args = parser.parse_args()
    if args.samples < 3 or min(args.points) < 0:
        parser.error("Need at least 3 interactions and nonnegative screen coordinates.")
    if args.out.exists():
        parser.error("Choose a new output file.")

    def shell(*argv):
        return subprocess.check_output(
            ["adb", "-s", args.serial, "shell", shlex.join(argv)],
            text=True, timeout=10).strip()

    def latency():
        lines = shell("dumpsys", "SurfaceFlinger", "--latency", args.layer).splitlines()
        if not lines or not lines[0].strip().isdigit() or int(lines[0]) <= 0:
            raise ValueError("No refresh period for the named layer. Inspect a FrameTimeline trace.")
        stamps = set()
        for line in lines[1:]:
            cols = line.split()
            if len(cols) == 3 and cols[1].isdigit():
                stamp = int(cols[1])
                if 0 < stamp < 2**63 - 1:
                    stamps.add(stamp)
        return int(lines[0]), stamps

    if args.layer not in shell("dumpsys", "SurfaceFlinger", "--list").splitlines():
        parser.error("Layer name must match exactly.")
    pid = shell("pidof", args.package)
    if not pid:
        parser.error("App is not running.")
    samples = []
    for i in range(args.samples):
        before_period, before = latency()
        xy = args.points[2:] if i % 2 else args.points[:2]
        shell("input", "tap", *map(str, xy))
        time.sleep(.80)
        period, after = latency()
        stamps = sorted(after - before)
        if before_period != period or len(stamps) < 2 or shell("pidof", args.package) != pid:
            parser.error(f"Unusable sample {i+1}: refresh rate, layer data or PID changed.")
        samples.append({"xy": xy, "period_ns": period, "sf": stamps})
        time.sleep(.65)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as handle:
        json.dump({"package": args.package, "serial": args.serial, "pid": pid,
                   "layer": args.layer, "samples": samples}, handle)


if __name__ == "__main__":
    main()

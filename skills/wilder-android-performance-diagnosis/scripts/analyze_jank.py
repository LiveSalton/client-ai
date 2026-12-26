#!/usr/bin/env python3
"""
Zero-dependency Android FPS/Jank analyzer for:
  1. `dumpsys gfxinfo <pkg> framestats` (.gfx files)
  2. `atrace -a <pkg> gfx view res` (.trace files)
  3. `am profile start --streaming <pkg>` ART method traces (.trace files)

Examples:
  python3 analyze_jank.py --gfx before-open-*.gfx --window TargetActivity
  python3 analyze_jank.py --trace before-*.trace
  python3 analyze_jank.py --art-trace prof.trace --watch-method getPlaceholderDrawable
"""

import argparse
import glob
import math
import re
import statistics as st
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path


def expand_inputs(patterns):
    files = []
    for pat in patterns:
        matched = sorted(glob.glob(pat))
        if matched:
            files.extend(Path(m) for m in matched)
        else:
            p = Path(pat)
            if p.exists():
                files.append(p)
    return files


def parse_gfx(path: Path, window_suffix: str, budget_ms: float):
    win = None
    in_profile = False
    normal_rows = []
    flagged_rows = []

    for line in path.read_text(errors="ignore").splitlines():
        if line.startswith("Window: "):
            parts = line.split()
            win = parts[1].split(".")[-1] if len(parts) > 1 else ""
        elif "---PROFILEDATA---" in line:
            in_profile = not in_profile
        elif in_profile and (not window_suffix or win == window_suffix) and re.match(r"^\d+,", line):
            cols = list(map(int, line.rstrip(",").split(",")))
            if len(cols) >= 14 and 0 < cols[1] < cols[13] < 2**62:
                if cols[0] == 0:
                    normal_rows.append(cols)
                else:
                    flagged_rows.append(cols)

    def calc_ms(rows):
        return sorted((r[13] - r[1]) / 1e6 for r in rows)

    normal_ms = calc_ms(normal_rows)
    all_ms = calc_ms(normal_rows + flagged_rows)

    def p95(vals):
        if not vals:
            return 0.0
        idx = max(0, math.ceil(0.95 * len(vals)) - 1)
        return vals[idx]

    return {
        "file": path.name,
        "n": len(normal_ms),
        "flagged": len(flagged_rows),
        "over": sum(v > budget_ms for v in normal_ms),
        "over50": sum(v > 50.0 for v in normal_ms),
        "over100": sum(v > 100.0 for v in normal_ms),
        "peak": normal_ms[-1] if normal_ms else 0.0,
        "p95": p95(normal_ms),
        "all_n": len(all_ms),
        "all_over": sum(v > budget_ms for v in all_ms),
        "flagged_peak": max(((r[13] - r[1]) / 1e6 for r in flagged_rows), default=0.0),
    }


def run_gfx(patterns, window_suffix: str, refresh_hz: float):
    files = expand_inputs(patterns)
    if not files:
        print("No matching .gfx files found.", file=sys.stderr)
        sys.exit(1)

    budget_ms = 1000.0 / refresh_hz
    results = [parse_gfx(f, window_suffix, budget_ms) for f in files]

    print(f"=== GFXINFO FRAMESTATS SUMMARY (window={window_suffix or 'ALL'}, budget={budget_ms:.2f}ms @ {refresh_hz:g}Hz) ===")
    print(f"{'File':<32} {'N':>4} {'Peak ms':>9} {'P95 ms':>8} {'>Budget':>8} {'>50/>100':>9} {'Flagged(max)':>14}")
    for r in results:
        print(
            f"{r['file']:<32} {r['n']:>4} {r['peak']:>9.2f} {r['p95']:>8.2f} "
            f"{r['over']:>4}/{r['n']:<3} {r['over50']:>4}/{r['over100']:<4} "
            f"{r['flagged']:>3} ({r['flagged_peak']:>6.1f}ms)"
        )

    valid = [r for r in results if r["n"] > 0]
    if valid:
        med_peak = st.median(r["peak"] for r in valid)
        med_p95 = st.median(r["p95"] for r in valid)
        tot_over = sum(r["over"] for r in valid)
        tot_n = sum(r["n"] for r in valid)
        tot_50 = sum(r["over50"] for r in valid)
        tot_100 = sum(r["over100"] for r in valid)
        tot_all_over = sum(r["all_over"] for r in valid)
        tot_all_n = sum(r["all_n"] for r in valid)
        pct = (100.0 * tot_over / tot_n) if tot_n else 0.0
        print("-" * 92)
        print(
            f"MEDIAN/TOTAL ({len(valid)} runs): "
            f"peak_med={med_peak:.2f}ms | p95_med={med_p95:.2f}ms | "
            f">budget={tot_over}/{tot_n} ({pct:.2f}%) | >50/>100={tot_50}/{tot_100} | "
            f"with_flagged={tot_all_over}/{tot_all_n}"
        )


def parse_trace(path: Path):
    lines = path.read_text(errors="ignore").splitlines()
    main_tid = None
    b_re = re.compile(r"\s*\S+-(\d+)\s+.*?\s+(\d+\.\d+):\s+tracing_mark_write:\s+([BE])\|(.*)")

    for line in lines:
        if "Choreographer#doFrame" in line and "tracing_mark_write: B|" in line:
            m = b_re.match(line)
            if m:
                main_tid = m.group(1)
                break

    if not main_tid:
        return None

    stack = []
    frames = []
    cur_frame = None

    for line in lines:
        m = b_re.match(line)
        if not m or m.group(1) != main_tid:
            continue
        ts = float(m.group(2)) * 1000.0
        typ = m.group(3)
        rest = m.group(4)
        if typ == "B":
            name = rest.split("|", 1)[1].strip() if "|" in rest else rest.strip()
            node = {"name": name, "start": ts, "end": None, "children": []}
            if stack:
                stack[-1]["children"].append(node)
            stack.append(node)
            if name.startswith("Choreographer#doFrame"):
                cur_frame = node
        elif typ == "E" and stack:
            node = stack.pop()
            node["end"] = ts
            if node is cur_frame:
                frames.append(node)
                cur_frame = None

    def dur(n):
        return (n["end"] - n["start"]) if n["end"] is not None else 0.0

    def collect_rv(node, creates, binds):
        if node["name"] == "RV CreateView":
            creates.append(node)
        elif node["name"] == "RV OnBindView":
            binds.append(node)
        for ch in node["children"]:
            collect_rv(ch, creates, binds)

    frame_stats = []
    for idx, f in enumerate(frames):
        creates, binds = [], []
        collect_rv(f, creates, binds)
        frame_stats.append({
            "idx": idx,
            "node": f,
            "dur": dur(f),
            "creates": creates,
            "binds": binds,
            "create_ms": sum(dur(c) for c in creates),
            "bind_ms": sum(dur(b) for b in binds),
        })

    if not frame_stats:
        return None

    # Primary focus: frame with the most RV OnBindView (fallback to heaviest RV CreateView / longest frame)
    target = max(
        frame_stats,
        key=lambda x: (len(x["binds"]), len(x["creates"]), x["dur"]),
    )

    by_ctx = defaultdict(lambda: defaultdict(lambda: [0, 0.0]))

    def walk_breakdown(n, ctx="root"):
        d = dur(n)
        nm = n["name"]
        if ctx == "root" and nm in ("measure", "layout", "draw", "animation", "traversal", "Record View#draw"):
            by_ctx["phases"][nm][0] += 1
            by_ctx["phases"][nm][1] += d
        next_ctx = nm if nm in ("RV CreateView", "RV OnBindView") else ctx
        if ctx in ("RV CreateView", "RV OnBindView") and nm not in ("RV CreateView", "RV OnBindView"):
            by_ctx[ctx][nm][0] += 1
            by_ctx[ctx][nm][1] += d
        for ch in n["children"]:
            walk_breakdown(ch, next_ctx)

    walk_breakdown(target["node"])

    slow_frames = [
        (fs["idx"], fs["dur"], len(fs["creates"]), fs["create_ms"], len(fs["binds"]), fs["bind_ms"])
        for fs in frame_stats
        if fs["dur"] >= 16.0 or fs["creates"] or fs["binds"]
    ]

    return {
        "file": path.name,
        "total_frames": len(frame_stats),
        "target_dur": target["dur"],
        "create_cnt": len(target["creates"]),
        "create_ms": target["create_ms"],
        "bind_cnt": len(target["binds"]),
        "bind_ms": target["bind_ms"],
        "by_ctx": by_ctx,
        "slow_frames": slow_frames,
    }


def run_trace(patterns, detail: bool):
    files = expand_inputs(patterns)
    if not files:
        print("No matching .trace files found.", file=sys.stderr)
        sys.exit(1)

    parsed = []
    for f in files:
        res = parse_trace(f)
        if res:
            parsed.append(res)
        else:
            print(f"[WARN] No Choreographer#doFrame found in {f}", file=sys.stderr)

    if not parsed:
        sys.exit(1)

    print("=== ATRACE MAIN-THREAD BIND FRAME SUMMARY ===")
    print(f"{'File':<32} {'doFrame ms':>10} {'CreateView':>15} {'OnBindView':>15} {'Frames':>7}")
    for r in parsed:
        cr = f"{r['create_cnt']}x ({r['create_ms']:.1f}ms)"
        bd = f"{r['bind_cnt']}x ({r['bind_ms']:.1f}ms)"
        print(f"{r['file']:<32} {r['target_dur']:>10.2f} {cr:>15} {bd:>15} {r['total_frames']:>7}")

    med_dur = st.median(r["target_dur"] for r in parsed)
    med_cr = st.median(r["create_ms"] for r in parsed)
    med_bd = st.median(r["bind_ms"] for r in parsed)
    med_cr_n = int(round(st.median(r["create_cnt"] for r in parsed)))
    med_bd_n = int(round(st.median(r["bind_cnt"] for r in parsed)))
    print("-" * 86)
    print(
        f"MEDIAN ({len(parsed)} runs): doFrame={med_dur:.2f}ms | "
        f"CreateView={med_cr:.2f}ms ({med_cr_n}x) | OnBindView={med_bd:.2f}ms ({med_bd_n}x)"
    )

    sample = parsed[0]
    print(f"\n=== BREAKDOWN ({sample['file']}) ===")
    for ctx in ("phases", "RV CreateView", "RV OnBindView"):
        items = sample["by_ctx"].get(ctx)
        if not items:
            continue
        print(f"  [{ctx}]")
        for nm, (cnt, ms) in sorted(items.items(), key=lambda x: -x[1][1])[:10]:
            print(f"    {nm}: {cnt}x, {ms:.2f}ms")

    if detail:
        print(f"\n=== SLOW / RV FRAMES ({sample['file']}) ===")
        for idx, d, cc, cm, bc, bm in sample["slow_frames"][:25]:
            print(f"  frame#{idx:02d}: {d:6.2f}ms | Create={cc}({cm:.1f}ms) | Bind={bc}({bm:.1f}ms)")


def run_art_trace(path_str: str, watch_methods, top_n: int):
    path = Path(path_str)
    if not path.exists() or path.stat().st_size == 0:
        print(f"ART trace missing or empty: {path}", file=sys.stderr)
        sys.exit(1)

    data = path.read_bytes()
    if data[:4] != b"SLOW":
        # Non-streaming ART trace puts header text before *end\n followed by SLOW.
        marker = data.find(b"*end\n")
        if marker != -1 and data[marker + 5 : marker + 9] == b"SLOW":
            data = data[marker + 5 :]
        else:
            print(f"Unsupported ART trace header in {path} (use `am profile start --streaming`).", file=sys.stderr)
            sys.exit(1)

    ver, offset, _start_ts, rec_size = struct.unpack_from("<HHQH", data, 4)
    if rec_size not in (10, 14):
        print(f"Unsupported ART record size: {rec_size} (ver={ver})", file=sys.stderr)
        sys.exit(1)

    pos = offset
    methods = {}
    threads = {}
    main_tid = None
    raw_events = []

    while pos + 2 <= len(data):
        tid = struct.unpack_from("<H", data, pos)[0]
        if tid == 0:
            if pos + 3 > len(data):
                break
            code = data[pos + 2]
            if code == 1:
                length = struct.unpack_from("<H", data, pos + 3)[0]
                txt = data[pos + 5 : pos + 5 + length].decode("utf-8", errors="replace")
                pos += 5 + length
                parts = txt.rstrip("\n").split("\t")
                if len(parts) >= 2:
                    try:
                        methods[int(parts[0], 0)] = ".".join(parts[1:4])
                    except ValueError:
                        pass
            elif code == 2:
                ttid, length = struct.unpack_from("<HH", data, pos + 3)
                tname = data[pos + 7 : pos + 7 + length].decode("utf-8", errors="replace")
                pos += 7 + length
                threads[ttid] = tname
                if tname == "main":
                    main_tid = ttid
            elif code == 3:
                if pos + 7 > len(data):
                    break
                length = struct.unpack_from("<I", data, pos + 3)[0]
                pos += 7 + length
            else:
                break
        else:
            if pos + rec_size > len(data):
                break
            if rec_size == 14:
                raw_mid, _t_ts, wall_ts = struct.unpack_from("<III", data, pos + 2)
            else:
                raw_mid, wall_ts = struct.unpack_from("<II", data, pos + 2)
            raw_events.append((tid, raw_mid & 3, raw_mid & ~3, wall_ts))
            pos += rec_size

    if main_tid is None:
        main_tid = min(threads.keys()) if threads else (raw_events[0][0] if raw_events else 0)
    mevents = [(a, m, ts) for tid, a, m, ts in raw_events if tid == main_tid]
    if not mevents:
        print(f"No events found for main tid={main_tid}.", file=sys.stderr)
        sys.exit(1)

    stack = []
    heavy_frames = []
    self_totals = defaultdict(lambda: [0, 0])
    incl_totals = defaultdict(lambda: [0, 0])
    caller_counts = {w: Counter() for w in (watch_methods or [])}

    for action, mid, w_ts in mevents:
        if action == 0:
            if caller_counts:
                nm = methods.get(mid, "")
                parent_nm = methods.get(stack[-1][0], "") if stack else ""
                for w in caller_counts:
                    # Skip nested/overloaded self-calls so each external entry is counted once.
                    if w in nm and w not in parent_nm:
                        chain = " <- ".join(
                            ".".join(methods.get(sm, "").split(".(")[0].split(".")[-2:])
                            for sm, _, _ in reversed(stack[-5:])
                        )
                        caller_counts[w][chain or "<root>"] += 1
            stack.append((mid, w_ts, 0))
        elif action in (1, 2):
            while stack:
                smid, sts, child_us = stack.pop()
                dur = max(0, w_ts - sts)
                if stack:
                    pm, pts, pch = stack[-1]
                    stack[-1] = (pm, pts, pch + dur)
                incl_totals[smid][0] += 1
                incl_totals[smid][1] += dur
                self_totals[smid][0] += 1
                self_totals[smid][1] += max(0, dur - child_us)
                nm = methods.get(smid, "")
                if dur >= 15000 and "Choreographer.doFrame" in nm:
                    heavy_frames.append((sts, w_ts, dur))
                if smid == mid:
                    break

    span_ms = max(0, mevents[-1][2] - mevents[0][2]) / 1000.0
    print(f"=== ART STREAMING TRACE ({path.name}, main_tid={main_tid}, span={span_ms:.1f}ms, ver={ver}, rec={rec_size}) ===")
    print("NOTE: Method-tracing times include instrumentation overhead; use for call chains & counts, not net FPS.")

    if heavy_frames:
        print(f"\n[HEAVY Choreographer.doFrame >= 15ms (top {min(5, len(heavy_frames))})]")
        for sts, ets, dur in sorted(heavy_frames, key=lambda x: -x[2])[:5]:
            print(f"  {dur / 1000.0:6.2f}ms  [@{sts / 1000.0:.1f}..{ets / 1000.0:.1f}ms]")

    print(f"\n[TOP {top_n} MAIN-THREAD METHODS BY SELF TIME (incl. overhead, excl. idle poll)]")
    shown_self = 0
    for mid, (cnt, us) in sorted(self_totals.items(), key=lambda x: -x[1][1]):
        nm = methods.get(mid, hex(mid))
        if "nativePollOnce" in nm:
            continue
        print(f"  {us / 1000.0:7.2f}ms ({cnt:5d}x)  {nm}")
        shown_self += 1
        if shown_self >= top_n:
            break

    print(f"\n[TOP {top_n} KEY HOOK METHODS (recycle/clear/placeholder/notify/bind)]")
    hook_keys = ("release", "clear", "onViewRecycled", "getPlaceholder", "notifyDataSetChanged", "onBindViewHolder", "onResource")
    shown = 0
    for mid, (cnt, us) in sorted(incl_totals.items(), key=lambda x: -x[1][1]):
        nm = methods.get(mid, "")
        if any(k in nm for k in hook_keys):
            print(f"  {us / 1000.0:7.2f}ms ({cnt:5d}x)  {nm}")
            shown += 1
            if shown >= top_n:
                break

    for w, counter in caller_counts.items():
        print(f"\n[CALLERS OF '{w}' (total={sum(counter.values())})]")
        for chain, cnt in counter.most_common(15):
            print(f"  {cnt:4d}x  {chain}")


def main():
    ap = argparse.ArgumentParser(description="Analyze Android gfxinfo framestats, atrace, and ART streaming method traces.")
    ap.add_argument("--gfx", nargs="+", help="Path(s) or glob(s) to dumpsys gfxinfo framestats files.")
    ap.add_argument("--window", default="", help="Target Window suffix (e.g. MainActivity) for --gfx.")
    ap.add_argument("--refresh-hz", type=float, default=60.0, help="Display refresh rate in Hz (default: 60).")
    ap.add_argument("--trace", nargs="+", help="Path(s) or glob(s) to atrace text files.")
    ap.add_argument("--detail", action="store_true", help="Print frame-by-frame slow/RV frames for the first trace.")
    ap.add_argument("--art-trace", help="Path to an ART streaming method trace (.trace from `am profile start --streaming`).")
    ap.add_argument("--watch-method", action="append", default=[], help="Substring of method name to aggregate callers in --art-trace (repeatable).")
    ap.add_argument("--top", type=int, default=15, help="Rows to show in --art-trace summaries (default: 15).")
    args = ap.parse_args()

    if not args.gfx and not args.trace and not args.art_trace:
        ap.print_help()
        sys.exit(1)
    if args.gfx:
        run_gfx(args.gfx, args.window, args.refresh_hz)
    if args.trace:
        if args.gfx:
            print()
        run_trace(args.trace, args.detail)
    if args.art_trace:
        if args.gfx or args.trace:
            print()
        run_art_trace(args.art_trace, args.watch_method, args.top)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Zero-dependency Android HPROF analyzer for leak & OOM diagnosis.

Features:
- Supports 32-bit (id_size=4) and 64-bit (id_size=8) Android HPROF files.
- Reports Top classes by shallow size and instance count.
- Lists all Activity & Fragment instances (with mDestroyed/mFinished/detached state).
- Separates Attached vs Detached Views and ConstraintLayouts, and ranks Top detached View trees.
- Breaks down byte[] direct owners (separating ART internal odd-address synthetic arrays).
- Computes shortest strong-reference GC Root paths (skipping Weak/Soft/Phantom/Finalizer referents)
  for destroyed Activities, top detached View trees, large arrays, and optional --watch-class patterns.
"""

import argparse
import struct
import sys
from collections import defaultdict, deque

TYPE_SIZES = {
    2: 4,  # object (updated from header id_size)
    4: 1,  # boolean
    5: 2,  # char
    6: 4,  # float
    7: 8,  # double
    8: 1,  # byte
    9: 2,  # short
    10: 4, # int
    11: 8, # long
}

PRIM_NAMES = {
    4: "boolean[]",
    5: "char[]",
    6: "float[]",
    7: "double[]",
    8: "byte[]",
    9: "short[]",
    10: "int[]",
    11: "long[]",
}


def make_id_reader(data: bytes, id_size: int):
    fmt = ">I" if id_size == 4 else ">Q"
    unpack = struct.Struct(fmt).unpack_from
    return lambda pos: unpack(data, pos)[0]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Analyze Android HPROF for leaked Activities, detached View trees, byte[] owners, and GC Root paths."
    )
    parser.add_argument("--hprof", required=True, help="Path to .hprof file")
    parser.add_argument("--top", type=int, default=30, help="Top N classes by shallow size (default: 30)")
    parser.add_argument("--detached-top", type=int, default=15, help="Top N detached View trees to print (default: 15)")
    parser.add_argument("--trace-detached", type=int, default=8, help="Trace GC roots for top N detached View trees (default: 8)")
    parser.add_argument("--min-prim-kb", type=int, default=128, help="Min primitive array size in KB to list (default: 128)")
    parser.add_argument(
        "--watch-class",
        action="append",
        default=[],
        help="Substring of class name to count and trace GC roots (repeatable)",
    )
    parser.add_argument("--watch-limit", type=int, default=5, help="Max instances per --watch-class to trace (default: 5)")
    return parser.parse_args()


def main():
    args = parse_args()
    with open(args.hprof, "rb") as f:
        data = f.read()
    mv = memoryview(data)

    nul = data.index(b"\x00")
    header = data[:nul].decode("ascii", errors="replace")
    pos = nul + 1
    id_size, _, _ = struct.unpack_from(">III", data, pos)
    pos += 12
    if id_size not in (4, 8):
        raise RuntimeError(f"Unsupported HPROF id_size={id_size}")
    TYPE_SIZES[2] = id_size
    read_id = make_id_reader(data, id_size)
    print(f"HPROF: {header} | id_size={id_size} | file_size={len(data)/1024/1024:.2f} MB")

    strings = {}
    class_names = {}
    class_super = {}
    class_inst_fields = {}
    class_static_refs = defaultdict(list)

    gc_roots = []
    obj_class = {}
    inst_data_spans = {}
    obj_arrays = {}
    prim_arrays = {}

    shallow_by_class = defaultdict(int)
    count_by_class = defaultdict(int)

    n = len(data)
    unpack_ii = struct.Struct(">II").unpack_from
    unpack_i = struct.Struct(">I").unpack_from
    unpack_h = struct.Struct(">H").unpack_from

    while pos < n:
        tag = data[pos]
        _, length = unpack_ii(data, pos + 1)
        rec_start = pos + 9
        rec_end = rec_start + length
        pos = rec_end

        if tag == 0x01:  # STRING
            sid = read_id(rec_start)
            strings[sid] = bytes(mv[rec_start + id_size:rec_end]).decode("utf-8", errors="replace")
        elif tag == 0x02:  # LOAD CLASS
            cid = read_id(rec_start + 4)
            name_id = read_id(rec_start + 8 + id_size)
            class_names[cid] = strings.get(name_id, f"class#{cid}").replace("/", ".")
        elif tag in (0x0C, 0x1C):  # HEAP DUMP / SEGMENT
            p = rec_start
            while p < rec_end:
                sub = data[p]
                p += 1
                if sub in (0xFF, 0x05, 0x07, 0x89, 0x8A, 0x8B, 0x8D, 0x8E):
                    oid = read_id(p)
                    p += id_size
                    gc_roots.append((sub, oid))
                elif sub == 0x01:  # JNI GLOBAL
                    oid = read_id(p)
                    p += id_size * 2
                    gc_roots.append((sub, oid))
                elif sub in (0x04, 0x06):  # NATIVE STACK, THREAD BLOCK
                    oid = read_id(p)
                    p += id_size + 4
                    gc_roots.append((sub, oid))
                elif sub in (0x02, 0x03, 0x08, 0x90):  # JNI LOCAL, JAVA FRAME, THREAD OBJ, JNI MONITOR
                    oid = read_id(p)
                    p += id_size + 8
                    gc_roots.append((sub, oid))
                elif sub == 0xFE:  # HEAP DUMP INFO
                    p += 4 + id_size
                elif sub == 0x20:  # CLASS DUMP
                    cid = read_id(p); p += id_size
                    p += 4  # stack trace serial
                    super_id = read_id(p); p += id_size
                    p += id_size * 5 + 4  # loader/signers/domain/res1/res2 + inst_size
                    class_super[cid] = super_id
                    cp_count = unpack_h(data, p)[0]; p += 2
                    for _ in range(cp_count):
                        p += 2
                        t = data[p]; p += 1 + TYPE_SIZES[t]
                    sf_count = unpack_h(data, p)[0]; p += 2
                    for _ in range(sf_count):
                        fname_id = read_id(p); p += id_size
                        t = data[p]; p += 1
                        if t == 2:
                            val = read_id(p)
                            if val != 0:
                                class_static_refs[cid].append((strings.get(fname_id, "?"), val))
                        p += TYPE_SIZES[t]
                    if_count = unpack_h(data, p)[0]; p += 2
                    fields = []
                    for _ in range(if_count):
                        fname_id = read_id(p); p += id_size
                        t = data[p]; p += 1
                        fields.append((strings.get(fname_id, "?"), t))
                    class_inst_fields[cid] = fields
                elif sub == 0x21:  # INSTANCE DUMP
                    oid = read_id(p); p += id_size
                    p += 4
                    cid = read_id(p); p += id_size
                    num_bytes = unpack_i(data, p)[0]; p += 4
                    obj_class[oid] = cid
                    inst_data_spans[oid] = (p, num_bytes)
                    p += num_bytes
                    cname = class_names.get(cid, f"class#{cid}")
                    shallow_by_class[cname] += num_bytes + 16
                    count_by_class[cname] += 1
                elif sub == 0x22:  # OBJECT ARRAY DUMP
                    oid = read_id(p); p += id_size
                    p += 4
                    num_elems = unpack_i(data, p)[0]; p += 4
                    arr_cid = read_id(p); p += id_size
                    obj_arrays[oid] = (arr_cid, num_elems, p)
                    byte_len = num_elems * id_size
                    p += byte_len
                    cname = class_names.get(arr_cid, f"arr#{arr_cid}")
                    shallow_by_class[cname] += byte_len + 16
                    count_by_class[cname] += 1
                elif sub == 0x23:  # PRIMITIVE ARRAY DUMP
                    oid = read_id(p); p += id_size
                    p += 4
                    num_elems = unpack_i(data, p)[0]; p += 4
                    elem_type = data[p]; p += 1
                    byte_len = num_elems * TYPE_SIZES[elem_type]
                    prim_arrays[oid] = (elem_type, num_elems, p)
                    p += byte_len
                    cname = PRIM_NAMES.get(elem_type, f"prim[{elem_type}]")
                    shallow_by_class[cname] += byte_len + 16
                    count_by_class[cname] += 1
                else:
                    raise RuntimeError(f"Unknown heap subtag {hex(sub)} at offset {p - 1}")

    # 1. Top shallow classes
    print(f"\n=== TOP {args.top} CLASSES BY SHALLOW SIZE ===")
    cl_solver_bytes = 0
    for cname, sz in sorted(shallow_by_class.items(), key=lambda x: -x[1])[:args.top]:
        print(f"  {sz/1024/1024:7.2f} MB  ({count_by_class[cname]:7d} inst)  {cname}")
    for cname, sz in shallow_by_class.items():
        if cname.startswith("androidx.constraintlayout."):
            cl_solver_bytes += sz
    print(f"  [Subtotal androidx.constraintlayout.* shallow = {cl_solver_bytes/1024/1024:.2f} MB]")

    # Field & inheritance helpers
    full_fields_cache = {}
    def get_full_fields(cid):
        if cid in full_fields_cache:
            return full_fields_cache[cid]
        res = []
        cur = cid
        while cur and cur in class_inst_fields:
            res.extend(class_inst_fields[cur])
            cur = class_super.get(cur, 0)
        full_fields_cache[cid] = res
        return res

    sub_cache = {}
    def is_subclass(cid, target_name):
        key = (cid, target_name)
        if key in sub_cache:
            return sub_cache[key]
        cur = cid
        while cur:
            if class_names.get(cur) == target_name:
                sub_cache[key] = True
                return True
            cur = class_super.get(cur, 0)
        sub_cache[key] = False
        return False

    ref_classes = {cid for cid in class_names if is_subclass(cid, "java.lang.ref.Reference")}
    ref_offsets_cache = {}
    def get_ref_fields(cid):
        if cid in ref_offsets_cache:
            return ref_offsets_cache[cid]
        is_ref = cid in ref_classes
        out = []
        off = 0
        for fname, t in get_full_fields(cid):
            sz = TYPE_SIZES[t]
            if t == 2 and not (is_ref and fname == "referent"):
                out.append((off, fname))
            off += sz
        ref_offsets_cache[cid] = out
        return out

    def read_selected_fields(oid, wanted):
        cid = obj_class[oid]
        off, length = inst_data_spans[oid]
        p = off
        end = off + length
        out = {}
        rem = len(wanted)
        for fname, t in get_full_fields(cid):
            sz = TYPE_SIZES[t]
            if p + sz > end:
                break
            if fname in wanted and fname not in out:
                if t == 2:
                    out[fname] = read_id(p)
                elif t == 4:
                    out[fname] = data[p] != 0
                elif t == 10:
                    out[fname] = struct.unpack_from(">i", data, p)[0]
                rem -= 1
                if rem == 0:
                    break
            p += sz
        return out

    # 2. Activities, Fragments, Views & ConstraintLayouts
    activities = []
    fragments = []
    attached_views = 0
    detached_views = []
    cl_att = 0
    cl_det = 0
    cl_by_class = defaultdict(int)
    view_parent = {}
    watch_matches = defaultdict(list)

    for oid, cid in obj_class.items():
        cname = class_names.get(cid, "")
        for pat in args.watch_class:
            if pat in cname:
                watch_matches[pat].append(oid)

        if is_subclass(cid, "android.app.Activity"):
            f = read_selected_fields(oid, {"mDestroyed", "mFinished"})
            activities.append((oid, cname, f.get("mDestroyed"), f.get("mFinished")))
        elif is_subclass(cid, "androidx.fragment.app.Fragment") or is_subclass(cid, "android.app.Fragment"):
            f = read_selected_fields(oid, {"mHost", "mAdded", "mDetached"})
            fragments.append((oid, cname, f.get("mHost", 0) != 0, f.get("mAdded"), f.get("mDetached")))

        if is_subclass(cid, "android.view.View"):
            f = read_selected_fields(oid, {"mAttachInfo", "mParent"})
            ai = f.get("mAttachInfo", 0)
            mp = f.get("mParent", 0)
            is_cl = is_subclass(cid, "androidx.constraintlayout.widget.ConstraintLayout")
            if ai:
                attached_views += 1
                if is_cl:
                    cl_att += 1
                    cl_by_class[("ATT", cname)] += 1
            else:
                detached_views.append(oid)
                if is_cl:
                    cl_det += 1
                    cl_by_class[("DET", cname)] += 1
            view_parent[oid] = mp

    print(f"\n=== ALL ACTIVITIES ({len(activities)}) ===")
    for oid, cname, destroyed, finished in activities:
        flag = "  <-- LEAK CANDIDATE" if (destroyed or finished) else ""
        print(f"  0x{oid:x}  {cname}  mDestroyed={destroyed}  mFinished={finished}{flag}")

    print(f"\n=== FRAGMENTS SUMMARY ({len(fragments)} total) ===")
    frag_stats = defaultdict(lambda: [0, 0])
    for _, cname, has_host, _, _ in fragments:
        frag_stats[cname][0] += 1
        if not has_host:
            frag_stats[cname][1] += 1
    for cname, (tot, no_host) in sorted(frag_stats.items(), key=lambda x: -x[1][0])[:15]:
        print(f"  {tot:4d} (mHost==null: {no_host:3d})  {cname}")

    print(f"\n=== VIEWS & CONSTRAINTLAYOUT BREAKDOWN ===")
    print(f"  Attached Views: {attached_views} (ConstraintLayout: {cl_att})")
    print(f"  Detached Views: {len(detached_views)} (ConstraintLayout: {cl_det})")
    print("  Top ConstraintLayout subclasses (ATT/DET):")
    for (tag, cname), cnt in sorted(cl_by_class.items(), key=lambda x: -x[1])[:12]:
        print(f"    {tag}  {cnt:4d}  {cname}")

    # Group detached views by top detached root
    detached_set = set(detached_views)
    root_views = defaultdict(int)
    root_cls = defaultdict(int)
    for oid in detached_views:
        cur = oid
        seen = set()
        while cur in view_parent and cur not in seen:
            seen.add(cur)
            p = view_parent[cur]
            if p and p in detached_set:
                cur = p
            else:
                break
        root_views[cur] += 1
        if is_subclass(obj_class[oid], "androidx.constraintlayout.widget.ConstraintLayout"):
            root_cls[cur] += 1

    top_detached = sorted(root_views.items(), key=lambda x: -x[1])[:args.detached_top]
    print(f"\n=== TOP {len(top_detached)} DETACHED VIEW TREES ===")
    for rid, vcnt in top_detached:
        ctx = read_selected_fields(rid, {"mContext"}).get("mContext", 0)
        ctx_cls = class_names.get(obj_class.get(ctx, 0), "?") if ctx else "null"
        print(f"  {vcnt:4d} views ({root_cls[rid]:3d} CL)  0x{rid:x} {class_names.get(obj_class[rid])}  ctx={ctx_cls}@0x{ctx:x}")

    # 3. byte[] owners (separate ART odd-ID synthetic arrays)
    byte_arr_ids = {oid: cnt for oid, (et, cnt, _) in prim_arrays.items() if et == 8}
    owner_bytes = defaultdict(int)
    owner_counts = defaultdict(int)
    owned_ba = set()
    for oid, cid in obj_class.items():
        off, length = inst_data_spans[oid]
        cname = class_names.get(cid, "?")
        for foff, fname in get_ref_fields(cid):
            if foff + id_size > length:
                break
            v = read_id(off + foff)
            if v in byte_arr_ids:
                k = f"{cname}.{fname}"
                owner_bytes[k] += byte_arr_ids[v]
                owner_counts[k] += 1
                owned_ba.add(v)
    for oid, (acid, cnt, off) in obj_arrays.items():
        cname = class_names.get(acid, "?")
        for i in range(cnt):
            v = read_id(off + i * id_size)
            if v in byte_arr_ids:
                k = f"{cname}[]"
                owner_bytes[k] += byte_arr_ids[v]
                owner_counts[k] += 1
                owned_ba.add(v)

    art_odd_bytes = sum(cnt for oid, cnt in byte_arr_ids.items() if oid not in owned_ba and (oid & 1) == 1)
    other_unowned = sum(cnt for oid, cnt in byte_arr_ids.items() if oid not in owned_ba and (oid & 1) == 0)
    print(
        f"\n=== TOP 15 STRONG OWNERS OF byte[] "
        f"(total={sum(byte_arr_ids.values())/1024/1024:.2f} MB | "
        f"ART-internal odd-id={art_odd_bytes/1024/1024:.2f} MB | "
        f"other-unowned/weak={other_unowned/1024/1024:.2f} MB) ==="
    )
    for k, b in sorted(owner_bytes.items(), key=lambda x: -x[1])[:15]:
        print(f"  {b/1024/1024:7.2f} MB  ({owner_counts[k]:6d} refs)  {k}")

    # 4. Large primitive arrays
    min_bytes = args.min_prim_kb * 1024
    big_prims = []
    for oid, (et, cnt, off) in prim_arrays.items():
        blen = cnt * TYPE_SIZES[et]
        if blen >= min_bytes:
            big_prims.append((blen, oid, PRIM_NAMES[et], cnt, off))
    big_prims.sort(reverse=True)
    print(f"\n=== PRIMITIVE ARRAYS >= {args.min_prim_kb} KB ({len(big_prims)}) ===")
    for blen, oid, nm, cnt, off in big_prims[:15]:
        preview = ""
        if nm == "byte[]":
            raw = bytes(mv[off:off + 48])
            preview = "  preview=" + repr("".join(chr(b) if 32 <= b < 127 else "." for b in raw))
        print(f"  {blen/1024:8.1f} KB  0x{oid:x}  {nm}[{cnt}]{preview}")

    if args.watch_class:
        print("\n=== WATCHED CLASS COUNTS ===")
        for pat in args.watch_class:
            byc = defaultdict(int)
            for oid in watch_matches[pat]:
                byc[class_names.get(obj_class[oid], "?")] += 1
            print(f"  [{pat}]: total={len(watch_matches[pat])}, breakdown={dict(sorted(byc.items(), key=lambda x:-x[1])[:8])}")

    # 5. Forward BFS from GC roots (strong refs only) to trace shortest paths
    targets = set()
    trace_items = []
    for oid, cname, destroyed, finished in activities:
        if destroyed or finished or cname == "android.app.Activity":
            targets.add(oid)
            trace_items.append((oid, f"ACTIVITY {cname} (destroyed={destroyed}, finished={finished})"))
    for rid, vcnt in top_detached[:args.trace_detached]:
        targets.add(rid)
        trace_items.append((rid, f"DETACHED TREE ({vcnt} views, {root_cls[rid]} CL)"))
    for blen, oid, nm, cnt, _ in big_prims[:5]:
        targets.add(oid)
        trace_items.append((oid, f"BIG PRIM {nm}[{cnt}] ({blen/1024:.0f} KB)"))
    for pat in args.watch_class:
        for oid in watch_matches[pat][:args.watch_limit]:
            targets.add(oid)
            trace_items.append((oid, f"WATCH[{pat}] {class_names.get(obj_class[oid], '?')}"))

    if not targets:
        return

    print(f"\nTracing shortest strong GC-root paths for {len(targets)} target(s)...")
    parent = {}
    q = deque()
    for cid, refs in class_static_refs.items():
        cname = class_names.get(cid, f"class#{cid}")
        for fname, ref_id in refs:
            if ref_id not in parent:
                parent[ref_id] = (f"STATIC {cname}", f".{fname}")
                q.append(ref_id)
    for sub, oid in gc_roots:
        if oid == 0 or oid in parent or sub == 0x05:
            continue
        parent[oid] = (f"ROOT({hex(sub)})", "")
        q.append(oid)

    remaining = set(targets)
    while q and remaining:
        u = q.popleft()
        if u in remaining:
            remaining.remove(u)
        if u in obj_class:
            cid = obj_class[u]
            off, length = inst_data_spans[u]
            for foff, fname in get_ref_fields(cid):
                if foff + id_size > length:
                    break
                v = read_id(off + foff)
                if v != 0 and v not in parent:
                    parent[v] = (u, f".{fname}")
                    q.append(v)
        elif u in obj_arrays:
            _, cnt, off = obj_arrays[u]
            for i in range(cnt):
                v = read_id(off + i * id_size)
                if v != 0 and v not in parent:
                    parent[v] = (u, f"[{i}]")
                    q.append(v)

    def fmt(nid):
        if isinstance(nid, str):
            return nid
        if nid in obj_class:
            return f"{class_names.get(obj_class[nid], '?')}@0x{nid:x}"
        if nid in obj_arrays:
            return f"{class_names.get(obj_arrays[nid][0], '?')}[{obj_arrays[nid][1]}]@0x{nid:x}"
        if nid in prim_arrays:
            et, cnt, _ = prim_arrays[nid]
            return f"{PRIM_NAMES[et]}[{cnt}]@0x{nid:x}"
        return f"0x{nid:x}"

    printed = set()
    for tid, title in trace_items:
        if tid in printed:
            continue
        printed.add(tid)
        print(f"\n--- GC ROOT -> {title} ({fmt(tid)}) ---")
        if tid not in parent:
            print("  [Not reachable via strong refs from GC roots]")
            continue
        chain = []
        cur = tid
        seen = set()
        while cur in parent and cur not in seen:
            seen.add(cur)
            pnode, edge = parent[cur]
            chain.append((pnode, edge, cur))
            cur = pnode
        for pnode, edge, cnode in reversed(chain):
            print(f"  {fmt(pnode)} {edge} -> {fmt(cnode)}")


if __name__ == "__main__":
    main()

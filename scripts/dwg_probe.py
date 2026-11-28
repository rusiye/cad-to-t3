"""DWG health check: version, entities, proxy objects, layers, text, extents.

Purpose: decide before conversion whether a drawing needs T3 conversion or a
version downgrade, and after conversion whether anything was lost.

Usage:
    python dwg_probe.py <file-or-folder>                 # fast: header only (seconds)
    python dwg_probe.py <file> --deep --out r.json       # deep: DWG -> DXF, count entities
    python dwg_probe.py <folder> --deep --csv report.csv

Requirements:
    - fast mode: standard library only
    - deep mode: LibreDWG (`dwgread`) and `ezdxf` (pip install ezdxf)
"""
import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter

VER = {
    "AC1006": "R10", "AC1009": "R11/R12", "AC1012": "R13", "AC1014": "R14",
    "AC1015": "2000", "AC1018": "2004", "AC1021": "2007", "AC1024": "2010",
    "AC1027": "2013", "AC1032": "2018",
}
# Delivery baseline: AutoCAD 2010. Change it here or pass --max-version / --max-version.
T3_MAX_CODE = "AC1024"
T3_ORDER = ["AC1012", "AC1014", "AC1015", "AC1018", "AC1021", "AC1024", "AC1027", "AC1032"]


def find_dwgread(explicit=None):
    """Locate the LibreDWG dwgread executable: argument, env var, PATH, common install dirs."""
    if explicit:
        return explicit
    env = os.environ.get("LIBREDWG_DWGREAD")
    if env and os.path.exists(env):
        return env
    candidates = [
        shutil.which("dwgread"),
        shutil.which("dwgread.exe"),
    ]
    for root in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramW6432")):
        if root:
            candidates.append(os.path.join(root, "LibreDWG", "dwgread.exe"))
            candidates.append(os.path.join(root, "LibreDWG", "bin", "dwgread.exe"))
    for cand in candidates:
        if cand and os.path.exists(cand):
            return cand
    raise SystemExit(
        "dwgread.exe not found: install LibreDWG, pass --dwgread <path>, "
        "or set the LIBREDWG_DWGREAD environment variable"
    )


def header_version(path):
    with open(path, "rb") as f:
        magic = f.read(6).decode("ascii", "ignore")
    return magic, VER.get(magic, "unknown")


def version_index(code):
    return T3_ORDER.index(code) if code in T3_ORDER else 99


def deep_probe(dwg, dwgread, workdir, timeout):
    import ezdxf
    from ezdxf import recover

    base = os.path.splitext(os.path.basename(dwg))[0]
    dxf = os.path.join(workdir, base + ".dxf")
    t0 = time.time()
    proc = subprocess.run([dwgread, "-O", "DXF", "-o", dxf, dwg],
                          capture_output=True, text=True, timeout=timeout)
    conv = time.time() - t0
    if proc.returncode != 0 or not os.path.exists(dxf):
        tail = ((proc.stdout or "") + (proc.stderr or ""))[-400:]
        return {"error": "DXF conversion failed", "detail": tail, "convert_secs": round(conv, 1)}

    t1 = time.time()
    doc, _aud = recover.readfile(dxf, errors="ignore")
    parse = time.time() - t1

    msp = doc.modelspace()
    types = Counter(e.dxftype() for e in msp)
    total = sum(types.values())
    proxy = types.get("ACAD_PROXY_ENTITY", 0) + types.get("ACAD_PROXY_OBJECT", 0)
    try:
        classes = [k[0] if isinstance(k, tuple) else k for k in doc.classes.classes.keys()]
    except Exception:
        classes = []
    out = {
        "convert_secs": round(conv, 1),
        "parse_secs": round(parse, 1),
        "entities_total": total,
        "proxy_entities": proxy,
        "proxy_ratio": round(proxy / total * 100, 2) if total else 0.0,
        "layers": len(doc.layers),
        "text_total": types.get("TEXT", 0) + types.get("MTEXT", 0),
        "blocks": len(doc.blocks),
        "top_types": types.most_common(10),
        "custom_classes": len(classes),
        "tch_classes": sorted(n for n in classes if "TCH" in n.upper())[:12],
        "insunits": doc.header.get("$INSUNITS", None),
    }
    try:
        mn, mx = doc.header.get("$EXTMIN"), doc.header.get("$EXTMAX")
        out["extents_header"] = [round(v, 1) for v in (mn[0], mn[1], mx[0], mx[1])]
    except Exception:
        out["extents_header"] = None
    # Header $EXTMIN/$EXTMAX are often stale in exported files, so scan geometry instead.
    # Some entities carry junk coordinates left by plug-ins, so use the 1%-99% quantile.
    xs, ys = [], []
    for e in msp:
        t = e.dxftype()
        if t == "LINE":
            pts = [e.dxf.start, e.dxf.end]
        elif t == "LWPOLYLINE":
            pts = [(p[0], p[1], 0) for p in e.get_points("xy")]
        elif t in ("TEXT", "MTEXT", "INSERT"):
            pts = [e.dxf.insert]
        elif t in ("CIRCLE", "ARC"):
            c, r = e.dxf.center, e.dxf.radius
            pts = [(c[0] - r, c[1] - r, 0), (c[0] + r, c[1] + r, 0)]
        elif t == "POINT":
            pts = [e.dxf.location]
        else:
            continue
        for p in pts:
            xs.append(float(p[0]))
            ys.append(float(p[1]))
    if len(xs) >= 100:
        xs.sort(); ys.sort()
        lo = len(xs) // 100
        hi = len(xs) - lo - 1
        out["extents"] = [round(xs[lo], 1), round(ys[lo], 1), round(xs[hi], 1), round(ys[hi], 1)]
        out["size_real"] = [round(xs[hi] - xs[lo], 1), round(ys[hi] - ys[lo], 1)]
    else:
        out["extents"] = None
    return out


def verdict(res, max_code=T3_MAX_CODE):
    if res.get("error"):
        return "needs_review (parse failed)"
    code = res.get("dwg_version_code")
    ratio = res.get("proxy_ratio")
    over_version = version_index(code) > version_index(max_code)
    if ratio is None:
        return "needs_deep_probe"
    if ratio > 1.0:
        return "needs_T3 (proxy objects present)"
    if over_version and ratio > 0:
        return "needs_T3 + version downgrade"
    if over_version:
        return "needs_version_downgrade (probably already T3)"
    return "likely_already_T3 (confirm visually)"


def probe_file(path, deep, dwgread, workdir, timeout):
    res = {"file": path, "name": os.path.basename(path),
           "size_mb": round(os.path.getsize(path) / 1048576, 2),
           "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(path)))}
    magic, vern = header_version(path)
    res["dwg_version_code"] = magic
    res["dwg_version"] = vern
    if deep:
        res.update(deep_probe(path, dwgread, workdir, timeout))
    res["verdict"] = verdict(res)
    return res


def collect(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            for root, _dirs, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(".dwg"):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p) and p.lower().endswith(".dwg"):
            files.append(p)
    return sorted(files)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--deep", action="store_true", help="convert to DXF and count entities (slow on large drawings)")
    ap.add_argument("--out", help="write results to JSON")
    ap.add_argument("--csv", help="write a CSV checklist")
    ap.add_argument("--dwgread", help="path to dwgread executable")
    ap.add_argument("--workdir", help="temp folder for DXF files (default: system temp)")
    ap.add_argument("--timeout", type=int, default=900, help="per-file conversion timeout in seconds")
    ap.add_argument("--max-version", default=T3_MAX_CODE, help="highest allowed DWG version, default AC1024 (2010)")
    args = ap.parse_args()

    files = collect(args.paths)
    if not files:
        raise SystemExit("no .dwg files found")

    dwgread = find_dwgread(args.dwgread) if args.deep else None
    workdir = args.workdir or tempfile.mkdtemp(prefix="t3probe_")
    os.makedirs(workdir, exist_ok=True)
    results = []
    for i, f in enumerate(files, 1):
        print(f"[{i}/{len(files)}] {f}", flush=True)
        r = probe_file(f, args.deep, dwgread, workdir, args.timeout)
        r["verdict"] = verdict(r, args.max_version)
        results.append(r)
        print("    " + json.dumps(r, ensure_ascii=False), flush=True)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(results, fh, ensure_ascii=False, indent=2)
        print("JSON ->", args.out)
    if args.csv:
        cols = ["name", "size_mb", "dwg_version", "dwg_version_code", "entities_total",
                "proxy_ratio", "layers", "text_total", "verdict", "file"]
        with open(args.csv, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for r in results:
                w.writerow(r)
        print("CSV ->", args.csv)

    bad = [r for r in results if r["verdict"].startswith("needs")]
    print(f"\nSummary: {len(results)} drawing(s), {len(bad)} needing action")


if __name__ == "__main__":
    main()

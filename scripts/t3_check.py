"""Compare a drawing before and after T3 conversion.

Checks for regression in entity count, text count, proxy ratio and version.

Usage:
    python dwg_probe.py source.dwg --deep --out before.json
    python dwg_probe.py output_t3.dwg --deep --out after.json
    python t3_check.py before.json after.json [--max-drop 5] [--max-version AC1024]

Exit code 0 = pass, 1 = fail (each reason is printed).
"""
import argparse
import json
import sys

VER_ORDER = ["AC1012", "AC1014", "AC1015", "AC1018", "AC1021", "AC1024", "AC1027", "AC1032"]


def load(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data[0] if isinstance(data, list) else data


def rank(code):
    return VER_ORDER.index(code) if code in VER_ORDER else 99


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--max-drop", type=float, default=5.0, help="allowed percentage drop for entities/text")
    ap.add_argument("--max-version", default="AC1024", help="highest allowed output version, default AC1024 (2010)")
    args = ap.parse_args()

    b, a = load(args.before), load(args.after)
    fails, warns = [], []

    if a.get("error"):
        fails.append(f"output parse failed: {a['error']}")
    if rank(a.get("dwg_version_code")) > rank(args.max_version):
        fails.append(f"version too high: output {a.get('dwg_version')}({a.get('dwg_version_code')}) above the required {args.max_version}")

    def drop(key, label):
        bv, av = b.get(key) or 0, a.get(key) or 0
        if bv <= 0:
            return
        pct = (bv - av) / bv * 100
        line = f"{label}: {bv} -> {av} ({pct:+.1f}%)"
        if pct > args.max_drop:
            fails.append(line + " exceeds the threshold")
        elif pct > 0:
            warns.append(line)

    drop("entities_total", "entities")
    drop("text_total", "text")
    drop("layers", "layers")

    bs, as_ = b.get("size_real"), a.get("size_real")
    if bs and as_:
        for i, label in enumerate(("extent width", "extent height")):
            if bs[i] > 0:
                pct = (bs[i] - as_[i]) / bs[i] * 100   # positive = shrank
                line = f"{label}: {bs[i]} -> {as_[i]} ({pct:+.1f}%)"
                if pct > 2.0:
                    fails.append(line + " extents shrank more than 2%, content may be missing or cropped")
                elif pct < -5.0:
                    warns.append(line + " extents grew, usually from blockification/merging; confirm visually")

    br, ar = b.get("proxy_ratio"), a.get("proxy_ratio")
    if ar is not None and ar > 1.0:
        fails.append(f"output still has proxy objects: {ar}% (>1% is not real T3)")
    if br is not None and ar is not None and ar > br + 0.5:
        fails.append(f"proxy ratio increased: {br}% -> {ar}%")

    print("source:", b.get("name"), b.get("dwg_version"), "entities", b.get("entities_total"), "proxy", b.get("proxy_ratio"))
    print("output:", a.get("name"), a.get("dwg_version"), "entities", a.get("entities_total"), "proxy", a.get("proxy_ratio"))
    for w in warns:
        print("warning", w)
    for f in fails:
        print("FAIL", f)
    if fails:
        print("\nResult: FAIL - do not deliver")
        sys.exit(1)
    print("\nResult: PASS (still look at it once: walls, doors/windows, room names, title block)")


if __name__ == "__main__":
    main()

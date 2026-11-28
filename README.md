# cad-to-t3

Convert Tianzheng (TCH) construction drawings into **T3 (Tianzheng 3) DWG** so that any CAD program — and any quantity-takeoff tool — can open, edit and import them.

T3 is not a file-version trick: Tianzheng wall/door/window/column/dimension objects are flattened into ordinary CAD entities. Saving a drawing as an older DWG version leaves the Tianzheng proxy objects untouched, and take-off software still loses walls and doors.

This repo is an agent skill (instructions + two small Python scripts) that turns that conversion into a repeatable, verifiable procedure.

## What's inside

```
SKILL.md                 # the procedure an AI agent follows: diagnose -> convert -> verify -> deliver
references/procedures.md # step-by-step UI/command details for three conversion paths
scripts/dwg_probe.py     # drawing health check: version, entities, proxies, layers, text, real extents
scripts/t3_check.py      # before/after comparison with pass-fail thresholds and exit codes
```

## Requirements

- Windows (the GUI paths are Windows-only; the scripts themselves are cross-platform Python)
- Python 3.9+
- `ezdxf` for deep probing — `pip install ezdxf`
- Optional but recommended for deep probing: [LibreDWG](https://www.gnu.org/software/libredwg/) (`dwgread`) on `PATH`, or point to it with `--dwgread` / `LIBREDWG_DWGREAD`
- One of the conversion tools: GstarCAD viewer (has Tianzheng-to-T3 export), Tianzheng Architecture, or DWG TrueView / LibreDWG for a version-only downgrade

Nothing third-party is bundled here. Install and license the software yourself.

## Quick start

```bash
# 1. Diagnose
python scripts/dwg_probe.py drawing.dwg                                  # fast, header only
python scripts/dwg_probe.py drawing.dwg --deep --out before.json         # entities, proxies, extents

# 2. Convert (see references/procedures.md for the GUI details)
#    GstarCAD viewer: Drawing conversion -> Tianzheng conversion -> save type "Tianzheng 3 file"
#    Tianzheng:      TXDC (single) / PLZJ (batch), CAD version = AutoCAD 2010

# 3. Verify
python scripts/dwg_probe.py drawing_t3.dwg --deep --out after.json
python scripts/t3_check.py before.json after.json      # exit 0 = pass, 1 = fail

# 4. Deliver: <original>_t3.dwg in a separate folder, plus a CSV checklist
python scripts/dwg_probe.py ./delivery --deep --csv checklist.csv
```

The delivery baseline is **AutoCAD 2010 (AC1024)**; change it with `--max-version` if your recipients need a different one.

## Pass criteria (`t3_check.py`)

| Check | Fails when |
|---|---|
| Version | output version is higher than the baseline (default AC1024 / 2010) |
| Entities | count drops more than 5 % |
| Text | count drops more than 5 % |
| Extents | drawing extents shrink more than 2 % (content missing or cropped) |
| Proxies | proxy ratio still > 1 %, or rises versus the source |

Metrics passing is not proof. Always open the output once and check walls, doors/windows, room names and the title block.

## Measured example

One 13.02 MB six-level building layout, converted with the GstarCAD viewer's Tianzheng-to-T3 export:

| Item | Value |
|---|---|
| Time | ~5 s |
| Output | 10.74 MB |
| Version | AC1024 / AutoCAD 2010 |
| Entities | 37,323 -> 38,724 |
| Text | 3,674 -> 3,787 |
| Proxies | 0 -> 0 |
| Extents (1 %-99 % quantile) | 2,175,940.7 x 2,131,633.5 -> 2,246,029.2 x 2,122,411.6 |

## Limitations

- Conversion is **lossy**: MTEXT columns and rich text are simplified, viewports may be blockified, some dimensions may shift. Verify visually before handing drawings to anyone.
- Extents must be computed from geometry quantiles, not from the DWG header — exported headers are frequently stale.
- A version downgrade is **not** T3. If proxies remain, say so.

## License

MIT, see [LICENSE](LICENSE). The scripts call third-party tools but include none of their code.

## Trademarks and disclaimer

Tianzheng, GstarCAD, AutoCAD, DWG TrueView and LibreDWG are products and trademarks of their respective owners. This project is an independent set of operating instructions: it is not affiliated with, endorsed by, or sponsored by those vendors, and it ships no vendor binaries, no activation or membership bypass, and no license-circumvention method. Whether a specific feature requires a login or a paid tier is determined by that software's own prompts and license terms. Use at your own risk; verify every output before using it in production or contractual work.

---
name: cad-to-t3
description: Convert Tianzheng (TCH) CAD drawings into T3 (Tianzheng 3) DWG so that any CAD program and any quantity-takeoff tool can open, edit and import them, with pre-conversion diagnosis, post-conversion verification and a delivery checklist. Use when the user asks to "convert to T3", "save as T3", "Tianzheng to old format", says the recipient "cannot open this drawing" or that "take-off software misses walls and doors", needs T3 for archiving, or wants to batch-convert construction drawings into plain DWG.
---

# CAD to T3

T3 is the flattened Tianzheng 3 format: custom Tianzheng objects (walls, doors, windows, columns, dimensions) are exploded into ordinary CAD entities. Any CAD program can open them, and quantity-takeoff tools stop losing parts. The problem T3 solves is **object type**, not file version.

## Four hard rules

1. **Never report "done" without evidence.** A conversion is only finished when you have the output file plus verification results (version, entity count, text count, opens correctly).
2. **Downgrading a version is not T3.** Saving a drawing as 2010/2004 leaves Tianzheng proxy objects in place; takeoff still misses parts. Say it plainly: "version only, not real T3".
3. **Check drawing orientation** before delivery (north arrow / title block). If the project requires north-up, do not pass the drawing on until it is north-up.
4. **Never overwrite the source.** Write to a separate output folder and add a `_t3` suffix; the original stays untouched.

## Step 1 — Diagnose (always, never skip)

```bash
python scripts/dwg_probe.py <file-or-folder>                 # fast: header only, seconds
python scripts/dwg_probe.py <file> --deep --out before.json  # deep: DWG to DXF, count entities
```

How to read the result:

| Symptom | Meaning | Action |
|---|---|---|
| version <= AC1024 (2010) and proxy_ratio <= 1% | likely already T3 | spot-check visually, then archive |
| proxy_ratio > 1%, or many `ACAD_PROXY_ENTITY` | Tianzheng objects were not flattened | must run Step 2 |
| version >= AC1027 (2013) | version too new | downgrade to 2010 (AC1024); no need to go to 2004 |
| class table contains `TCH_*` | drawing touched by Tianzheng | **not** proof of "not converted": T3 output keeps the class names too |

Diagnosis only yields "probably" or "needs work"; the final call comes from opening the file.

## Step 2 — Convert (pick the path that the machine supports)

Detect the environment first (Windows registry beats a full disk search):

```powershell
Get-ItemProperty HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*`,
  HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\* -EA SilentlyContinue |
  Where-Object { $_.DisplayName -match 'Tianzheng|AutoCAD|GstarCAD|ZWCAD' } |
  Select-Object DisplayName, DisplayVersion
# if the viewer is not in the registry, locate the executable
Get-ChildItem "$env:ProgramFiles","${env:ProgramFiles(x86)}" -Filter dwgfastview.exe -Recurse -Depth 2 -EA SilentlyContinue |
  Select-Object -First 1 FullName
```

- **GstarCAD viewer installed** (simplest path, needs neither Tianzheng nor AutoCAD) — see `references/procedures.md` §1.
  Path: `File -> Drawing conversion -> Tianzheng conversion` (command `_icexport`) -> "Export drawing" dialog -> save type "Tianzheng 3 file" -> Save.
  The output is **AutoCAD 2010 (AC1024)**, which already meets the common 2010 delivery baseline; no extra downgrade needed. Downgrade only when the recipient explicitly asks for 2004.
- **Tianzheng Architecture itself installed** — see `references/procedures.md` §2. Single sheet `TXDC` (export drawing), batch `PLZJ` (batch convert to old format, type 3), CAD version = AutoCAD 2010.
- **Neither available** — version downgrade only (`references/procedures.md` §3), and you **must** say it is not real T3: proxy objects remain, so recommend converting on a machine that has the proper tool.

## Step 3 — Verify (no verification, no completion)

```bash
python scripts/dwg_probe.py <output> --deep --out after.json
python scripts/t3_check.py before.json after.json
```

`t3_check.py` fails when: output version exceeds the baseline (default 2010/AC1024), entity count drops more than 5%, text count drops more than 5%, drawing extents shrink more than 2%, or proxy ratio rises. Any failure means go back and investigate rather than shipping.

Always also **look at it once**: open the output in a viewer or export one PDF page and confirm walls, doors/windows, room names and the title block are present. All-green metrics do not replace eyes.

## Step 4 — Deliver

- Output folder: `<output root>\<project>\T3_delivery_<date>\`; the source stays where it is.
- Naming: `<original>_t3.dwg`; skip the suffix if the original already ends with `_t3` (avoid `_t3_t3`).
- Checklist: one row per drawing (source name / output name / size / version / entity count / verdict / items for manual review), written to CSV.
- Report: conclusion first (how many converted, how many are real T3, how many are only downgraded), then what is unresolved.

## Pitfalls

- The GstarCAD viewer appends `_t3` automatically; typing a full path by hand easily produces `_t3_t3`.
- "Convert viewports to blocks" is on by default; drawings with viewports get blockified — confirm the recipient accepts that.
- MTEXT columns and rich text are simplified during conversion: lossy by nature. Only Tianzheng itself preserves them exactly.
- Deep probing a large drawing (>10 MB) takes minutes; run it in the background instead of assuming it hung.
- Closing the viewer prompts "save changes to <source>?" — always choose **No**, otherwise the source is overwritten.

## Scope and third-party notice

This skill only describes UI/command steps for third-party software that the user must install and license themselves. It ships no third-party binaries, no cracks, and no methods for bypassing licensing, activation, or membership limits. Whether a given feature needs a login or a paid tier is governed by the software's own prompts and EULA — check there, not here. Product names and trademarks belong to their respective owners; this project is not affiliated with or endorsed by them.

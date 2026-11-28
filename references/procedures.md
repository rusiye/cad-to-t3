# Operating details for the three conversion paths

Contents: §1 GstarCAD viewer (no Tianzheng/AutoCAD needed) | §2 Tianzheng itself | §3 version-only downgrade (fallback) | §4 verification and visual check | §5 delivery checklist

---

## §1 GstarCAD viewer (verified 2026-11-27)

Requires neither Tianzheng nor AutoCAD. Typical install path: `<drive>:\Gstarsoft\DWGFastView\dwgfastview.exe` (10.7.x); locate it via the registry or a filename search if installed elsewhere.

1. Launch the viewer and open the drawing (recent-files list or toolbar "Open").
2. Click **Tianzheng conversion** in the **Drawing conversion** group of the toolbar (internal command `_icexport`).
   - The group sits to the right of "File" and "Print output", together with PDF-to-CAD, 3D conversion and drawing splitting. If you land in "PDF to CAD" by mistake, close it and start again.
3. The **Export drawing** dialog appears with these fields:
   - Save in: defaults to the last folder — **ignore it**, you can type an absolute path in the filename box.
   - File name: `_t3` is appended automatically.
   - Save as type: dropdown offers **Tianzheng 3 / 5 / 6 / 7 / 8** (default 8). **Choose "Tianzheng 3 file (*.dwg)"**.
   - Options: partial export / **convert viewports to blocks (checked by default)** / bind xrefs / layer conversion (from -> to). Keep defaults for normal delivery; uncheck viewport-to-block if the recipient must edit viewports.
4. Type the full output path in the filename box (`<drive>:\...\<name>_t3.dwg`) so you do not have to navigate folders, then click **Save**.
5. It finishes immediately with no progress bar. The command line prints `Export succeeded <path>`; confirm the file time and size in the output folder.
6. When closing the viewer it asks "save changes to <source>?" — **always answer No**. Export does not modify the source, but the program marks the document dirty; a hasty "Yes" overwrites the original.

Measured record (a 13.02 MB six-level building layout sample):

| Item | Measured value |
|---|---|
| Export time | about 5 seconds |
| Output size | 10.74 MB |
| Output version | **AC1024 / AutoCAD 2010** (exactly the 2010 baseline) |
| Proxy objects | 0 in, 0 out |
| Entities | 37,323 -> 38,724 |
| Text entities | 3,674 -> 3,787 |
| Drawing extents (1 %-99 % quantile) | 2,175,940.7 x 2,131,633.5 -> 2,246,029.2 x 2,122,411.6 (width +3.2 %, height -0.4 %) |
| Account state | the export dialog and save worked without signing in; whether a login or paid tier is required depends on the software's own prompts |

The "Tianzheng 3" option refers to the **Tianzheng object version**; the DWG file itself is 2010 format. With a 2010 baseline, the output is deliverable as-is; add a downgrade pass (§3) only when the recipient names 2004.

Batch: the viewer processes the currently open document; loop "open -> Tianzheng conversion -> save" for multiple sheets. If a batch list ("add files") appears, use it; do not hunt for one that is not there.

---

## §2 Tianzheng Architecture itself (most reliable when available)

Single sheet:
1. Open the drawing in Tianzheng -> command line `TXDC` (export drawing) or `ZTDG` (export whole drawing) -> Enter.
2. In the dialog choose **save type "Tianzheng 3 file (*.dwg)"** and **CAD version "AutoCAD 2010"** (matches the baseline; pick 2004 only if explicitly requested), then save.

Batch:
1. Command line `PLZJ` (batch convert to old format) -> multi-select drawings (Ctrl).
2. Tianzheng version = **3** (or type `3` when prompted), CAD version = **AutoCAD 2010**.
3. "Append a suffix to exported file names" is optional; ticking it yields `_t3`. Leaving it unticked risks overwriting files with the same name, so ticking is safer.
4. Choose the output folder -> OK and wait for completion.

Note: if Tianzheng commands do nothing, the add-in is probably not correctly installed or licensed (`Ctrl + =` bringing up the screen menu indicates it is loaded). Tianzheng is an ARX plug-in and cannot run graphical export headless through `accoreconsole`; the `PLZJ` dialog is the practical batch route.

---

## §3 Version-only downgrade (fallback, not real T3)

Use when neither Tianzheng nor the GstarCAD viewer exists, or when the recipient only needs a lower DWG version and the drawing is confirmed to hold no Tianzheng objects.

Two tools:

1. **DWG TrueView (free from Autodesk, recommended)**
   Open TrueView -> File -> **DWG Convert** (batch) -> add files -> output format *AutoCAD 2010 Drawing* (2004 if named) -> output folder -> Convert.
   It uses the Autodesk engine, so layer and annotation fidelity is the best available here.

2. **LibreDWG (command line)**
   ```
   dwgread -O DXF -o a.dxf a.dwg
   dxf2dwg --as r2010 -o a_2010.dwg a.dxf
   ```
   This rebuilds the whole drawing; HATCH and some dimensions may deform, so **always** compare entity and text counts with `dwg_probe.py --deep`.

Either way, state explicitly to the user: **this is a version downgrade only; Tianzheng objects (proxies) are still there, so it is not T3.**

---

## §4 Verification and visual check

1. Run `dwg_probe.py --deep` before and after, then `t3_check.py` to compare entity count, text count, layer count, extents, proxy ratio and version.
   - Compute extents from the **1 %-99 % quantile of actual geometry**, never from the header `$EXTMIN/$EXTMAX`: measured exports carry stale header values, and trusting them turns a good conversion into a false "missing content" verdict.
   - A few entities carry junk coordinates left by plug-ins (we measured 1e8 scale), which is why quantiles are mandatory; naive min/max produces astronomical numbers.
2. Passing metrics is not proof; look at the drawing:
   - Open the output in a viewer and check wall continuity, doors/windows, room names/annotations for garbled text, and the title block.
   - Or export a single PDF page.
3. Orientation check (project rule): confirm the north arrow/title block orientation. If the project requires north-up, rotate first and do not proceed otherwise.
4. Drawings with many DIMENSION entities are the riskiest: check that dimension text did not shift — that is where conversions break most often.

---

## §5 Delivery checklist

CSV columns (produced directly by `dwg_probe.py --csv`):

`name, size_mb, dwg_version, dwg_version_code, entities_total, proxy_ratio, layers, text_total, verdict, file`

Add two manual columns: `open_items` (e.g. "version only, not T3", "viewports blockified", "orientation unconfirmed") and `delivered_by / date`.

Report order for the user:
1. how many drawings were processed and how many succeeded;
2. how many are real T3 and how many are only downgraded;
3. which ones need a human look, and what to look at;
4. leftovers and recommendations (e.g. re-convert on a machine with Tianzheng).

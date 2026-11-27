@kit/CLAUDE.md

# S100-Mini manual: project notes

The rules above are the shared house style from the manual kit (`kit/`, a git submodule). This section only adds
what is specific to the S100-Mini manual.

## Build

1. Images first, only if the boards, assembly or simulator changed. Run them with KiCad's Python:
   `& "C:\Program Files\KiCad\10.0\bin\python.exe" tools\manual\build_images.py [step ...]`
   - Steps: `glb leds blender boards calib panels sch post`.
   - It also drives Blender (`render_assembly.py`) and writes `img/calib.json`, which the `pcbfig` overlays use.
   - `MANUAL_QUICK=1` gives fast, low-quality Blender previews.
   - The simulator screenshot comes from `tools/manual/shoot_simulator.py`. Run `firmware/simulator/serve.py 8765`
     first.
2. Pages: `python doc/manual/kit/build_manual.py`. It must report `overflow: none` and exactly 63 pages, unless you
   added or removed pages on purpose.
3. Don't commit the PDF or `manual.print.html`; they are in `.gitignore`. CI builds the PDF, and a `manual-issue-N`
   tag publishes it as a GitHub release.

## Content

- Chapters: 1 system, 2 controller, 3 power, 4 front panel, 5 ANC accessory port, 6 firmware, 7 programming,
  8 tree, 9 build. Appendices: A enclosure, B schematics, C tools. The back page is the revision history.
- The net colours mean these signals in this project: `v5` VBUS and ANC_5V, `v3` +3V3 and ANC_3V3, `data` ANC DATA
  (WS2812, UART, PWM), `i2c` buffered SDA and SCL, `aux` AUX1–4, `id` the ANC ID pin, `ctl` ANC_EN, ANC_FAULT_n
  and BTN_ADC.
- Requirement tags come from `doc/s100-tree-system-spec.md` (PWR-, SYS- …) and `doc/anc-interface-spec.md` (IF-…).
  The order of authority is in the "Sources of truth" table on page 3 (`src/00-front.html`).
- `pcbfig` in `data-mode="pixels"` is set up for the tree: pixels 16 and 26 are gold (the star), 1–21 green and the
  rest blue.
- Open items, spec changes and gaps in the documentation or CAD go in `doc/open-items.md`, not in the manual.
- Part numbers: LO-002 controller, LO-003 tree A, LO-004 tree B, LO-005 baseplate.

## Releases and tags

- Each item has its own tags: `manual-issue-N` for the manual, `lo-00X-issue-N` for the boards, `fw-X.Y.Z` for
  the firmware.
- For a new manual issue:
  - add a row on `src/12-revisions.html`;
  - set `issue` and `date` in `manual.json`;
  - rebuild;
  - update the release links in `README.md` and `doc/manual/README.md`;
  - commit, then push the `manual-issue-N` tag.
- Update the manual whenever the design changes.

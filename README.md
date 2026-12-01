# S100-Mini

A desk-sized model of a motor inverter (commonly known as a drive) with a
working controller inside, a two-digit display and two keys, and an open
16-way accessory port. The first accessory is a two-board PCB Christmas tree
with 38 addressable RGB LEDs.

![S100-Mini with the tree accessory](doc/manual/img/assembly_hero.jpg)

## Project manual

Everything about the project is in the manual: the system, the controller
circuits, power limiting, the display and keys, the accessory port interface,
the firmware, programming and the simulator, the tree, the build and bring-up,
schematics and the tools used.

- **[S100-Mini Project Manual, Issue 1 (PDF)](https://github.com/lukeore/s100-mini/releases/download/manual-issue-1/S100-Mini_Project_Manual.pdf)**:
  A4 landscape, made to read on screen; pages tagged REFERENCE print cleanly.
  Every issue is on the [releases page](https://github.com/lukeore/s100-mini/releases);
  CI builds it from the sources here, so the PDF isn't committed.

The manual's sources are in [doc/manual/](doc/manual/), and its style and build
scripts come from the [manual kit](https://github.com/lukeore/manual-kit), a
submodule at `doc/manual/kit`. Clone with `--recurse-submodules`, or run
`git submodule update --init`. To rebuild:

```powershell
& "C:\Program Files\KiCad\10.0\bin\python.exe" tools\manual\build_images.py   # only if the boards changed
python doc\manual\kit\build_manual.py
```

## Repository

| Folder | Contents | Manual |
|---|---|---|
| `controller/` | LO-002 controller: KiCad project, layout notes | chapters 2–4 |
| `tree/` | LO-003 tree A, LO-004 tree B, and the tree panel | chapter 8 |
| `plate/` | LO-005 baseplate | chapter 8 |
| `panel/` | Controller and baseplate production panel, order files | chapter 9 |
| `assembly/` | Hand-fit order list and part maps | chapter 9 |
| `firmware/` | MicroPython application, tests, web simulator | chapters 6–7 |
| `doc/` | Specifications, open items, the manual | chapter 5 (ANC-IF) |
| `tools/` | Panel, assembly-map and manual build scripts | appendix C |

The specifications in `doc/` stay the authority for requirements:
[system spec](doc/s100-tree-system-spec.md),
[accessory port interface (ANC-IF)](doc/anc-interface-spec.md),
[controller BOM](doc/controller-bom.md) and
[firmware spec](firmware/firmware_spec.md). Open items and known gaps are
tracked in [doc/open-items.md](doc/open-items.md).

## Quick start

```powershell
python firmware\simulator\serve.py              # web simulator, opens http://localhost:8000/simulator/
cd firmware\application; python tests\run.py    # firmware tests
```

## Licence

Copyright © 2026 Luke Orehawa. This is a personal project.

| Part | Licence |
|---|---|
| Hardware: `controller/`, `plate/`, `tree/`, `panel/`, `assembly/` | [CERN-OHL-S-2.0](LICENSES/CERN-OHL-S-2.0.txt) |
| Software: `firmware/`, `tools/` | [MIT](LICENSES/MIT.txt) |
| Documentation: `doc/` (including the project manual) and the markdown notes | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |

A new accessory board that only uses the ANC interface is your own design,
and you choose its licence. Reusing this project's circuits or layout brings
CERN-OHL-S-2.0 with them. Third-party files keep their own terms;
[LICENSE](LICENSE) lists them.

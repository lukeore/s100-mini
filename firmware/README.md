# S100 controller firmware

MicroPython v1.29.0 application for the LO-002 controller (XIAO RP2040). The spec is in [firmware_spec.md](firmware_spec.md) and the simulator plan in [simulator/plc_sim.md](simulator/plc_sim.md).

| Folder | Contents |
|---|---|
| `application/` | The application (`app/`), hardware layers (`hal/`), tests, target `boot.py`/`main.py` |
| `simulator/` | Web simulator: page, `hal_web.py`, board images and LED positions |
| `lib/` | Library submodules; `mp_ironplc_vm` provides the `ironplc` VM for PLC mode |
| `plc/` | `s100_io.st`: the PLC process image types (firmware_spec.md §7) |
| `tools/` | `build_mpy.py`: compiles the target files to `.mpy` in `build/mpy/` |
| `embedded/` | MicroPython build and board files, if required |

Clone with `git clone --recurse-submodules`, or run `git submodule update --init` in an existing clone: PLC mode, the tests and the simulators need `lib/mp_ironplc_vm`.

## PLC programs in the simulators

Put a compiled program at `application/plcapp.iplc`. The web simulator and `run_sim.py` load it as the board loads `/plcapp.iplc`; enter PLC mode with a BTN1 long press or `PLC ON`. In `run_sim.py`, `!plc path` loads another file.

## Web simulator

```powershell
python firmware\simulator\serve.py
```

This opens http://localhost:8000/simulator/. Edit any file in `application/` and reload the page to run the new code. Add `?selftest` to the address to run the scripted checks; the page title then reads `SELFTEST PASS`.

## Tests and terminal simulator

From `firmware/application`:

```powershell
python tests\run.py          # or: micropython tests/run.py
python run_sim.py            # type STAT?, FN 4, !press 1, !oc on, ...
```

## Board images

After changing a PCB, regenerate the simulator's images and LED positions:

```powershell
& "C:\Program Files\KiCad\10.0\bin\python.exe" firmware\simulator\tools\export_layout.py
```

## Target (when the boards arrive)

The PC tools are pinned in [requirements.txt](requirements.txt), at the board's MicroPython version (v1.29.0):

| Tool | Used for |
|---|---|
| [mpremote](https://docs.micropython.org/en/latest/reference/mpremote.html) | Copies the MicroPython application and the PLC program (`plcapp.iplc`) to the board over USB; REPL |
| [mpy-cross](https://pypi.org/project/mpy-cross/) | MicroPython cross compiler: compiles `.py` to `.mpy` bytecode on the PC ([compiled deployment](#compiled-mpy-deployment)) |

Install both once with Python 3:

```powershell
python -m pip install -r firmware\requirements.txt
```

mpremote finds the board by itself. If several are plugged in, add `connect COMn` after `mpremote`, naming the REPL port (CDC#1, usually the lower number; `mpremote connect list` shows both).

**Always put `resume` after `mpremote`** (and after `connect COMn`). Without it, mpremote soft-resets the board before a file command. That removes CDC#2, which `boot.py` adds, so the board re-enumerates, Windows drops the port and mpremote fails with `ClearCommError`. With `resume`, mpremote just interrupts `main.py`.

```powershell
mpremote resume mip install usb-device-cdc
mpremote resume cp -r firmware\application\app firmware\application\hal :
mpremote resume cp firmware\application\board_constants.py firmware\application\usbcdc.py firmware\application\boot.py firmware\application\main.py :
mpremote resume cp -r firmware\lib\mp_ironplc_vm\module\ironplc :lib/
mpremote resume cp plcapp.iplc :   # PLC program (firmware_spec.md §7)
mpremote resume reset
```

### Compiled (.mpy) deployment

The board can run the files as source, as above, or precompiled to `.mpy` by **mpy-cross**, the MicroPython cross compiler. The `.mpy` files import faster and use less RAM, because the board doesn't compile them. Use them when the `ironplc` VM is slow to load or runs out of memory.

`tools/build_mpy.py` runs mpy-cross over `app/`, `hal/` (not `hal_sim.py`), `board_constants.py`, `usbcdc.py` and the `ironplc` VM. It writes the result to `build/mpy/` (gitignored), laid out as on the board. `boot.py` and `main.py` are copied as source, because MicroPython only runs those two as `.py`.

The `.mpy` format is tied to the MicroPython version: v1.29.0 writes mpy v6.3. The script checks that mpy-cross is v1.29.0 and stops if not, since a mismatched `.mpy` fails on the board with `ValueError: incompatible .mpy file`. No `-march` is needed, because the project has no `@native` or `@viper` code. Options: `--clean` empties the output first; `--out DIR` writes elsewhere.

```powershell
python firmware\tools\build_mpy.py --clean
```

Remove any `.py` copies from the board first: when both are present, MicroPython imports the `.py`.

```powershell
mpremote resume rm -r :app :hal :lib/ironplc
mpremote resume rm :board_constants.py :usbcdc.py
mpremote resume cp -r firmware\build\mpy\app firmware\build\mpy\hal :
mpremote resume cp firmware\build\mpy\board_constants.mpy firmware\build\mpy\usbcdc.mpy firmware\build\mpy\boot.py firmware\build\mpy\main.py :
mpremote resume cp -r firmware\build\mpy\lib\ironplc :lib/
mpremote resume reset
```

`mpremote resume ls :app` should list only `.mpy` files.

### Uploads and the watchdog

Any mpremote command stops `main.py`. The watchdog can't be stopped, so `main.py` stretches it to 8.3 s and leaves a `/user_stop` marker; the board then restarts and resumes as it was, PLC mode included (firmware_spec.md PLC-07c). Keep each mpremote command under 8.3 s, and give the board a few seconds to restart between commands.

`hal/hal_rp2.py` has not run on hardware yet; bring-up follows plc_sim.md Phases 4–5.

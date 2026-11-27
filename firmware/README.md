# S100 controller firmware

MicroPython v1.29.0 application for the LO-002 controller (XIAO RP2040). The spec is in [firmware_spec.md](firmware_spec.md) and the simulator plan in [simulator/plc_sim.md](simulator/plc_sim.md).

| Folder | Contents |
|---|---|
| `application/` | The application (`app/`), hardware layers (`hal/`), tests, target `boot.py`/`main.py` |
| `simulator/` | Web simulator: page, `hal_web.py`, board images and LED positions |
| `embedded/` | MicroPython build and board files, if required |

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

[mpremote](https://docs.micropython.org/en/latest/reference/mpremote.html) copies files to the board over USB. Use it for both the MicroPython application and the PLC program (`plcapp.iplc`). Install it once with Python 3:

```powershell
pip install mpremote
```

It finds the board by itself. If several are plugged in, add `connect COMn` after `mpremote`. Then:

```powershell
mpremote mip install usb-device-cdc
mpremote cp -r firmware\application\app firmware\application\hal :
mpremote cp firmware\application\board_constants.py firmware\application\usbcdc.py firmware\application\boot.py firmware\application\main.py :
mpremote cp -r firmware\lib\mp_ironplc_vm\module\ironplc :lib/
mpremote cp plcapp.iplc :          # PLC program (firmware_spec.md §7)
mpremote reset
```

`hal/hal_rp2.py` has not run on hardware yet; bring-up follows plc_sim.md Phases 4–5.

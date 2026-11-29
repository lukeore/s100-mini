# Simulator – Implementation Plan (draft v0.1)

Goal: develop and test the complete MicroPython application before the JLC boards arrive, so that the same code controls the real LO-002 controller and the tree on first power-up. Only the target HAL (`hal_rp2`) and bring-up checks are left for the hardware.

Implements `../firmware_spec.md` SW-01 to SW-08.

## Status (2026-11-23)

| Phase | State |
|---|---|
| 1 HAL contract + PC harness | Done. `hal/api.py`, `hal/hal_sim.py`, `tests/run.py` |
| 2 Application on the simulator | Done. 34 tests pass on MicroPython v1.29.0 (unix) and CPython |
| 3 Web simulator | Done. `?selftest` passes 11 checks on the v1.29.0-6 webassembly build |
| 4 Target HAL | `hal_rp2.py`, `boot.py`, `main.py` written and `mpy-cross` clean; not yet run on an RP2040. `tests/hw/` not started |
| 5 Bring-up | Waiting for boards |

Differences from this plan: the application is tick-driven (`App.tick()` every 10 ms) rather than an `asyncio` task set; only the target `main.py` uses `asyncio`. The browser bridge is `simulator/hal_web.py`, which drives `hal_sim.Sim` directly.

## 1. Principle: keep the HAL thin

The HAL stops at the lowest level that both the target and the simulator can provide: pin levels, ADC raw counts, I²C bytes, a pixel buffer, a byte stream. Everything above it is shared and runs unchanged in all three environments. This includes the XL9555 driver, ID decode, button decode, the power limiter, faults, the command parser and the lighting functions.

The simulator models the **hardware**, not the application. That way it exercises the same code paths as the real board:

| Simulated part | Model |
|---|---|
| ANC_ID | ADC counts from the real divider: 10 kΩ (R29) to 3V3, R_ID to GND (tree R1 = 1.10 kΩ; NONE = open; INVALID = short or off-window value) |
| Buttons | ADC counts from the real ladder: R26 10 kΩ pull-up, R27 10 kΩ (BTN1), R28 4.7 kΩ (BTN2); optional noise and bounce |
| XL9555 (0x20) | Register model: input, output, polarity and config registers (0x00–0x07), power-up state all inputs; LED lit = pin configured as output **and** driven low |
| U2 TPS2553 | ANC_5V on only while ANC_EN is high; current = pixel estimate + board static load; above the trip (default 370 mA, settable 330–420) → ANC_5V off, FAULT_n low |
| U5 / U6 buffers | Pixel frames and board-side I²C are delivered only while ANC_EN is high and ANC_5V is up |
| WS2812 chain | GRB, 38 pixels, mapped to PCB positions; frames are dropped while unpowered |
| CDC#2 | Line stream |
| Clock, watchdog, flash | Virtual ms clock; watchdog reset restarts the app; settings file in the sim filesystem |

Electrical values come from one shared file, `application/board_constants.py` (resistors, ADC full scale, I²C addresses, pixel count), which both the application and the simulator import.

## 2. Layout

```
firmware/
  application/
    boot.py, main.py           # target entry points (main.py builds hal_rp2 and starts app)
    app/                       # shared application modules
    hal/
      api.py                   # HAL interface (documented method set)
      hal_rp2.py               # target: machine, rp2 PIO, usb.device
      hal_sim.py               # unix port: hardware models from §1
    tests/                     # unit + scenario tests (unix port)
  simulator/
    index.html, sim.js, sim.css
    hal_web.py                 # hal_sim models + JS bridge for I/O and drawing
    assets/                    # board renders, layout.json
    tools/
      export_layout.py         # KiCad PCB → layout.json (LED, segment, button positions)
      make_manifest.py         # list of application files for the page to load
```

`hal_web` reuses the hardware models in `hal_sim` and replaces only stdin/stdout, the clock source and the drawing output.

## 3. Phases

### Phase 1 – HAL contract and PC test harness
- Write `hal/api.py`: pins, ADC, I²C (`readfrom_mem`/`writeto_mem` with timeout errors), pixel `write(buf)`, stream, clock, watchdog, settings.
- Write `hal_sim.py` with the models from §1.
- Test runner on the MicroPython unix port (`micropython tests/run.py`), with `unittest` from micropython-lib.
- Exit: one test drives a simulated button press and checks a changed XL9555 output register.

### Phase 2 – Application on the simulator
- Build the modules in this order: ID decode, ANC control and faults, display driver, buttons, power limiter, lighting functions, CDC#2 command set, settings.
- Each module has unit tests. Add scenario tests for power-up, F1 retry/latch, F3 (ID change while running), F4, F5 and `STAT?`.
- Exit: every requirement in `firmware_spec.md` §3–§6 is covered by a test, and all tests pass.

### Phase 3 – Web simulator
- Load the MicroPython v1.29.0 webassembly port from the matching npm release (`@micropython/micropython-webassembly-pyscript`) through jsDelivr. If that release doesn't match v1.29.0, build `ports/webassembly` from the v1.29.0 tag and keep the output in `embedded/`.
- On load, the page fetches the `application/` files from the manifest, writes them into the wasm filesystem and starts the app with `hal_web`.
- `export_layout.py` reads `controller/controller.kicad_pcb` (LED1–16, SW1–2) and `tree/tree_a.kicad_pcb` / `tree_b.kicad_pcb` (D1–D38, front and back). It writes `layout.json`, which places SVG overlays on the PCB renders.
- UI as described in SW-08: clickable buttons with short press, long press and both together; tree plug/unplug and ID choice; overcurrent and I²C fault injection; CDC#2 console; readouts of ANC_EN, current and faults.
- Served locally with `python -m http.server` from `firmware/`, because wasm cannot load from `file://`. It can also be published as a static site.
- Exit: the page reproduces the Phase 2 scenarios interactively.

### Phase 4 – Target HAL before the boards arrive
- Write `hal_rp2.py`:
  - PIO WS2812 program on GP0
  - I²C1 on GP6/GP7
  - ADC on GP27/28/29
  - pins GP1/GP26 and the AUX pins
  - dual CDC in `boot.py` (`usb.device`)
  - `machine.WDT`
  - settings as a JSON file
- Check it on any spare RP2040 board if one is available (a Pico or a bare XIAO). PIO, USB CDC, ADC and I²C can all be tested without the carrier.
- Choose the firmware image: the official MicroPython v1.29.0 rp2 release that suits the XIAO RP2040 (2 MB flash). If no build fits, record a board definition in `embedded/` and build from the v1.29.0 tag.
- Write `tests/hw/` bring-up scripts. These are manual or semi-automatic, and run on the target with `mpremote`:
  1. ANC_EN off: measure that ANC_5V = 0 V and DATA = 0 V.
  2. Walk the display segments one by one; check the segment map against S5. Done 28 Nov 2026: the wiring matches.
  3. Print the button ADC for each state; compare it with the decode windows.
  4. Read the ID ADC with no tree, then with the tree; compare with the model.
  5. ANC_EN on: chase one pixel through D1–D38; check the chain order against TREE-02.
  6. Full-white step test: measure ANC current against the power-limiter estimate; calibrate the per-LED current.
  7. Overcurrent (optional, bench load on ANC_5V): FAULT_n goes low and F1 is reported.

### Phase 5 – Bring-up on arrival
- Flash MicroPython, copy `application/` with `mpremote`, then run `tests/hw/` in order.
- Feed measured values back into `board_constants.py`: ADC readings, per-LED current, trip point. Re-run the PC tests and the simulator with the updated values.
- Exit: the target passes the hw checks and the same scenario list as the simulator.

## 4. Rules that keep the sim and the target in step
- Application code imports only `hal.api`. Neither `machine` nor `js` is imported outside `hal_*`.
- Use only modules that exist on both the rp2 and webassembly ports (`asyncio`, `struct`, `json`, `time` via the HAL). The CI-style check is a test that imports every app module under the unix port with `machine` absent.
- MicroPython **v1.29.0** on the target, the unix port and the wasm build. Change all three together.
- No CPU timing assumptions: the frame rate and button sampling come from the HAL clock, and are checked on the target in Phase 5.

## 5. Open items
1. Confirm which official v1.29.0 rp2 build to use for the XIAO RP2040, and that its `usb.device` supports two CDC interfaces.
2. Confirm that a v1.29.0 webassembly npm release exists, and how its `asyncio` works with the browser event loop.
3. Scale and offset of the existing board renders (`*-side1.png`, `*-side2.png`) against KiCad coordinates, so the overlays line up; the side 2 renders are mirrored.

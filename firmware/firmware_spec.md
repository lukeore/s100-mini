# S100 Controller – Firmware Specification (draft v0.1)

Target: LO-002 S100-Mini controller, Seeed XIAO RP2040.
Requirement sources: `doc/s100-tree-system-spec.md` (v0.21) and `doc/anc-interface-spec.md` (ANC-IF rev 1.9). Where this document and those differ, those take precedence.

## 1. Platform and structure

| Folder | Contents |
|---|---|
| `embedded/` | MicroPython build and board files for the rp2 port, if required |
| `application/` | The application (MicroPython), HAL implementations and tests |
| `simulator/` | Interactive web simulator (SW-08) |

- **SW-01** Runtime: the official MicroPython **rp2 port** (RP2040), **v1.29.0**. No custom C modules. The unix and webassembly builds used for simulation shall be the same version.
- **SW-02** The application shall be written in MicroPython and kept in `application/`. It is deployed to the board filesystem (`boot.py`, `main.py`, modules).
- **SW-03** The application shall be developable and testable **without hardware**:
  - Only a hardware abstraction layer (HAL) may import `machine`, `rp2`, `neopixel` or `usb.device`.
  - All HAL implementations share one interface: `hal_rp2` (target), `hal_sim` (PC, for tests) and `hal_web` (browser, SW-08).
  - Application modules receive HAL objects at start-up. They never import a HAL directly.
- **SW-04** HAL interface: digital pins (ANC_EN, ANC_FAULT_n, AUX1–4), ADC channels (ID, buttons, AUX4), the I²C bus, the pixel output (PIO), the UART/SPI for P2/P4, the CDC#2 stream, the clock (ms ticks), the watchdog and the settings store.
- **SW-05** `hal_sim` shall run on the MicroPython **unix port** and provide:
  - settable ADC voltages and pin levels, so the ID, buttons and FAULT_n can be scripted
  - a simulated XL9555 at 0x20, with injectable bus errors
  - capture of pixel frames, with current estimation
  - CDC#2 on stdin/stdout or a TCP socket
  - a controllable clock, so tests run faster than real time
  - an optional terminal view of the display digits and the tree pixels.
- **SW-06** The application shall be cooperative and non-blocking: the platform calls `App.tick()` every 10 ms, and no application code sleeps or waits. All timing comes from the HAL clock. On the target, `main.py` runs the tick under `asyncio`.
- **SW-07** Tests run on the unix port against `hal_sim` (they also run on CPython). They cover:
  - unit tests per module: ID decode, button decode, segment encoding, command parser, power limiter
  - scenario tests: power-up, F1 retry/latch, ID change (F3), display bus failure (F4), the P2 handshake (F5), `STAT?` content.
- **SW-08** Web simulator (`simulator/`): a web page that runs the **unchanged** `application/` code on the MicroPython **webassembly port**, through a third HAL implementation, `hal_web`, that is bridged to JavaScript.
  - It shows the controller (LO-002) and the tree (LO-003/LO-004) PCBs, using the board renders.
  - The 16 display segments and 38 tree pixels are drawn at their PCB positions and update live. Both tree faces are shown.
  - BTN1 and BTN2 are clickable, with short and long press and both together.
  - Controls: plug or unplug the tree (ID NONE/ID1/DEV/INVALID); force ANC_FAULT_n (overcurrent); inject display I²C errors.
  - A CDC#2 console sends commands and shows responses. WebSerial may optionally connect the same page to real hardware.
  - Readouts: ANC_EN state, estimated ancillary current, active faults.
  - The page runs as a static site with no server-side code.

## 2. Pin map

| GPIO | XIAO | Net | Direction | Peripheral |
|---|---|---|---|---|
| GP0 | D6 | ANC_DATA_MCU | out | PIO (WS2812) / PIO UART TX (P2) / GPIO-PWM (P3) |
| GP1 | D7 | ANC_EN | out | GPIO (10 kΩ ext. pull-down) |
| GP26 | D0 | ANC_FAULT_n | in | GPIO, active low (10 kΩ ext. pull-up) |
| GP27 | D1 | ANC_ID | analogue | ADC1 |
| GP28 | D2 | BTN_ADC | analogue | ADC2 |
| GP6 / GP7 | D4 / D5 | I2C_SDA / I2C_SCL | bidir | I²C1 |
| GP3 | D10 | AUX1_MCU | per profile | SPI0 TX / PIO |
| GP2 | D8 | AUX2_MCU | per profile | SPI0 SCK |
| GP4 | D9 | AUX3_MCU | per profile | SPI0 RX / UART1 TX |
| GP29 | D3 | AUX4_MCU | per profile | ADC3 / GPIO (CS_n) |

Disable internal pulls on GP27 and GP28. XIAO on-board LEDs (RGB on GP11/GP12, user LED on GP16/17/25) shall be kept off (power budget).

## 3. Power-up sequence

1. ANC_EN low; GP0 and AUX1–4 as inputs with pull-downs.
2. Configure the display expander; show lamp test "88." then the firmware version.
3. Read ID (§4.4) and select the board definition and profile.
4. Valid ID: drive ANC_EN high, hold DATA low ≥ 10 ms, configure AUX per profile, start the selected function.
   NONE: display "--", ANC_EN stays low. INVALID/unknown: "F3", ANC_EN stays low.
5. Start the watchdog.

## 4. Interfaces

### 4.1 ANC_EN (GP1)
- Gates ANC_5V/ANC_3V3 (U2), the DATA buffer OE (U5) and the I²C buffer EN (U6) together.
- High only while a valid board is fitted, `ANC ON` is in force and no fault is latched.
- Drive low on any fault, on `ANC OFF`, and before reboot.

### 4.2 ANC_FAULT_n (GP26)
- Low while ANC_EN is high = overcurrent → ANC_EN low, fault F1.
- Ignore while ANC_EN is low (TPS2553 deglitches FAULT internally).
- Auto-retry up to 3 times at 2 s intervals; then latched until a button press or `ANC ON`.

### 4.3 ANC_DATA (GP0) – by profile
| Profile | Function |
|---|---|
| P1 | PIO WS2812 stream, 800 kHz, GRB, length from board table |
| P2 | UART TX 115200 8N1 (5 V via buffer) |
| P3 | Digital or PWM, 100 Hz–20 kHz |
| P4 | Optional, board-defined |

- No activity for ≥ 10 ms after ANC_EN rises.
- P1 power limit: every frame, estimate current from pixel values × board per-LED current and scale the frame so the total is ≤ 300 mA.

### 4.4 ANC_ID (GP27, ADC1)
- Ratio = ADC / full-scale (10 kΩ pull-up to 3V3). Average ≥ 8 samples.
- Windows ±0.04 around nominal (ANC-IF §6); between windows = INVALID; < 0.05 = INVALID; ≈ 1.00 = NONE.
- Read at power-up, before every enable, and at ≥ 1 Hz while running. A change while running → all off, F3.

| Code | Ratio | Board | Profile |
|---|---|---|---|
| ID1 | 0.099 | Tree v1 | P1 |
| DEV | 0.901 | Development | set by `ANC PROFILE n` |
| other | – | reserved → INVALID | – |

### 4.5 Buttons (GP28, ADC2)
- Sample at ≥ 100 Hz; accept a state after 3 equal consecutive samples.

| State | Window |
|---|---|
| None | > 2.48 V |
| BTN1 | 1.35–2.48 V |
| BTN2 | 0.93–1.35 V |
| Both | < 0.93 V |

| Action | Function |
|---|---|
| BTN1 short | Next function |
| BTN2 short | Previous function |
| BTN2 long (≥ 1 s) | Brightness step |
| Both long (≥ 1 s) | ANC on/off |
| Any press | Clears latched F1 |

- "Both" held > 30 s: ignore buttons until released (FLT-04).

### 4.6 I²C1 host bus (GP6/GP7) – display
- 100 or 400 kHz; ext. 4.7 kΩ pull-ups. Every transaction has a timeout.
- XL9555 at 0x20: set port 0/1 outputs; write only on content change. Outputs are active low (0 = segment on).
- Segment bit order (both ports): 0 f, 1 e, 2 a, 3 g, 4 d, 5 b, 6 c, 7 DP. Port 0 = digit 1 (DP = Hz), port 1 = digit 2 (DP = %).
- Digit masks (active high, invert before writing): 0 0x77, 1 0x60, 2 0x3E, 3 0x7C, 4 0x69, 5 0x5D, 6 0x5F, 7 0x64, 8 0x7F, 9 0x7D.
- No more than 14 segments lit at once (25 mA budget) while ANC_EN is high. With ANC_EN low, all 16 may be lit (e.g. the "88." lamp test at power-up).
- Content: function number 01–99 (Hz DP lit while the output runs); fault code when active; "--" with no board; "PC" in live pixel mode; for 1.5 s after a change, "b0"–"b9"/"bF" (brightness) or "on"/"oF" (ANC).
- Bus error: 9 SCL pulses + STOP, re-initialise. Repeated failure → F4; tree and USB keep running.

### 4.7 I²C board side (ANC pins 5/7, via U6)
- Same I²C1 peripheral; active only while ANC_EN is high. Addresses 0x20–0x21 are reserved for the host.
- Timeouts and stuck-bus recovery as §4.6. Repeated failure → F6.
- U6 EN is shared with ANC_EN, so there is no separate buffer disable. On F6, stop board-side transactions; if the host bus is held stuck, drive ANC_EN low.

### 4.8 AUX1–4 (GP3, GP2, GP4, GP29)
- Inputs with pull-downs whenever ANC_EN is low or before the profile is configured.

| Profile | AUX1 | AUX2 | AUX3 | AUX4 |
|---|---|---|---|---|
| P1 | loopback in (optional) | in | in | in |
| P2 | UART RX (PIO) | board I/O | board I/O | board I/O |
| P3 | I/O / PWM | I/O / PWM | I/O / PWM | I/O / PWM / ADC3 |
| P4 | MOSI | SCK | MISO | CS_n (active low) |

- P2 uses PIO for both directions: the RP2040 UART0 default RX pin is GP1 (ANC_EN), so the hardware UART shall not be used.
- P2: send `PING` 500 ms after enable; no `PONG <type> <ver>` within 1 s → F5. Lines ≤ 64 chars, LF terminated.
- P4: SPI0 mode 0, ≤ 4 MHz.

### 4.9 USB
- Two CDC ports, configured in `boot.py` (micropython-lib `usb-device-cdc`): CDC#1 REPL, CDC#2 command/status.
- CDC#2: ASCII lines, LF-terminated responses; non-blocking (the animation loop never waits on USB). Must work from WebSerial.

| Command | Action |
|---|---|
| `FN n` | Select function |
| `BRI n` | Ancillary brightness 0–100 |
| `ANC ON` / `ANC OFF` | Enable / disable ancillary (ON clears latched F1) |
| `STAT?` | Function, brightness, ANC state, board ID, est. current, faults, uptime |
| `VER?` | Firmware version |
| `PIX i r g b` / `PIX ALL r g b` / `PIX CLR` / `PIX OFF` | Live pixel mode (P1); `PIX OFF` returns to the function |
| `ANC PROFILE n` | Select profile (DEV board only) |
| `ANC TX <text>` | Send line to board (P2); board lines reported as `ANC RX <text>` |
| `ANC I2C SCAN` | Scan the board-side bus (F6 on failure) |
| `FNS?` / `HELP?` | List functions / commands |

- Unrecognised or invalid commands: error response, no state change. Faults are reported asynchronously.

### 4.10 Flash
- Persist last function and brightness; rate-limit writes (e.g. ≥ 10 s after the last change).

## 5. Board definition table (FW-04)

Keyed by ID code. Each entry: profile, LED count, colour order, max current per LED at full white, pixel geometry, function list.

Tree v1 (ID1): P1, 38 pixels, GRB, WS2812B-MINI-V3J (per-LED current TBC from datasheet). Pixel map as system spec TREE-02; star = pixels 16 and 26, normally driven together.

## 6. Faults

| Code | Cause | Action |
|---|---|---|
| F1 | ANC_FAULT_n low while enabled | ANC_EN low; 3 retries at 2 s; then latched |
| F3 | ID invalid, unknown or changed | All off until a valid ID is re-read |
| F4 | Display I²C failure | Recover and retry; other functions continue |
| F5 | P2 handshake failure | Report; no board traffic until `ANC ON` |
| F6 | Board-side I²C failure | Stop board I²C (§4.7) |

All faults are shown on the display and reported on CDC#2. A watchdog resets the controller if the main loop stalls; ANC_EN defaults low after reset.

## 7. Open items
1. WS2812B-MINI-V3J full-white current for the power estimate.
2. Tree lighting function list (TREE-04).

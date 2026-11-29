# S100 Controller – Firmware Specification (draft v0.2)

Target: LO-002 S100-Mini controller, Seeed XIAO RP2040.
Requirement sources: `doc/s100-tree-system-spec.md` (v0.21) and `doc/anc-interface-spec.md` (ANC-IF rev 1.9). Where this document and those differ, those take precedence.

## 1. Platform and structure

| Folder | Contents |
|---|---|
| `embedded/` | MicroPython build and board files for the rp2 port, if required |
| `application/` | The application (MicroPython), HAL implementations and tests |
| `simulator/` | Interactive web simulator (SW-08) |
| `lib/` | Third-party and shared MicroPython packages, as git submodules (SW-09) |
| `plc/` | IEC 61131-3 sources for PLC mode: the process image types `s100_io.st` (§7.6) |

- **SW-01** Runtime: the official MicroPython **rp2 port** (RP2040), **v1.29.0**. No custom C modules. The unix and webassembly builds used for simulation shall be the same version.
- **SW-02** The application shall be written in MicroPython and kept in `application/`. It is deployed to the board filesystem (`boot.py`, `main.py`, modules) with **mpremote**, MicroPython's command-line tool, as source or precompiled to `.mpy` by **mpy-cross**, the MicroPython cross compiler (`tools/build_mpy.py`). Both are pinned to the board's MicroPython version in `requirements.txt`. Every mpremote command uses `resume`, because a soft reset removes CDC#2 and drops the USB port. The PLC program `plcapp.iplc` is transferred the same way (PLC-01).
- **SW-03** The application shall be developable and testable **without hardware**:
  - Only a hardware abstraction layer (HAL) may import `machine`, `rp2`, `neopixel` or `usb.device`.
  - All HAL implementations share one interface: `hal_rp2` (target), `hal_sim` (PC, for tests) and `hal_web` (browser, SW-08).
  - Application modules receive HAL objects at start-up. They never import a HAL directly.
- **SW-04** HAL interface: digital pins (ANC_EN, ANC_FAULT_n, AUX1–4), ADC channels (ID, buttons, AUX4), the I²C bus, the pixel output (PIO), the UART/SPI for P2/P4, the CDC#2 stream, the clock (ms ticks), the watchdog, the reset cause (PLC-07b) and the settings store.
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
- **SW-09** Libraries in `lib/` are git submodules. Only their package folders are deployed to the board's `/lib` (or frozen into the firmware): `lib/mp_ironplc_vm/module/ironplc` → `/lib/ironplc` (§7). Tests, `run_sim.py` and the web simulator add the same package folders to their import path.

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
4. Valid ID: drive ANC_EN high, hold DATA low ≥ 10 ms, configure AUX per profile, start the selected function, or PLC mode if it is saved (PLC-07a).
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

| Action | Function mode | PLC mode (§7) |
|---|---|---|
| BTN1 short | Next function | Passed to the program (§7.4) |
| BTN2 short | Previous function | Passed to the program |
| Both short | – | Passed to the program |
| BTN1 long (≥ 1 s) | **Enter PLC mode** | **Exit PLC mode** |
| BTN2 long (≥ 1 s) | Brightness step | Brightness step (used while the program's BRI is −1) |
| Both long (≥ 1 s) | ANC on/off | ANC on/off (`user_on`, §7.5) |
| Any press | Clears latched F1 and F7 (that press has no other effect) | Clears latched F1 (that press is not passed to the program) |

- In PLC mode short presses go to the program and long presses stay with the firmware. The program never sees a long press. A short press is only known on release (§4.5), so the program sees nothing while a button is held.

- "Both" held > 30 s: ignore buttons until released (FLT-04).

### 4.6 I²C1 host bus (GP6/GP7) – display
- 100 or 400 kHz; ext. 4.7 kΩ pull-ups. Every transaction has a timeout.
- XL9555 at 0x20: set port 0/1 outputs; write only on content change. Outputs are active low (0 = segment on).
- Segment bit order (both ports): 0 f, 1 e, 2 a, 3 g, 4 d, 5 b, 6 c, 7 DP. Port 0 = digit 1 (DP = Hz), port 1 = digit 2 (DP = %).
- Digit masks (active high, invert before writing): 0 0x77, 1 0x60, 2 0x3E, 3 0x7C, 4 0x69, 5 0x5D, 6 0x5F, 7 0x64, 8 0x7F, 9 0x7D.
- No more than 14 segments lit at once (25 mA budget) while ANC_EN is high. With ANC_EN low, all 16 may be lit (e.g. the "88." lamp test at power-up).
- Content: function number 01–99 (Hz DP lit while the output runs); fault code when active; "--" with no board; "PC" in live pixel mode; "PL" in PLC mode unless the program drives the display (§7.5); for 1.5 s after a change, "b0"–"b9"/"bF" (brightness), "on"/"oF" (ANC), "nP" (no PLC program) or "Ld" (leaving PLC mode).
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
| `PLC ON` / `PLC OFF` | Enter / exit PLC mode (§7.2) |
| `PLC?` | PLC state, program size, scan count, last scan time (µs), last error |
| `PLC IN i v` | Write USB input `i` (0–7), which is `proc_in[24+i]` |
| `PLC OUT?` | Read the USB outputs `proc_out[56..63]` |
| `PLC PEEK name` / `PLC POKE name v` | Read / write a program variable by name (needs the container's debug section) |

- Unrecognised or invalid commands: error response, no state change. Faults are reported asynchronously.

### 4.10 Flash
- Persist last function and brightness; rate-limit writes (e.g. ≥ 10 s after the last change).
- Persist the PLC mode flag `plc` in the same settings record. It is written immediately, not rate-limited (PLC-07).

## 5. Board definition table (FW-04)

Keyed by ID code. Each entry: profile, LED count, colour order, max current per LED at full white, pixel geometry, function list.

Tree v1 (ID1): P1, 38 pixels, GRB, WS2812B-MINI-V3J (per-LED current TBC from datasheet). Pixel map as system spec TREE-02; star = pixels 16 and 26, normally driven together.

## 6. Faults

| Code | Cause | Action |
|---|---|---|
| F1 | ANC_FAULT_n low while enabled | ANC_EN low; 3 retries at 2 s; then latched |
| F3 | ID invalid, unknown or changed | All off until a valid ID is re-read. Does not stop PLC mode (PLC-06) |
| F4 | Display I²C failure | Recover and retry; other functions continue |
| F5 | P2 handshake failure | Report; no board traffic until `ANC ON` |
| F6 | Board-side I²C failure | Stop board I²C (§4.7) |
| F7 | PLC program failed to load, trapped, or overran (§7.7) | Leave PLC mode; cleared by a button press or `PLC ON` |

All faults are shown on the display and reported on CDC#2. A watchdog resets the controller if the main loop stalls; ANC_EN defaults low after reset.

## 7. PLC mode

PLC mode runs a user program, compiled by IronPLC to a `.iplc` container, in place of the built-in lighting functions. The VM is the `ironplc` package from `lib/mp_ironplc_vm` (SW-09).

### 7.1 Program
- **PLC-01** The program is the file `/plcapp.iplc` on the board filesystem, copied with `mpremote resume cp plcapp.iplc :`. In the simulators it is `application/plcapp.iplc`.
- **PLC-02** The file is read and loaded (`ironplc.Runtime(bytes)`) each time the mode is entered, so a new program takes effect on the next entry. The runtime and its buffer are released (`gc.collect()`) on exit.
- **PLC-02a** Copying a new file does not change the running program; the VM holds its own copy in RAM. `PLC ON` while PLC mode runs reloads the file:
  - The running program stops as PLC-06 describes, but `plc` stays set, "Ld" is not shown and `PLC OFF` is not reported.
  - The file is then loaded as PLC-05 describes. A good file gives "PL" and `PLC RUN <bytes>`. A missing file gives "nP" and `PLC NONE`, and a load error gives F7. In both cases the controller is left in function mode with `plc` cleared.
  - On the target, an mpremote copy interrupts `main.py` (it enters the raw REPL with Ctrl-C), so the copy itself stops the program. The watchdog then restarts the controller, and PLC mode resumes with the new file (PLC-07c).
- **PLC-03** The program must fit the VM's limits: one task, ≤ 16 KiB of code and constants, and no floats, 64-bit types or strings.

### 7.2 Entering and leaving
- **PLC-04** Enter: BTN1 long (≥ 1 s) in function mode, `PLC ON`, or at power-up when saved (PLC-07a). BTN1 long and `PLC ON` are not available during the boot sequence. They are available with no board fitted, an invalid ID, or F3 active; the program then sees an error value in BOARD (§7.4).
- **PLC-05** On entry:
  - If `/plcapp.iplc` is missing, show "nP" for 1.5 s and stay in function mode. Report `PLC NONE` on CDC#2.
  - If loading raises `ContainerError` or `UnsupportedError`, stay in function mode and raise F7.
  - Otherwise show "PL" for 1.5 s, read the inputs, run the first scan and report `PLC RUN <bytes>`.
- **PLC-06** Exit: BTN1 long (≥ 1 s, the same gesture as entry), `PLC OFF`, or F7. F3 does not exit the mode: the ancillary side goes off as §4.4 requires, and the program keeps running with BOARD showing the error value. On exit:
  - Pixels go dark for one frame, then the saved function resumes.
  - AUX1–4 return to the profile defaults (§4.8).
  - The program's ANC request is dropped (§7.5), so `user_on` alone decides ANC_EN again.
  - The display shows "Ld" for 1.5 s, and CDC#2 reports `PLC OFF <reason>`.
- **PLC-07** The mode is saved to flash as `plc` (§4.10), and the controller resumes in it after a power cycle:
  - **Set:** after a successful entry (PLC-05), once the first scan has completed without error.
  - **Cleared:** on a user exit (BTN1 long or `PLC OFF`), and on F7.
  - **Written immediately:** these writes skip the 10 s settings delay, because they only happen on a user action or a fault.
- **PLC-07a** At power-up, with `plc` saved, the controller enters PLC mode at the end of step 4 of the power-up sequence (§3), exactly as PLC-05 describes, whatever the ID read. With no board or an invalid ID, the display shows "--" or "F3" as §3 requires, ANC_EN stays low, and the program starts with BOARD = −1 or −2. A missing program gives "nP", and a load error gives F7; both clear `plc`.
- **PLC-07b** Reset-loop guard: if the reset cause was the watchdog (`machine.reset_cause() == WDT_RESET`), the controller does not resume PLC mode. It clears `plc`, raises F7 and reports `PLC OFF watchdog`. A program that hangs the loop therefore costs one reset, not a loop of them.
- **PLC-07c** User interrupts: the rp2 watchdog cannot be stopped, so stopping `main.py` (Ctrl-C, or any mpremote command) always ends in a watchdog reset. On `KeyboardInterrupt`, `main.py` therefore calls `Hal.user_stop()`, which:
  - sets the watchdog to its 8.3 s maximum, so the REPL or an mpremote copy has 8.3 s before the restart;
  - writes the marker file `/user_stop`.

  At start-up the HAL reads and removes the marker. A watchdog reset with the marker present is reported as `RESET_USER`, which PLC-07b accepts, so PLC mode resumes as it does after a power cycle.

### 7.3 Scan cycle
- **PLC-08** One scan every `PLC_SCAN_MS` (default 20 ms, matching FRAME_MS), driven from `App.tick()`:
  1. copy the board inputs into `proc_in` (§7.4)
  2. `rt.step(now_us)`, with `now_us` taken from the HAL clock (ms × 1000)
  3. read `proc_out` and apply it to the board outputs (§7.5).
- **PLC-09** If a scan is late it is not run twice to catch up. The next scan is due `PLC_SCAN_MS` after the late one started.
- **PLC-10** Firmware protections override anything the program asks for:
  - the 300 mA pixel limit (§4.3)
  - the display segment limit (§4.6)
  - F1 retry and latch, and the ANC_EN rules (§4.1)
  - the ID check (§4.4)
  - the watchdog.

  Program outputs are requests, never direct pin writes.
- **PLC-11** CDC#2 stays live, and `PIX` commands are refused with `ERR PLC mode`. `FN` and `BRI` are accepted and saved, and take effect on exit.

### 7.4 Process image – inputs (`proc_in`)
The program declares `proc_in` and `proc_out` either with the structured types in §7.6 (recommended) or as a plain array, `ARRAY [0..n] OF DINT`, indexed by slot. Each array element or struct field is one 8-byte slot (VM convention, little-endian). The host fills only the slots the program declares, so a shorter image simply sees fewer signals.

| Slot | Field | Type | Value |
|---|---|---|---|
| 0 | BTN1_SHORT | BOOL | TRUE for exactly one scan after a BTN1 short press |
| 1 | BTN2_SHORT | BOOL | TRUE for one scan after a BTN2 short press |
| 2 | BOTH_SHORT | BOOL | TRUE for one scan after a both-buttons short press (slots 0 and 1 stay FALSE) |
| 3 | ANC_ON | BOOL | TRUE while ANC_EN is high (the board is powered) |
| 4 | BOARD | SINT | ID code: 1–4 ID1–ID4, 9 DEV. Error values: −1 no board (NONE), −2 INVALID, unknown, or changed (F3 active). Any value ≤ 0 means no usable board, and ANC_EN stays low |
| 5 | PROFILE | USINT | Active profile 1–4, 0 if none |
| 6 | FAULTS | WORD | Bit (n − 1) set while Fn is active (bit 0 = F1 … bit 6 = F7) |
| 7 | ANC_MA | UINT | Estimated ancillary current, mA (last frame) |
| 8–11 | AUX1–AUX4 | BOOL | Pin level (read in every profile) |
| 12 | AUX4_MV | UINT | AUX4 analogue, mV (0–3300), averaged over 8 samples |
| 13–15 | – | DINT | Reserved, read as 0 |
| 16 | UPTIME_S | UDINT | Seconds since reset |
| 17 | SCAN | UDINT | Scan counter since entry, wraps at 2³² |
| 18 | FN | USINT | Saved function number |
| 19 | BRI | USINT | Saved brightness 0–100 |
| 20–23 | – | DINT | Reserved, read as 0 |
| 24–31 | USB_IN[0..7] | DINT | Written by `PLC IN i v`; they keep their value until changed, and reset to 0 on entry |

A short press is delivered in the first scan after its release. Two releases are at least 60 ms apart (a 30 ms debounce on press and again on release), so normally there is at most one per scan. If scans run late, waiting presses are queued and delivered one per scan, so none is lost. Use the pulses directly as edges (e.g. `IF proc_in.BTN1_SHORT THEN mode := mode + 1; END_IF;`); no R_TRIG is needed.

Timing in the program uses IEC timers (TON, TOF, TP), which run from the scan time `now_us`. No clock slot is needed.

### 7.5 Process image – outputs (`proc_out`)

| Slot | Field | Type | Effect |
|---|---|---|---|
| 0 | ANC_REQ | BOOL | TRUE = request ANC_EN. Effective ANC_EN = ANC_REQ AND `user_on` AND the §4.1 rules |
| 1 | DSP_MODE | USINT | 0 = firmware shows "PL" (Hz DP lit while running); 1 = number from DSP_NUM; 2 = raw segments from DSP_SEG |
| 2 | DSP_NUM | USINT | Mode 1: number 0–99, shown as two digits; above 99 shows "--" |
| 3 | BRI | USINT | Pixel brightness 1–100; 0 = use the saved brightness |
| 4–7 | AUX1–AUX4 | USINT | 0 = input with pull-down (default), 1 = drive low, 2 = drive high. **P3 profile only**; ignored otherwise |
| 8 | DATA | UINT | P3 only: duty 0–1000 ‰ (0 = low, 1000 = high) |
| 9 | DATA_HZ | UINT | P3 only: PWM frequency 100–20 000 Hz; 0 = digital (DATA > 0 = high) |
| 10 | DSP_SEG | WORD | Mode 2: bits 0–7 = digit 1 and bits 8–15 = digit 2, in the §4.6 bit order, active high |
| 11–15 | – | DINT | Reserved, ignored |
| 16–53 | PIX[1..38] | DWORD | P1 only: pixel *k* is slot 15 + *k*, value 16#00RRGGBB (bits 24–31 ignored). Pixels beyond the board's LED count are ignored. Star = PIX[16] and PIX[26] (TREE-02) |
| 54–55 | – | DINT | Reserved, ignored |
| 56–63 | USB_OUT[0..7] | DINT | Read by `PLC OUT?`; no hardware effect |

- Zero is the safe default for every output. A program that never writes `proc_out` gets ANC off, display "PL", saved brightness, AUX as inputs and pixels dark.
- Pixels are sent as a frame each scan, through the same power limiter and GRB conversion as the built-in functions.

### 7.6 Structured types

Programs should declare the images with these types. Field order is the slot order, and the reserved fields hold the slot numbers in place, so do not remove or reorder fields. A program may truncate the end of a type (e.g. omit `USB_OUT`) to shrink its image. The same types are in [`plc/s100_io.st`](plc/s100_io.st) for inclusion in user projects.

```iecst
TYPE
  S100_IN : STRUCT
    BTN1_SHORT : BOOL;                      (* slot 0  *)
    BTN2_SHORT : BOOL;                      (* slot 1  *)
    BOTH_SHORT : BOOL;                      (* slot 2  *)
    ANC_ON     : BOOL;                      (* slot 3  *)
    BOARD      : SINT;                      (* slot 4: 1..4 ID1..ID4, 9 DEV, -1 none, -2 invalid *)
    PROFILE    : USINT;                     (* slot 5  *)
    FAULTS     : WORD;                      (* slot 6: bit n-1 = Fn *)
    ANC_MA     : UINT;                      (* slot 7  *)
    AUX1       : BOOL;                      (* slot 8  *)
    AUX2       : BOOL;                      (* slot 9  *)
    AUX3       : BOOL;                      (* slot 10 *)
    AUX4       : BOOL;                      (* slot 11 *)
    AUX4_MV    : UINT;                      (* slot 12 *)
    RES13      : DINT;                      (* slots 13..15 reserved *)
    RES14      : DINT;
    RES15      : DINT;
    UPTIME_S   : UDINT;                     (* slot 16 *)
    SCAN       : UDINT;                     (* slot 17 *)
    FN         : USINT;                     (* slot 18 *)
    BRI        : USINT;                     (* slot 19 *)
    RES20      : DINT;                      (* slots 20..23 reserved *)
    RES21      : DINT;
    RES22      : DINT;
    RES23      : DINT;
    USB_IN     : ARRAY [0..7] OF DINT;      (* slots 24..31 *)
  END_STRUCT;

  S100_OUT : STRUCT
    ANC_REQ    : BOOL;                      (* slot 0  *)
    DSP_MODE   : USINT;                     (* slot 1: 0 "PL", 1 number, 2 segments *)
    DSP_NUM    : USINT;                     (* slot 2  *)
    BRI        : USINT;                     (* slot 3: 0 = saved brightness *)
    AUX1       : USINT;                     (* slot 4: 0 input, 1 low, 2 high (P3) *)
    AUX2       : USINT;                     (* slot 5  *)
    AUX3       : USINT;                     (* slot 6  *)
    AUX4       : USINT;                     (* slot 7  *)
    DATA       : UINT;                      (* slot 8: duty, per mille (P3) *)
    DATA_HZ    : UINT;                      (* slot 9: 0 = digital (P3) *)
    DSP_SEG    : WORD;                      (* slot 10 *)
    RES11      : DINT;                      (* slots 11..15 reserved *)
    RES12      : DINT;
    RES13      : DINT;
    RES14      : DINT;
    RES15      : DINT;
    PIX        : ARRAY [1..38] OF DWORD;    (* slots 16..53: 16#00RRGGBB *)
    RES54      : DINT;                      (* slots 54..55 reserved *)
    RES55      : DINT;
    USB_OUT    : ARRAY [0..7] OF DINT;      (* slots 56..63 *)
  END_STRUCT;
END_TYPE
```

Example program:

```iecst
PROGRAM main
  VAR
    proc_in  : S100_IN;
    proc_out : S100_OUT;
    blink    : TON;
    lit      : BOOL;
  END_VAR

  blink(IN := NOT blink.Q, PT := T#500ms);
  IF blink.Q THEN lit := NOT lit; END_IF;
  IF proc_in.BTN1_SHORT THEN proc_out.ANC_REQ := NOT proc_out.ANC_REQ; END_IF;

  IF lit THEN
    proc_out.PIX[16] := DWORD#16#FFC000;               (* star, front: warm yellow *)
  ELSE
    proc_out.PIX[16] := DWORD#0;
  END_IF;
  proc_out.PIX[26] := proc_out.PIX[16];                (* star, back *)
  proc_out.DSP_MODE := 1;
  proc_out.DSP_NUM := UINT_TO_USINT(proc_in.ANC_MA / 10);
END_PROGRAM
```

Slot encoding (host side):
- **Writing `proc_in`:** the host writes each value as a 64-bit little-endian two's-complement integer: BOOL as 0/1, signed types sign-extended.
- **Reading `proc_out`:** the host masks each slot to its field's width (8, 16 or 32 bits) and sign-extends signed types. Values outside a field's range are then clamped or ignored as PLC-14 describes.

### 7.7 Errors
- **PLC-12** A `Trap` from `step()` → leave PLC mode and raise F7. CDC#2 reports `PLC TRAP <V-code>`.
- **PLC-13** The VM has no instruction budget. A program that loops without returning stalls `App.tick()`, and the watchdog resets the controller (ANC_EN low, then function mode with F7 on restart, PLC-07b). A scan longer than 5 × `PLC_SCAN_MS` is reported as `PLC SLOW <µs>`; three in a row → leave PLC mode and raise F7.
- **PLC-14** A `proc_out` value outside its range is clamped (BRI, DATA, DATA_HZ, pixel channels) or ignored (AUX, DSP_MODE). It does not raise an error.

## 8. Open items
1. WS2812B-MINI-V3J full-white current for the power estimate.
2. Tree lighting function list (TREE-04).
3. PLC scan time of the pure-Python VM on the RP2040: measure it, and decide whether `ironplc` must be frozen (`embedded/manifest.py`) or shipped as `.mpy` to fit the heap and the 20 ms scan.
4. PLC mode: whether to also offer P2 (`ANC TX`/`RX` as a byte stream) and P4 (SPI) to the program.
5. STRUCT process images are allowed by the VM spec but not yet covered by its tests. The VM works out the image size from the array descriptors the bytecode uses, so a struct may come out the wrong size or be missing. Arrays nested in a struct (`PIX`, `USB_IN`, `USB_OUT`) may not take one slot per element. Add a `mp_ironplc_vm` test that compiles §7.6 and checks `image_size` = 256 / 512 bytes and the `PIX[1]` offset = 128.
6. Uploads and the watchdog (PLC-07c). At bring-up, confirm that a `KeyboardInterrupt` reaches `main.py` when mpremote connects, that `machine.WDT` can be re-created with a longer timeout, and what `machine.reset_cause()` returns after `mpremote reset`. A copy or REPL session longer than 8.3 s is still cut short by the restart, so a large application upload may need splitting into smaller commands, or a `main.py` bypass. (mpremote's own soft reset is no fix: it removes CDC#2 and drops the port, so every command uses `resume`.)

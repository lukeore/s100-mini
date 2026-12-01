# ANC – Ancillary Board Interface Specification

| Item | Value |
|---|---|
| Document | ANC-IF |
| Revision | 1.9 draft |
| Status | DRAFT for review |
| Applies to | S100 Tree controller (host) and all ancillary boards (plug-in PCBs) |
| Related | `doc/s100-tree-system-spec.md` (host system specification) |

## 1. Purpose

This document defines the electrical, mechanical and protocol interface between the **host** and any **ancillary board**. Anyone designing a new ancillary board should be able to work from this document alone.
- **Host:** the S100 drive-model controller (XIAO RP2040 carrier).
- **Ancillary board:** e.g. the LED Christmas tree.

Keywords: **shall** = mandatory, **should** = recommended, **may** = optional.

## 2. Overview

The interface provides:
- a current-limited, switched **5 V supply** (ANC_5V), and a switched **3.3 V logic supply** derived from it (ANC_3V3)
- one **5 V output signal** from the host (DATA)
- an **I²C bus** (3.3 V), buffered and isolated by the host
- four **3.3 V general-purpose signals** (AUX1–AUX4), which can also be used as SPI
- a passive **board identification** line (ID).

The host reads the ID and selects an **interface profile** (§7) that defines how DATA and AUX1–4 are used. The I²C bus is available in every profile.

```
          HOST (controller)                                ANCILLARY BOARD
 VBUS ─► current-limit switch ─┬─► ANC_5V ════════════════► 5 V loads
                               └─► LDO ─► ANC_3V3 ═════════► 3.3 V logic (≤ 100 mA)
 GPIO ─► 5 V buffer (OE = EN) ───► DATA ══════════════════► 5 V-tolerant input
 I²C1 ─► I²C buffer (EN = EN) ───► SDA / SCL ═════════════► 3.3 V I²C devices
 GPIO ×4 ─────── 1 kΩ each ──────► AUX1–AUX4 ◄════════════► 3.3 V I/O / SPI
 3V3 ─ 10 kΩ ─┬─ ADC ◄──────────── ID ════════════════════── R_ID ─ GND
 GND ═════════════════════════════ GND (×5) ══════════════ GND
```

Design principle: **every board-facing supply and signal is dead whenever ANC_5V is off.** An unpowered board is never back-powered through its I/O.

## 3. Connector and mechanical

- **IF-M01** Connector: one 2×8 way (16-pin), **2.0 mm pitch**, right-angle unshrouded pin header on the **host side** (HCTL PZ200-2-08-W, LCSC C2906014), with the mating 2×8 receptacle on the **ancillary side**. Exact part numbers and stacking height are to be confirmed (open item 1).
- **IF-M02** Pin numbering shall follow the IDC convention: odd pins in one row, even pins in the other, with pin 1 marked on both PCBs' silkscreen.
- **IF-M03** The connector is unshrouded and has no key. Orientation shall be set by the mechanics (enclosure, baseplate slots), so reverse insertion is not possible in the assembled product.
- **IF-M04** The ancillary board shall be mechanically supported by its own means. The connector shall not be the only mechanical support.
- **IF-M01a** An ancillary board may instead carry the **same header as the host** (PZ200-2-08-W, C2906014) and plug into a passive **baseplate** that carries two mating receptacles, one for the host and one for the board. The baseplate wires the receptacles together by function and adds no components. The tree (ID1) uses this arrangement.
- **IF-M05** Interconnect length between host and ancillary board shall be ≤ 150 mm.

## 4. Pinout

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | AUX3 | 2 | AUX2 |
| 3 | AUX4 | 4 | AUX1 |
| 5 | I2C_SCL | 6 | GND |
| 7 | I2C_SDA | 8 | GND |
| 9 | ID | 10 | GND |
| 11 | DATA | 12 | GND |
| 13 | ANC_3V3 | 14 | GND |
| 15 | ANC_5V | 16 | ANC_5V |

Rationale (rev 1.7): the supplies sit together at the pin 13–16 end, next to the host's power circuit, and each of SCL, SDA, ID and DATA has a GND pin beside it in the other row. On a ribbon cable every one of those signals is next to a ground conductor.

| Signal | Dir. (host view) | Level | Description |
|---|---|---|---|
| ANC_5V | out | 5 V | Switched, current-limited main supply |
| ANC_3V3 | out | 3.3 V | Switched logic supply, derived from ANC_5V |
| GND | – | 0 V | Five pins (6, 8, 10, 12, 14); one beside each of SCL, SDA, ID and DATA, and one beside ANC_3V3 |
| DATA | out | 5 V CMOS | Host → board signal; use defined by profile |
| ID | in | analogue | Board identification resistor |
| I2C_SDA / I2C_SCL | bidir | 3.3 V open-drain | Buffered I²C bus |
| AUX1–AUX4 | bidir | 3.3 V CMOS | General purpose / SPI; use defined by profile |

- **IF-P01** The ancillary board shall connect both ANC_5V pins together and all five GND pins together.
- **IF-P02** The ancillary board shall not connect ID to anything except its ID resistor (§6).
- **IF-P03** Unused AUX, I²C and ANC_3V3 pins shall be left unconnected on the ancillary board.

## 5. Electrical

### 5.1 Power – ANC_5V and ANC_3V3

| Parameter | Min | Typ | Max | Unit | Note |
|---|---|---|---|---|---|
| ANC_5V voltage | 4.40 | 5.0 | 5.25 | V | Not monitored by the host; boards should keep working down to 4.0 V |
| ANC_3V3 voltage | 3.20 | 3.3 | 3.40 | V | Host LDO fed from ANC_5V |
| ANC_3V3 current | – | – | 100 | mA | Counts within the ANC total below |
| **ANC total current** (ANC_5V + ANC_3V3) | – | – | 300 | mA | Continuous |
| Host current-limit trip (at ANC_5V source) | 330 | ~370 | 420 | mA | Hardware limit; constant-current, then FAULT |
| Board capacitance on ANC_5V | – | – | 100 | µF | |
| Board capacitance on ANC_3V3 | – | – | 10 | µF | |

- **IF-E01** The ancillary board shall draw ≤ 300 mA continuous in total (ANC_5V plus ANC_3V3). Boards whose worst-case load could exceed this shall rely on a host profile limit (§7.1).
- **IF-E02** The ancillary board shall tolerate both supplies being switched off at any time without damage.
- **IF-E03** The ancillary board shall be powered **only** from ANC_5V and/or ANC_3V3. It shall have no other power source.
- **IF-E04** Boards needing more than 100 mA at 3.3 V shall generate it from ANC_5V on the board.
- **IF-E05** ANC_3V3 rises with ANC_5V. Boards shall not depend on any sequence between the two rails.

### 5.2 DATA (pin 11) – host output

| Parameter | Min | Max | Unit | Note |
|---|---|---|---|---|
| VOH at connector (board load ≤ 1 mA, ANC_5V = 5.0 V) | 4.0 | – | V | AHCT buffer, after the 220 Ω and the 10 kΩ pull-down; scales with ANC_5V |
| VOL at connector | – | 0.4 | V | |
| Source resistance | 220 Ω series | | | Source termination; limits a DATA short to ~20 mA |
| Host pull-down | 10 kΩ to GND | | | |
| Signal rate | – | 1 | MHz | |

- **IF-E10** The board's DATA input shall be 5 V tolerant, with VIH ≤ 3.5 V and VIL ≥ 1.0 V. A board using 3.3 V-only logic shall translate the level down on the board.
- **IF-E11** The board shall not load DATA by more than 1 mA, and shall not fit a pull-up on DATA. A resistive divider for 3.3 V down-translation is permitted if its total resistance is ≥ 10 kΩ. Board input capacitance should be ≤ 50 pF.
- **IF-E12** Host guarantee: DATA is high-impedance (held low by the pull-down) whenever ANC_5V is off.
- **IF-E13** Host guarantee: after ANC_5V is enabled, DATA is held low for ≥ 10 ms before any activity.

### 5.3 I²C bus (pins 7 SDA, 5 SCL)

| Parameter | Value |
|---|---|
| Logic level | 3.3 V, open-drain |
| Speed | Standard (100 kHz) and Fast mode (400 kHz) |
| Host pull-ups (board side of buffer) | 4.7 kΩ to ANC_3V3 |
| Board capacitance per line | ≤ 100 pF (including connector and traces) |

- **IF-E20** The host shall connect the board-side bus through an **I²C bus buffer with enable**, enabled only while ANC_5V is on. A part with an isolating, powered-off high-impedance board side is required (e.g. TCA9517 / PCA9517 family; to be confirmed).
  - This means a faulty or unpowered board cannot load or lock the host's own display bus.
- **IF-E21** The board-side pull-ups are fitted on the host, to ANC_3V3. Ancillary boards should not fit I²C pull-ups. If they do, the combined pull-up shall be ≥ 2.2 kΩ, to ANC_3V3 only.
- **IF-E22** Ancillary boards shall not pull I²C lines above 3.6 V and shall not use 5 V I²C.
- **IF-E23** **Reserved addresses:** 0x20–0x21 (host display and future host use), plus the standard I²C reserved ranges (0x00–0x07, 0x78–0x7F). Ancillary boards shall not use these.
- **IF-E25** The host shall apply transaction timeouts and stuck-bus recovery to the board-side bus. Repeated failure shall disable the board-side buffer, and the host reports fault F6.

### 5.4 AUX1–AUX4 (pins 4, 2, 3, 1) – 3.3 V general purpose

| Parameter | Min | Max | Unit | Note |
|---|---|---|---|---|
| Voltage at pin (from board) | −0.3 | 3.6 | V | **Not 5 V tolerant** |
| Host VIH / VIL | 2.0 | 0.8 | V | |
| Host VOH (at −2 mA) / VOL (at 2 mA) | 2.6 | 0.5 | V | At the host pin, before the 1 kΩ |
| Host series resistance | 1 kΩ | | | Each line |
| Maximum signalling rate | – | 4 | MHz | Limited by the series resistance and cable |

- **IF-E30** The board shall never apply more than 3.6 V to any AUX pin. 5 V signals, such as WS2812 DOUT, shall be divided down.
- **IF-E31** Host guarantee: AUX1–4 are inputs with weak pull-downs whenever ANC_5V is off, and until the active profile configures them.
  - A host built with an RP2350 A2-stepping module may fit **4.7 kΩ pull-downs** on the MCU side of the 1 kΩ resistors (silicon erratum workaround).
  - Boards that drive an AUX line shall therefore be able to source ≥ 0.7 mA at ≥ 2.6 V. Any 3.3 V CMOS output does.
- **IF-E32** If an AUX pin is driven by both sides, the 1 kΩ limits contention to about 3.3 mA. Profiles shall still define a single driver for each AUX pin.
- **IF-E33** Board pull-ups on AUX pins, if any, shall go to ANC_3V3 or to a board rail derived from ANC_5V, never to anything that stays powered when ANC_5V is off.

AUX capability (host RP2040 mapping):

| AUX | XIAO | RP2040 | Digital I/O | PWM | ADC | SPI0 | UART |
|---|---|---|---|---|---|---|---|
| AUX1 | D10 | GP3 | ✓ | ✓ | – | MOSI (TX) | PIO only |
| AUX2 | D8 | GP2 | ✓ | ✓ | – | SCK | PIO only |
| AUX3 | D9 | GP4 | ✓ | ✓ | – | MISO (RX) | UART1 TX |
| AUX4 | D3 | GP29 | ✓ | ✓ | ADC3 | – (used as CS) | PIO only |

### 5.5 ID (pin 9)
- **IF-E40** Host side: 10 kΩ 1 % pull-up to host 3V3, read ratiometrically by a 12-bit ADC (ratio = V_ID / 3V3).
- **IF-E41** Board side: a single 1 % resistor (R_ID) from ID to GND, value from §6. Nothing else on ID. The resistor ID is the only board identification mechanism.

### 5.6 ESD and protection (host responsibilities)
- **IF-E50** The host shall fit ESD protection on every signal pin (DATA, ID, SDA, SCL, AUX1–4) at the connector.
- **IF-E51** No microcontroller pin shall connect directly to the connector. Each signal passes through a buffer (DATA, I²C) or a 1 kΩ series resistor (AUX1–4).

### 5.7 Hot-plug
- **IF-E60** Ancillary boards shall only be connected or disconnected with the host unpowered.
- **IF-E61** The host shall tolerate a hot-plug event without damage. On an ID change while running, it shall switch everything off and report fault F3.

## 6. Board identification

The host decodes the ID ratio into a code. Ratio windows are ±0.04 around nominal.

| Code | R_ID (1 %, E96) | Nominal ratio | Nominal V | Assignment | Profile |
|---|---|---|---|---|---|
| NONE | open | 1.00 | 3.30 | No board fitted | – |
| ID1 | 1.10 kΩ | 0.099 | 0.33 | **Tree v1** (38 × WS2812B-Mini, 21 front and 17 back; star = pixels 16 and 26) | P1 |
| ID2 | 2.49 kΩ | 0.199 | 0.66 | Reserved | – |
| ID3 | 4.32 kΩ | 0.302 | 1.00 | Reserved | – |
| ID4 | 6.65 kΩ | 0.399 | 1.32 | Reserved | – |
| ID5 | 10.0 kΩ | 0.500 | 1.65 | Reserved | – |
| ID6 | 15.0 kΩ | 0.600 | 1.98 | Reserved | – |
| ID7 | 23.2 kΩ | 0.699 | 2.31 | Reserved | – |
| ID8 | 40.2 kΩ | 0.801 | 2.64 | Reserved | – |
| DEV | 90.9 kΩ | 0.901 | 2.97 | Development board – profile set by host command | any |
| INVALID | short | < 0.05 | – | Fault | – |

- **IF-I01** Ratios between windows shall be treated as INVALID. The host shall not enable the interface for INVALID or unknown codes, except DEV.
- **IF-I02** New board types shall be allocated a reserved code by the interface owner, with a new revision of this document.
- **IF-I03** The host shall read ID at power-up and before every enable.

## 7. Interface profiles

The profile defines how DATA and AUX1–4 are used. The I²C bus (§5.3) is available in **all** profiles. The host selects the profile from the ID code; for a DEV board it is set by host command (`ANC PROFILE n`).

### 7.1 P1 – Addressable LED
- **DATA:** WS2812-compatible stream, 800 kHz, GRB order unless the board definition states otherwise.
- **AUX1:** optional chain-integrity loopback of the last LED's DOUT, divided to ≤ 3.3 V.
- **AUX2–4:** unused (inputs).
- **IF-P1-01** The board definition (held in host firmware, keyed by ID) shall state:
  - LED count
  - order and geometry
  - colour order
  - maximum current per LED at full white.
- **IF-P1-02** The host shall limit the total estimated ANC current to ≤ 300 mA.
- **IF-P1-03** A minimal P1 board needs only ANC_5V, GND, DATA and ID. All other pins may be left unconnected (IF-P03).

### 7.2 P2 – Serial (board with its own MCU)
- **DATA:** UART host TX → board RX, 5 V levels, 115200 8N1 (default).
- **AUX1:** UART board TX → host RX, 3.3 V levels.
- **AUX2–4:** board-defined digital I/O (e.g. an interrupt line or board reset), declared in the board's document.
- **IF-P2-01** Framing: ASCII lines, ≤ 64 characters, terminated by LF.
- **IF-P2-02** Handshake: the board shall accept `PING` within 500 ms of power-on and reply `PONG <board-type> <fw-version>`. It shall not transmit before `PING`.
- **IF-P2-03** Host USB pass-through: `ANC TX <text>` sends a line to the board; board lines are reported as `ANC RX <text>`.
- **IF-P2-04** No `PONG` within 1 s → host fault F5.

### 7.3 P3 – Simple I/O
- **DATA:** digital on/off or PWM, 100 Hz – 20 kHz.
- **AUX1–4:** digital inputs or outputs, PWM, and AUX4 as an analogue input (0–3.3 V). The function of each pin is declared in the board definition.
- **IF-P3-01** DATA and AUX are logic signals only. Loads shall be driven by driver stages on the board, within the current budget. Inductive loads shall have flyback protection.

### 7.4 P4 – SPI peripheral
- **AUX2** = SCK, **AUX1** = MOSI (host → board), **AUX3** = MISO (board → host), **AUX4** = CS_n (active low).
- SPI mode 0 by default (board definition may state otherwise), ≤ 4 MHz.
- **DATA:** optional, board-defined (e.g. a 5 V reset or enable to the board).
- **IF-P4-01** The board shall tri-state MISO when CS_n is high.

### 7.5 Profile summary

| Profile | DATA | AUX1 | AUX2 | AUX3 | AUX4 | I²C | Typical board |
|---|---|---|---|---|---|---|---|
| P1 | WS2812 stream | loopback (opt.) | – | – | – | ✓ | LED tree, LED panel |
| P2 | UART TX (5 V) | UART RX | board I/O | board I/O | board I/O | ✓ | Board with its own MCU |
| P3 | Digital / PWM | I/O / PWM | I/O / PWM | I/O / PWM | I/O / PWM / analogue | ✓ | Lamp, fan, switches, sensors |
| P4 | optional | MOSI | SCK | MISO | CS_n | ✓ | SPI display, DAC, flash |

## 8. Host behaviour (summary for board designers)

1. At power-up: ANC_5V and ANC_3V3 off; DATA, I²C and AUX isolated or inputs.
2. Read ID → select profile. Unknown or invalid ID → stay off, "F3".
3. Enable ANC_5V (ANC_3V3 follows) and the I²C buffer. Hold DATA low for ≥ 10 ms, then configure AUX1–4 per profile and start.
4. On overcurrent: hardware switches off ANC_5V, ANC_3V3, DATA and I²C; AUX returns to inputs. Fault F1, with limited retry.
5. On ID change while running: all off, F3. On board-side I²C failure: buffer off, F6.

## 9. Ancillary board design checklist

- [ ] 2×8 receptacle (or host-type header via a baseplate, IF-M01a), pin 1 marked, mates with host keying
- [ ] Both ANC_5V pins and all five GND pins connected
- [ ] Total current (ANC_5V + ANC_3V3) ≤ 300 mA; ANC_3V3 ≤ 100 mA
- [ ] Capacitance ≤ 100 µF on ANC_5V and ≤ 10 µF on ANC_3V3
- [ ] No other power source; all pull-ups go to ANC_3V3 or a board rail derived from ANC_5V
- [ ] DATA input is 5 V tolerant (VIH ≤ 3.5 V), or divided down with ≥ 10 kΩ total; load ≤ 1 mA; no pull-up
- [ ] Nothing drives AUX or I²C above 3.6 V
- [ ] I²C addresses avoid 0x20–0x21 and the reserved ranges; I²C pull-ups not fitted (or ≥ 2.2 kΩ combined)
- [ ] Single 1 % R_ID to GND, value from an allocated code
- [ ] Profile behaviour implemented, and each pin's use declared
- [ ] Mechanical support independent of the connector
- [ ] Board definition supplied to the host firmware, or command set documented (P2)

## 10. Open items
1. Receptacle part number and stacking height. The header is fixed as the unshrouded HCTL PZ200-2-08-W (C2906014).
2. Host parts are in `doc/controller-bom.md` (TCA9517A, XC6206, SRV05-4); confirm on the prototype.
3. Confirm P2 baud rate, handshake timings and the AUX 4 MHz limit on a prototype.
4. Confirm ID ratio windows against measured RP2040 ADC performance.

## Revision history

| Rev | Date | Change |
|---|---|---|
| 1.0 draft | 2026-11-09 | First issue (2×4 connector) |
| 1.1 draft | 2026-11-09 | 2×8 connector; added ANC_3V3, buffered I²C bus, AUX1–4 (all spare host GPIO); new profile P4 (SPI); P3 extended to 4 I/O; fault F6 |
| 1.2 draft | 2026-11-09 | Removed optional ID EEPROM (resistor ID only); added minimal P1 board note (IF-P1-03) |
| 1.3 draft | 2026-11-09 | Continuous allowance 400 → 300 mA (current-limit tolerance); host trip 330–420 mA; no host undervoltage cut-off |
| 1.4 draft | 2026-11-09 | DATA series resistance 47 Ω → 1 kΩ; DATA board load tightened to ≤ 100 µA (CMOS input) |
| 1.5 draft | 2026-11-10 | DATA series resistance 1 kΩ → 220 Ω; board load back to ≤ 1 mA; ≥ 10 kΩ dividers allowed for 3.3 V boards |
| 1.6 draft | 2026-11-10 | Optional host 4.7 kΩ AUX pull-downs (RP2350 A2 erratum E9); AUX drive requirement added to IF-E31 |
| 1.7 draft | 2026-11-12 | **Pinout changed** (§4): supplies at pins 13–16, AUX1–4 on pins 4/2/3/1, SCL 5, SDA 7, ID 9, DATA 11, GND on 6/8/10/12/14. GND count corrected to five. Connector pitch 2.54 → 2.0 mm (IF-M01). |
| 1.8 draft | 2026-11-15 | IF-M01a: ancillary board may use the host header through a passive baseplate with two receptacles. ID1 tree is now 38 LEDs. |
| 1.9 draft | 2026-11-24 | Editorial only, no interface change: ID1 description updated to the fitted LED part (all WS2812B-Mini, C114583); document paths corrected to `doc/`. |

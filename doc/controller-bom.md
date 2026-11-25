# S100 Tree – Controller Carrier BOM (draft v0.9, JLCPCB-optimised)

Implements system spec v0.21 and ANC-IF rev 1.9 (host side). The files sent to JLCPCB for the Issue 0 order are `panel/production/s100_fob_iss0_rev1_bom.csv` and `_positions.csv` (panel 1, with the baseplate). Hand-fit parts are listed in `assembly/handfit_order.csv`.

Part numbers and Basic/Extended class were checked against JLCPCB/LCSC listings on 2026-11-09. Re-check stock and class in the JLCPCB BOM tool before ordering.

Change log:
- v0.9 (Issue 0 as ordered, 2026-11-18; confirmed 2026-11-24): **option E applied** – U1 (XIAO RP2040) is hand-fitted, bought from Seeed or a distributor. J1 and the baseplate sockets PLATE_J1/J2 (HanElectricity 2005FV-2x8P, C18722940) are also hand-fitted. JLC places top-side SMD only. R1 = C23103 (71.5 kΩ 1 %), R4 = C22962 (220 Ω). Five Extended types placed by JLC.
- v0.8: LED1–16 → 0402 TUOZHAN TZ-P2-0402RTIA1-0.45T (C779449, Extended) for smaller digits; R10–R25 1 kΩ → **820 Ω** (C23253, Basic). Six resistor values. Firmware limits the display to 25 mA (spec DSP-03).
- v0.7: R34–R37 4.7 kΩ AUX pull-down footprints added, **DNP** (RP2350 A2-stepping option; erratum E9). Not in the JLCPCB CSV.
- v0.6: R4 (DATA series) 1 kΩ → **220 Ω** for interface robustness (ANC-IF rev 1.5); five resistor values.
- v0.5: resistor values cut from 9 to 4 (1 kΩ, 4.7 kΩ, 10 kΩ, 71.5 kΩ) – see §2.1.
- v0.4: resistor tolerance relaxed to "any" except where it matters (ID, button ladder, RILIM); J1 marked **hand-fit after delivery** (not placed by JLCPCB; removed from the CSV); option D applied.
- v0.3: cost-down option F applied – U7 TCA9555PWR replaced by XINLUDA XL9555 (C609791), a pin- and register-compatible PCA9555-class part.
- v0.2: removed U3 (TLV803 supervisor) and D1 (Schottky); added R2 = 100 kΩ EN pull-down; RILIM issue resolved by the spec change to 300 mA; cost-down options added (§4).
- v0.1: first issue.

## 1. Active parts

| Ref | Function | Part | LCSC / JLC # | Package | JLC class |
|---|---|---|---|---|---|
| U1 | MCU module | Seeed XIAO RP2040 (Seeed 102010428) | C9900177322 | SMD-14P castellated, side 2 | **Hand-fit after delivery – not placed by JLCPCB** |
| U2 | ANC_5V current-limited switch, FAULT_n | TI TPS2553DBVR (constant-current version) | C55266 | SOT-23-6 | Extended |
| U4 | ANC_3V3 LDO | Torex XC6206P332MR-G | C5446 | SOT-23-3 | **Basic** |
| U5 | DATA 5 V buffer, OE active-high | TI SN74AHCT1G126DBVR | C163712 | SOT-23-5 | Extended |
| U6 | Board-side I²C buffer with EN | TI TCA9517ADGKR | C201698 | VSSOP-8 | Extended |
| U7 | Display 16-bit I/O expander (0x20) | XINLUDA XL9555 (PCA9555-compatible; alternate: TI TCA9555PWR C465732) | C609791 | TSSOP-24 | Extended (check) |
| U8, U9 | ESD arrays (4 lines each), VCC pin not connected | Semtech SRV05-4.TCT | C13612 | SOT-23-6L | Extended |
| LED1–16 | Display segments, red | TUOZHAN TZ-P2-0402RTIA1-0.45T | C779449 | 0402 | Extended (one part type for all 16; chosen for size and brightness, 2026-11-12) |
| SW1, SW2 | User buttons | XUNPU TS-1088-AR02016 | C720477 | SMD 3.9×2.9, 2 terminals | **Basic** |
| J1 | ANC connector, 2×8 pin header, right angle, unshrouded | HCTL PZ200-2-08-W, 2.0 mm pitch | C2906014 | THT | **Hand-fit after delivery – DNP at JLCPCB** |

U3 and D1 have been deleted; their reference designators are deliberately not reused.

## 2. Passives (0603)

| Value | Tol. | Qty | Refs | Use | LCSC # |
|---|---|---|---|---|---|
| 100 nF X7R | – | 7 | C1–C7 | U2 IN, U5, U6 (×2), U7, ANC_5V out, button node | C14663 |
| 1 µF X5R | – | 3 | C8–C10 | VBUS in, U4 in/out | C15849 |
| 10 µF X5R | – | 1 | C11 | ANC_5V output | C19702 |
| 10 kΩ | 1 % | 6 | R2, R3, R5, R26, R27, R29 | EN pull-down, FAULT pull-up, DATA pull-down, ladder pull-up, BTN1, ID pull-up | C25804 |
| 4.7 kΩ | 1 % | 5 | R6–R9, R28 | I²C pull-ups; BTN2 ladder | C23162 |
| 820 Ω | any | 16 | R10–R25 | Display LEDs | C23253 |
| 1 kΩ | any | 4 | R30–R33 | AUX series | C21190 |
| 4.7 kΩ | any | 0 (4 DNP) | R34–R37 | AUX1–4 pull-downs, MCU side of R30–R33 – **DNP**, see note | C23162 (if fitted) |
| 220 Ω | any | 1 | R4 | DATA series (source termination, short protection) | C22962 |
| 71.5 kΩ | **1 %** | 1 | R1 | TPS2553 RILIM, trip ~330–420 mA | C23103 |

### 2.1 Resistor value rationalisation (9 values → 5)

| Ref | Function | Was | Now | Effect |
|---|---|---|---|---|
| R2 | ANC_EN pull-down | 100 kΩ | **10 kΩ** | GPIO sources 0.33 mA when high. A stiffer "off" state that easily overrides the TCA9517 EN internal pull-up. |
| R3 | FAULT_n pull-up | 10 kΩ | 10 kΩ | – |
| R5 | DATA pull-down | 10 kΩ | 10 kΩ | – |
| R29 | ID pull-up (1 %) | 10 kΩ | 10 kΩ | – (ANC-IF fixed) |
| R26 | Button ladder pull-up (1 %) | 10 kΩ | 10 kΩ | – |
| R27 | BTN1 to GND (1 %) | 22 kΩ | **10 kΩ** | Ladder levels now 3.30 / 1.65 / 1.06 / 0.80 V. The closest pair (BTN2 vs both) is 0.26 V apart, wider than before (0.21 V). |
| R28 | BTN2 to GND (1 %) | 6.8 kΩ | **4.7 kΩ** | as above |
| R6–R9 | I²C pull-ups | 4.7 kΩ | 4.7 kΩ | – |
| R30–R33 | AUX series | 1 kΩ | 1 kΩ | – |
| R10–R25 | Display LEDs | 1.5 kΩ | **820 Ω** | v0.8: ~1.8 mA per LED with the 0402 C779449, about as bright as the earlier 0603 at 1 kΩ. 16 lit ≈ 28 mA, so firmware caps the display at 25 mA (14 segments). |
| R4 | DATA series | 47 Ω | **220 Ω** | A 1 kΩ value was tried in v0.5 and rejected: it restricted future boards. 220 Ω keeps edges fast (a few ns into ≤ 50 pF) and limits a DATA short to ~20 mA. Boards may load DATA by up to 1 mA, including ≥ 10 kΩ dividers (ANC-IF rev 1.5). |
| R1 | RILIM (1 %) | 71.5 kΩ | 71.5 kΩ | Kept. 75 kΩ (E24, more likely Basic) would give an estimated ~310–400 mA trip window, only 10 mA above the 300 mA allowance. If 71.5 kΩ is not available as Basic, use 75 kΩ and lower the firmware limit to 280 mA. |

**R34–R37 – RP2350 option only.** Fit these only if the module is a XIAO RP2350 with an **A2-stepping** RP2350. That stepping has silicon erratum RP2350-E9: input pins with only the internal pull-down can latch at about 2 V. Leave them unfitted for the XIAO RP2040, or for an RP2350 of A4 stepping or later.

Check on the prototype: DATA edge shape at the tree's first LED (with a scope), and display brightness at 820 Ω.

"Any" tolerance means any Basic part of that value; JLCPCB's Basic 0603 resistors are typically 1 % anyway, so in practice the tolerance costs nothing. Use **1 %** where marked: the ID and button-ladder thresholds and the TPS2553 trip window depend on it.

GP1 drives the ANC_EN net directly; the 10 kΩ pull-down keeps everything off until firmware drives it high.

## 3. Assembly notes

- **SRV05-4:** leave the VCC pin unconnected, to avoid back-feeding ANC_5V when the interface is off.
- **TCA9517A wiring:**
  - A side = host; B side = ANC connector
  - VCCA = VCCB = 3V3 (meets the datasheet's VCCA ≤ VCCB rule)
  - B-side pull-ups to ANC_3V3
  - EN to the ANC_EN net.
- **Single-sided placement:** put every SMD part on the top side.
- **Do not place:** R34–R37 (RP2350 A2 option). Mark them DNP in the schematic so they are excluded from the CPL/BOM exports.
- **Hand-fit after delivery:** U1 (XIAO RP2040, side 2) and J1 (ANC 2×8 pin header). Both are excluded from the JLCPCB BOM and position files. Mark pin 1 on the silkscreen; the header has no key. The baseplate sockets on the same panel are hand-fitted too.
- **XL9555 footprint:** use the standard TSSOP-24 (4.4 mm body, 0.65 mm pitch). It also takes the TCA9555PWR, so the alternate needs no layout change.
- **XL9555 address pins:** A0–A2 to GND → 0x20; leave INT (pin 1) unconnected.

## 4. JLCPCB cost-down options

Ordered by saving versus effort. Options **A–C** need no design compromise; **D–G** trade something away.

| # | Option | Saving | Trade-off |
|---|---|---|---|
| A | **Economic PCBA, single-sided, top side only** if the controller is assembled separately. Every part on this board is listed for Economic assembly; the combined system panel uses Standard because of the tree LEDs. | Lower assembly and setup cost than Standard | None. Requires all SMD parts on one side, which this board can do. |
| B | **Assemble only a few boards.** Order the minimum PCB quantity, but have only 2–3 assembled. | Parts and assembly cost scale with assembled quantity | None for prototypes |
| C | ✅ **Applied in v0.5/v0.6:** resistors reduced to 220 Ω, 1 kΩ, 4.7 kΩ, 10 kΩ (all Basic) plus RILIM. | No odd values to source | Covered in §2.1 |
| D | ✅ **Applied in v0.4:** J1 hand-fitted after delivery. | No THT assembly charge and one fewer extended part type | 16 joints by hand |
| E | ✅ **Applied in v0.9:** hand-fit the XIAO instead of buying it through JLCPCB. | One fewer extended part type; buy the module at retail | Hand-soldering castellated pads; the board can't be tested as assembled |
| F | ✅ **Applied in v0.3:** TCA9555 → XL9555. Same TSSOP-24 pinout and PCA9555 register set; 25 mA per-pin recommended sink (we use ~1 mA); 2.3–5.5 V supply. | Roughly half the unit price on LCSC | Still an extended part type. Lower-tier brand, so keep TCA9555 as the alternate if stock lapses. |
| G | **Drop the ESD arrays U8/U9.** Hot-plug is already forbidden, the connector is internal, and AUX has 1 kΩ series resistors. | 2 parts and one extended part type | Less robust to handling ESD on the DATA and I²C lines. **Not recommended for a showpiece that people will touch.** |

Extended part types placed by JLCPCB on the controller (v0.9, option E applied): TPS2553, AHCT1G126, TCA9517A, XL9555 and SRV05-4, so **5 types** (4 with option G).

**Tree boards (system spec v0.21, TREE-06):** ordered as bare boards; all 38 WS2812B-MINI-V3J LEDs (C22371519) and the tree passives are hand-fitted. JLC lists the LED as "Standard only", and Standard PCBA was not worth its fixed fees for this build.

## 5. Open items
1. Confirm the RILIM value with the TPS2553 IOS equations; check the trip window against the 300 mA allowance and the 420 mA maximum.
2. Check display brightness (R10–R25 = 820 Ω) and the DATA edge at the first tree LED on the prototype.
3. ANC connector final selection. The tree now uses the same PZ200-2-08-W header as J1; the passive baseplate carries two mating 2×8 2.0 mm receptacles (system spec BASE-04). Candidates: HanElectricity 2005FV-2x8P (C18722940) or CJT A2005HWV-2x8P (C225307), straight THT. Check mating with the PZ200-2-08-W pins.

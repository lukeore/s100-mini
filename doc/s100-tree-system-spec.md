# S100 Tree – System Specification (draft v0.22)

Status: DRAFT for review.
- The ancillary interface is defined in **`doc/anc-interface-spec.md` (ANC-IF)**, which is authoritative for the interface.
- The project manual, `doc/manual/S100-Mini_Project_Manual.pdf`, collects this spec, ANC-IF, the firmware spec and the CAD into one reference.

Change log:
- v0.22: tree LED BOM change, no board change (2026-12-01). The first build found that C22371519 (sold as WS2812B-MINI-V3J) has gull-wing leads, while the tree footprint `LED_WS2812B-Mini_PLCC4_3.5x3.5mm` suits the J-lead form. All 38 LEDs are now Worldsemi WS2812B-Mini, C114583 (TREE-05, TREE-06). Boards already built with C22371519 work if the leads are bent under the body before soldering (manual chapter 9).
- v0.21: records the Issue 0 order as built (2026-11-18, confirmed 2026-11-24). Two panels replace the single combined panel (PNL-01 to PNL-05). Panel 1 (controller + baseplate) has JLC PCBA of the top-side SMD parts only; U1 (XIAO), J1 and the baseplate sockets are hand-fitted. Panel 2 (trees A and B) is ordered as bare boards and **all** tree parts are hand-fitted (TREE-02, TREE-05, TREE-06). Tree passives are 0805 on the same face as their LED (C49678, C15850 C39, C17375 R1). Baseplate is 110.7 × 41.8 mm with three M2.5 holes (BASE-03). Test pads are TP1–TP4 including +3V3 (CTL-07). Display current figures aligned with DSP-03 (DSP-B1). Paths and the ANC-IF revision reference corrected.
- v0.20: all 38 tree LEDs changed to Worldsemi WS2812B-MINI-V3J (C22371519, 3.5 × 3.5 mm); the 21 front LEDs are JLC-placed under Standard PCBA because the part is Extended, while the 17 back LEDs remain hand-fitted.
- v0.19: tree redefined as a pluggable cross of two boards (A with an integral star, B), 140 mm tall, 38 LEDs (21 × 2020 on the front faces, JLC placed, Economic PCBA; 17 × 5050 on the back faces, hand-fitted; bottom row of 4 per face on A, second row of 4 per face on B; star (R14, on a 9 mm neck, silkscreen outline both faces) lit both sides = pixels 16 and 26; all JLC-placed LEDs first in the chain; none near the centre line), outline inside corners ≥ R 1.0 for the JLC router, JLC assembles the top side only (TREE-01–07). Chain now runs B → A through a board-to-board joint instead of through the baseplate. ID resistor and bulk capacitance moved from the baseplate to board B. Tree uses the same C9131 header as J1; the baseplate is passive with two mating receptacles (§3.5.1). Single green panel for all boards (§3.5.2).
- v0.18: the segment-to-pin order on U7 was reassigned so the PCB routes more easily. Both ports use the same order (bit 0–7 = f, e, a, g, d, b, c, DP), so firmware uses one segment table for both digits (S5 pin-mapping table).
- v0.17: follows ANC-IF rev 1.7 pinout (supplies at J1 pins 13–16, AUX on 1–4); ESD arrays swapped (U9: DATA, ID, SDA, SCL; U8: AUX1–4).
- v0.16: display LEDs changed to 0402 (TUOZHAN C779449) for smaller digits; LED resistors 1 kΩ → 820 Ω (Basic C23253) to keep brightness. All 16 lit would draw about 28 mA, so firmware now holds the display to its 25 mA budget (DSP-03). Resistor set is now six values (CTL-08).
- v0.15: DNP placeholder pull-downs R34–R37 (4.7 kΩ) added on AUX1–4 for an RP2350 A2-stepping module (erratum E9) – CTL-09.
- v0.14: §5 added – controller PCB functional block design (KiCad hierarchical sheets, ports and net list).
- v0.13: DATA series resistor 1 kΩ → 220 Ω (ANC-IF rev 1.5); resistor set is now five values.
- v0.12: resistor values rationalised to four (1 kΩ, 4.7 kΩ, 10 kΩ, 71.5 kΩ): EN pull-down 10 kΩ; display LEDs 1 kΩ; button ladder 10 k/10 k/4.7 k; DATA series 1 kΩ (ANC-IF rev 1.4). Budget rebalanced (XIAO 35 mA, display 25 mA).
- v0.11: display expander selected – XINLUDA XL9555 (PCA9555-compatible), TCA9555 as alternate.
- v0.10: VBUS undervoltage supervisor and Schottky removed (EN held off by a 100 kΩ pull-down instead); ancillary current re-based on TPS2553 limit tolerance – 300 mA continuous available, firmware limit 300 mA, hardware trip ~330–420 mA (ANC-IF rev 1.3).
- v0.9: no ID EEPROM (ANC-IF rev 1.2); tree defined as a minimal board – LEDs, capacitors and ID resistor only (TREE-05).
- v0.8: all spare GPIO (GP2, GP3, GP4, GP29) and the I²C bus routed to the ANC connector (ANC-IF rev 1.1, 2×8); ANC_3V3 rail and board-side I²C buffer added on the controller; fault F6.
- v0.7: display option B (I²C expander) selected and option A removed; ANC interface moved to a separate document (ANC-IF rev 1.0) with interface profiles P1–P3; fault F5 added.
- v0.6: level shifting confirmed on the controller; buffer changed to 74AHCT1G126 with OE tied to the ANC EN net, so DATA is disabled whenever ANC_5V is off (ANC-08, ANC-09).
- v0.5: display drive options defined – A: 2-wire 74HC595; B: I²C 16-bit expander (preferred). Pin map given for both. Corrected the I²C instance for GP6/GP7 (I²C1).
- v0.4: buttons on one ADC pin; fixed display brightness; 2-wire display drive.
- v0.3: standardised ancillary interface (ANC); single data line; hardware VBUS undervoltage cut-off; board ID.
- v0.2: 480 mA total; 16 discrete red LEDs.
- v0.1: first draft.

## 1. Scope

A desk display made of three parts:
- a miniature model of a motor inverter (commonly known as a drive) containing the **controller**
- a passive **baseplate** carrying the mating receptacles
- an exchangeable **ancillary board**. The first one is a 140 mm PCB Christmas tree: two boards slotted into a cross, with a star on top, 38 addressable RGB LEDs (front and back faces, star lit both sides).

The controller is a Seeed XIAO RP2040 on a carrier PCB inside the drive model, running MicroPython.

## 2. System overview

```
PC USB ──► [XIAO RP2040 on carrier PCB, inside S100 model]
             ├─ 2-digit display: 16 discrete red LEDs, static drive (I²C expander)
             ├─ 2 user buttons (one ADC pin)
             ├─ USB CDC #2: command / status
             └─ ANC standard interface ──► ancillary board (e.g. tree assembly)
```

## 3. Requirements

Requirement keywords: **shall** = mandatory, **should** = desired, **may** = optional.

### 3.1 Controller hardware (CTL)
- **CTL-01** The controller shall use a Seeed XIAO RP2040, surface-mounted on a carrier PCB using its castellated edge pads.
- **CTL-02** The carrier PCB shall have no exposed copper or untented vias under the module footprint.
- **CTL-03** The carrier PCB shall fit inside the S100 model enclosure (dimensions TBD).
- **CTL-04** The XIAO USB-C connector shall be reachable from outside the enclosure.
- **CTL-05** The XIAO BOOT and RESET buttons should be reachable without disassembly (pin-hole), or via a test pad.
- **CTL-06** The ANC host circuitry shall be on the carrier PCB:
  - current-limited switch with EN pull-down
  - ANC_3V3 LDO
  - DATA level shifter
  - board-side I²C buffer
  - 1 kΩ AUX series resistors
  - ID pull-up and ESD array.
  No RP2040 pin shall connect directly to the ANC connector.
- **CTL-07** All RP2040 GPIO are allocated (§4); spare capacity is offered to ancillary boards through AUX1–4 and I²C on the ANC connector. The host-side I²C bus (before the buffer) should also be brought out to test pads, for debug and controller-side expansion: TP1 SDA, TP2 SCL, TP3 GND, TP4 +3V3, bare pads on side 2.
- **CTL-08** The carrier shall use only six resistor values: 220 Ω (DATA series), 820 Ω (display LEDs), 1 kΩ, 4.7 kΩ, 10 kΩ and 71.5 kΩ (RILIM). Tolerance: 1 % for R1 (RILIM) and the ID and button-ladder resistors; any for the rest.
- **CTL-09** Footprints for 4.7 kΩ pull-down resistors R34–R37 shall be provided on AUX1_MCU–AUX4_MCU, on the MCU side of the 1 kΩ series resistors. **DNP – RP2350 option only.** Fit these only if the module is a XIAO RP2350 with an **A2-stepping** RP2350. That stepping has silicon erratum RP2350-E9: input pins with only the internal pull-down can latch at about 2 V. Leave them unfitted for the XIAO RP2040, or for an RP2350 of A4 stepping or later. The value is the existing 4.7 kΩ, so the resistor set is unchanged.

### 3.2 Power (PWR)
- **PWR-01** The whole system shall be powered only from the XIAO USB-C port (USB 2.0, 5 V).
- **PWR-02** Total system current shall not exceed **480 mA** under any operating condition, including an ancillary fault.
- **PWR-03** ANC_5V (which also feeds ANC_3V3) shall be current-limited by hardware. The worst-case **maximum** trip current, across tolerance and temperature, shall not exceed **420 mA**.
  - Part: TI TPS2553DBVR (constant-current version) with an open-drain FAULT_n output.
  - RILIM ≈ 71.5 kΩ 1 % gives a trip window of roughly 330–420 mA (to be confirmed with the datasheet IOS equations).
  - The **minimum** trip current sets the ancillary allowance: **300 mA continuous** (ANC-IF §5.1).
- **PWR-04** Firmware shall additionally estimate ancillary current from pixel values every frame and scale brightness to stay ≤ **300 mA**, so the hardware limit is never reached in normal use.
- **PWR-05** ANC_5V shall be OFF at power-up until firmware enables it.
- **PWR-06** The ANC_EN net (switch EN, DATA buffer OE, I²C buffer EN) shall have a **10 kΩ pull-down to GND**. Everything facing the ancillary board then stays off from power-up until firmware drives ANC_EN high, independent of firmware boot time.
- **PWR-07** VBUS undervoltage is not monitored. A sagging supply (weak hub or cable) causes only dimming, colour shift or a controller reset, not damage. Overcurrent protection of the USB port is provided by PWR-03.
- **PWR-08** Capacitance on VBUS on the USB side of the switch shall be ≤ 10 µF.

Current budget:

| Load | Maximum |
|---|---|
| XIAO RP2040 (incl. on-board LEDs off) | 35 mA |
| Display (16 LEDs + driver IC) | 25 mA |
| Ancillary board (worst case) | 420 mA |
| **Total** | **480 mA** |

Note: the table leaves out about 20 mA of smaller host loads:
- the TCA9517 I²C buffer (up to about 5 mA)
- pull-ups and the ANC_EN pull-down (about 2 mA)
- AUX1–4 driven into a shorted ancillary board through the 1 kΩ series resistors (up to about 13 mA)
- U5 and the DATA load on VBUS (about 1.5 mA)

With these, the absolute worst case is about 500 mA. It needs an ancillary fault at the maximum 420 mA trip and shorted AUX lines at the same time. In normal use, PWR-04 holds the ancillary board to 300 mA or less.

The XIAO's 3V3 regulator supplies the RP2040 and every +3V3 load on the carrier, about 80 mA worst case. Seeed publishes no current rating for the 3V3 pin. Its regulator is a 1 × 1 mm DFN LDO; parts of that type are typically rated 300–600 mA.

### 3.3 Display (DSP)

Common requirements:
- **DSP-01** The controller shall present two 7-segment digits with decimal points, built from **16 discrete red SMD LEDs** (one per segment/DP), simulating the drive's keypad display.
- **DSP-02** The LEDs shall be **statically driven** (no multiplexing), so there is no flicker on camera.
- **DSP-03** **Brightness shall be fixed** by an **820 Ω** series resistor per LED (about 1.8 mA per LED with the 0402 TUOZHAN C779449; 0603 resistors, so the value can be changed after the prototype). All 16 segments lit would draw about 28 mA. **Firmware shall keep the display at or below 25 mA**, which means no more than 14 segments lit at once.
- **DSP-04** A segment mask (light-isolating walls plus a diffuser/front label) shall shape each LED into a segment.
- **DSP-05** Display content is fixed in function:
  - normal running: the active function number (01–99)
  - a fault code when a fault is active (see 3.7)
  - power-up: "88." lamp test, then the firmware version
  - "--" when no ancillary board is detected.

Display driver – **I²C 16-bit I/O expander (selected)**:
- **DSP-B1** One 16-bit PCA9555-compatible I²C I/O expander powered from 3V3. Selected: **XINLUDA XL9555** (TSSOP-24); alternate TI TCA9555PWR (same footprint and registers). Each LED is wired from 3V3 through its resistor to one expander pin, which sinks the current (active-low).
  - At ~1.8 mA per pin and ≤ 25 mA total (DSP-03), this shall be within the chosen part's per-pin and total sink ratings (to be confirmed against its datasheet).
- **DSP-B2** The expander's address pins shall be strapped to a fixed address (proposed 0x20). The address shall be listed in the I²C address register (§3.10).
- **DSP-B3** These parts power up with all pins configured as inputs, so **all segments are off at power-up** until firmware configures the outputs.
- **DSP-B4** The bus shall run at 100 or 400 kHz, with 4.7 kΩ pull-ups to 3V3 on the carrier.
- **DSP-B5** Firmware shall write the display only when its content changes. Every I²C transaction shall have a timeout.
  - On a bus error, firmware shall attempt bus recovery (9 SCL pulses, then STOP) and re-initialise the expander.
  - Repeated failure shall not stop the tree or USB functions (the display is non-critical), and shall be reported over CDC#2 as "F4".
- The same bus is available for future controller-side I²C devices (see §3.10).

### 3.4 User interface (UI)
- **UI-01** Two momentary push buttons shall be provided on the drive model, mimicking keypad keys.
- **UI-02** **Both buttons shall share one ADC pin** through a resistor ladder:
  - 10 kΩ pull-up to 3V3
  - BTN1 switches 10 kΩ to GND
  - BTN2 switches 4.7 kΩ to GND
  - 100 nF from the node to GND
  - all resistors 1 %.

  | State | Nominal voltage | Decode window |
  |---|---|---|
  | None pressed | 3.30 V | > 2.48 V |
  | BTN1 | 1.65 V | 1.35 – 2.48 V |
  | BTN2 | 1.06 V | 0.93 – 1.35 V |
  | Both | 0.80 V | < 0.93 V |

  The ADC pin's internal pull-up/down shall be disabled.
- **UI-03** Button 1 short press shall select the next function. Button 2 short press shall select the previous function.
- **UI-04** Long-press functions (≥ 1 s) should be provided, e.g. Button 2 long = tree brightness step, both buttons = ancillary on/off.
- **UI-05** Button state shall be sampled at ≥ 100 Hz. A state change is accepted only after it has been stable for 3 consecutive samples.

### 3.5 Ancillary output – tree implementation (TREE)
- **TREE-01** The tree assembly shall be a single plug-in unit made of two PCBs, **board A** and **board B**, slotted together into a cross at 90° and soldered at the joint. It plugs into the baseplate (§3.5.1) through one **2×8, 2.0 mm, right-angle unshrouded pin header, the same part as the S100-Mini's J1 (HCTL PZ200-2-08-W, C2906014)**. The header is mounted on the back face of board B, offset from the centre line so that its body clears board A, and points down.
- **TREE-02** The tree shall be one **38-LED chain**, within the S100-Mini's ancillary budget of 40 LEDs. All LEDs are hand-fitted (TREE-06); a bad joint blacks out every pixel after it, so fit and test in chain order:

  | Pixels (1-based) | Where | Part |
  |---|---|---|
  | 1–10 | Board B front: 5 up the left side, 5 down the right | WS2812B-Mini, hand-fitted |
  | 11–15 | Board A front, up the left side | WS2812B-Mini, hand-fitted |
  | **16** | **Star, front** (board A) | WS2812B-Mini, hand-fitted |
  | 17–21 | Board A front, down the right side | WS2812B-Mini, hand-fitted |
  | 22–25 | Board A back, up the left side | WS2812B-Mini, hand-fitted |
  | **26** | **Star, back** (board A) | WS2812B-Mini, hand-fitted |
  | 27–30 | Board A back, down the right side | WS2812B-Mini, hand-fitted |
  | 31–38 | Board B back (end of chain) | WS2812B-Mini, hand-fitted |

  - ANC DATA reaches board B's header through the baseplate.
  - The **board-to-board joint** carries ANC_5V, GND, DATA B→A (after pixel 10) and DATA A→B (after pixel 30). It is four hand-soldered right-angle pad pairs on the two back faces, next to the slot, so it can't be seen from the front.
  - Each half of a front face has 5 LEDs and each half of a back face has 4, kept towards the outside of the tree: no LED centre within 13 mm of the centre line, where the other board would shade it.
  - **Lowest two rows, staggered between boards** so LEDs on A and B don't bunch together near the cross:
    - Board A front has a **bottom row of 4** at 21 mm, x = ±20 and ±34. Its second row has 1 LED per side.
    - Board B front has 1 LED per side in the bottom row (±34 at 21 mm) and a **second row of 4**: ±25 at 34 mm and ±15 at 38 mm.
    - Back faces (hand-fitted): board A has ±26 at 25 mm then ±17 at 42 mm; board B has ±26 at 25 mm then ±21 at 35 mm. Both then have ±17 at 63 mm and ±11 at 88 mm.
  - The star is lit from both sides. Firmware's board table (FW-04) holds this map, including the star as pixels 16 and 26 (normally driven together).
- **TREE-03** The "Tree v1" ID resistor and the bulk capacitance shall be on **board B**, next to the header, within the ANC-IF §5.1 limit (≤ 100 µF). The ID therefore goes wherever the tree goes; with the tree unplugged the host reads "no board".
- **TREE-04** A selectable set of lighting functions shall be provided (initial list in `design/tree-led-circuit.md`). The star is a separately addressable pixel.
- **TREE-05** **The tree shall be as simple as possible.** It uses only ANC_5V, GND, DATA and ID; ANC_3V3, I²C and AUX1–4 are left unconnected. Its only components are:
  - 38 × Worldsemi WS2812B-Mini LEDs (C114583, 3.5 × 3.5 mm), using footprint `LED_SMD:LED_WS2812B-Mini_PLCC4_3.5x3.5mm`: 21 on the front faces (10 on board B, 11 on board A including the star) and 17 on the back faces (8 on board B, 9 on board A including the star).
  - one 100 nF capacitor per LED, on the same face as its LED, 3.3 mm below it (above it where the edge is too close: C1, C10, C11, C21): 0805 X7R, YAGEO CC0805KRX7R9BB104, C49678, HandSolder footprint. Cn decouples Dn.
  - bulk capacitance on board B (≤ 100 µF): C39, 10 µF 0805, Samsung CL21A106KAYNNNE, C15850, front face above J1
  - the 1.10 kΩ 1 % ID resistor: R1, 0805, UNI-ROYAL 0805W8F1101T5E, C17375, ANC_ID to GND, front face above J1
  - the ANC header (PZ200-2-08-W, C2906014).
  All tree parts are hand-fitted (TREE-06).
  There is no loopback, EEPROM or active logic on the tree.
  - Schematics: `tree/tree_a.kicad_sch`, `tree/tree_b.kicad_sch` and `plate/plate.kicad_sch`. Reference Dn is pixel n. The A–B joint is JP1 on both boards (footprint `tree:Joint_AB_4Pad`, not a part): 1 GND, 2 DATA B→A, 3 ANC_5V, 4 DATA A→B.
- **TREE-06** **The tree boards are ordered bare and all parts are hand-fitted** (Issue 0). JLC PCBA fees are out of proportion to 79 parts per set. Locator maps and the order list come from `tools/assembly_maps.py` (`assembly/tree/`, `assembly/handfit_order.csv`). All LEDs use the same part and should have matching color/brightness characteristics.
- **TREE-07** Mechanics:
  - **Height 140 mm** from the baseplate surface to the star tip; nominal width about 84 mm.
  - The **star is part of board A's outline**: outer radius 14 mm, inner radius 6 mm, centred 126 mm above the base, so its tip is at 140 mm. It carries a WS2812B-Mini on both faces, at its centre, and a silkscreen outline of the star 0.8 mm inside its edge on both faces.
  - The star sits on a **9 mm wide neck** rising from the top tier, whose apex is at 118 mm. All five points stand clear, so the two lower points read as clearly as the others.
  - Board B's slotted top is cut off at 104 mm, so each shoulder is about 9 mm wide.
  - **Router radius:** every inside corner of every outline shall be at least **R 1.0 mm**, so it can be cut with a JLC standard router bit of up to 2.0 mm. The exceptions are the 1.8 mm slots, whose closed ends are R 0.9 by construction (JLC uses a bit no wider than the slot). Board A's leg tabs have R 1.2 relief notches beside each root, so the router fillet can't hold the legs off the baseplate. The baseplate's leg cut-outs are 8.0 × 2.0 mm obrounds (R 1.0 ends) for the 6 × 1.6 mm tabs.
  - Board A has its slot cut **up from the bottom**, which splits its lower half into two legs. Board B has its slot cut **down from the top**, so its top ends in two shoulders below the star. Assembly: board B first, board A lowered onto it.
  - Slot width 1.8 mm for the 1.6 mm board (allows the ±10 % JLC thickness tolerance). LEDs, capacitors and pads at least 1 mm from slot edges and break-off tabs.
  - Board A's two legs locate in cut-outs in the baseplate, so the tree does not rest on the connector alone (IF-M04). The header offset plus the leg cut-outs mean the tree fits only one way round.
  - **Silkscreen decoration** on all four faces: tinsel garlands (a twisted rope with a hanging fringe) draped across each tier, and 7 small candy canes per face. All lines are 0.15 mm wide and kept 0.6 mm from the board edge and 0.4 mm from pads, footprints and text. Garlands stop short where an LED or the slot breaks them, with no pieces shorter than 6 mm. Each face's art is one KiCad group, so it can be moved or deleted as a unit.
  - The tree should stand turned **45° to the viewer**, so both lit faces are visible from the front.

#### 3.5.1 Baseplate (BASE)
- **BASE-01** The baseplate shall be a **passive** PCB carrying the mating 2×8 2.0 mm receptacles: one for the S100-Mini's J1 and one for the tree's header. The two are wired pin for pin by function (the physical pin mapping is taken from the two footprints' orientation, not assumed 1:1).
- **BASE-02** It shall have no other components, so it needs no JLC assembly. The receptacles (HanElectricity 2005FV-2x8P, C18722940) are hand-fitted.
- **BASE-03** It shall carry the locating cut-outs for board A's legs. It shall be a **strip only** (110.7 × 41.8 mm as built), with an extension left of J1 and otherwise just big enough for the two receptacles, the leg cut-outs and the routing between them. It sits in a **3D-printed enclosure**, which gives the model its stability and holds the S100 model; the strip is fixed into it with three M2.5 screws (2.7 mm non-plated holes, H1–H3).
- **BASE-04** Receptacle part: to be confirmed against the PZ200-2-08-W pin header (§6). Candidates are straight through-hole 2×8 2.0 mm female headers on LCSC (HanElectricity 2005FV-2x8P C18722940, CJT A2005HWV-2x8P C225307). A plain female header has no key, so orientation is set by the mechanics (TREE-07, the S100 enclosure).

#### 3.5.2 Panel (PNL)
- **PNL-01** The boards shall be produced on **two JLC panels**, one complete set across the two: panel 1 = S100-Mini + baseplate, panel 2 = tree board A + tree board B.
- **PNL-02** All boards: 2-layer, 1.6 mm FR-4, **green** solder mask, white silkscreen.
- **PNL-03** Panel 1: JLC PCBA of the **top-side SMD parts only** (Economic PCBA). Hand-fitted after delivery: U1 XIAO RP2040 (side 2), J1, and the baseplate receptacles J1/J2. TP1–TP4 are bare pads. Panel 2: **bare boards, no JLC assembly**; every tree part is hand-fitted (TREE-06).
- **PNL-04** Panel 2 (trees) shall use mouse-bite tabs on unseen edges (base rears, tier undersides) in a KiKit tight frame with a 2 mm milled slot. Panel 1 shall hold the baseplate and controller with V-scored breakaway tabs, no mouse bites. Both use 5 mm rails with fiducials and tooling holes.
- **PNL-05** Each board stays a separate KiCad project. Generate the panels with KiKit from the repository root using KiCad's Python: `tools/build_controller_panel.py` → `panel/controller_plate_panel.kicad_pcb` (about 89 × 125 mm), and `tools/build_tree_panel.py` → `tree/tree_panel.kicad_pcb` (about 154 × 150 mm). Board references get unique prefixes (CTRL_, PLATE_, TREEA_, TREEB_) for the assembly files. The earlier single combined panel (`tools/build_panel.py`, `panel/s100_panel.kicad_pcb`) is superseded.

### 3.6 USB communication (COM)
- **COM-01** The device shall enumerate with **two CDC serial ports**: CDC#1 the MicroPython REPL, CDC#2 command/status (micropython-lib `usb-device-cdc`, configured in `boot.py`).
- **COM-02** CDC#2 shall use a line-based ASCII protocol, with newline-terminated responses.
- **COM-03** Minimum command set:
  - `FN n` – select function
  - `BRI n` – ancillary brightness 0–100
  - `ANC ON|OFF`
  - `STAT?` – status
  - `VER?` – firmware version
  - `PIX ...` – set individual pixels (live mode, profile P1)
  - `ANC PROFILE n` – select profile (DEV board only)
  - `ANC TX <text>` – send a line to the ancillary board (profile P2); board lines are reported as `ANC RX <text>`
- **COM-04** `STAT?` shall return at minimum: function number, brightness, ancillary enabled, board ID/type, estimated ancillary current, fault code(s), uptime.
- **COM-05** Unrecognised commands shall return an error response and not change state.
- **COM-06** The interface should be usable from a browser via WebSerial.
- **COM-07** The animation loop shall not block on USB I/O.

### 3.7 Fault handling (FLT)
- **FLT-01** When ANC_FAULT_n is low while EN is commanded high (overcurrent):
  - firmware shall command EN low
  - the display shall show "F1"
  - the fault shall be reported over CDC#2.
- **FLT-02** Recovery shall be by button press or `ANC ON`. Auto-retry should be limited (e.g. maximum 3 attempts at 2 s intervals).
- **FLT-03** If the board ID reading is invalid or changes while running, firmware shall turn the ancillary output off and show "F3".
- **FLT-04** If the button ADC reads in the "both pressed" window continuously for more than 30 s, firmware should ignore the button input until it is released.
- **FLT-05** Display I²C failure shall be handled per DSP-B5 and reported as "F4".
- **FLT-06** A firmware watchdog shall reset the controller if the main loop stalls. The ancillary output defaults to OFF after reset.
- **FLT-07** Ancillary profile P2 handshake failure shall be reported as "F5" (ANC-IF IF-P2-04).
- **FLT-08** Board-side I²C failure shall disable the I²C buffer and be reported as "F6" (ANC-IF IF-E25). The host display bus shall be unaffected.

### 3.8 Firmware (FW)
- **FW-01** MicroPython on RP2040, with ancillary LED data generated by PIO.
- **FW-02** Settings (last function, brightness) should persist in flash, with writes rate-limited.
- **FW-03** The firmware version shall be readable over CDC and shown at power-up.
- **FW-04** Firmware shall hold a table of known board IDs → LED count, geometry and functions. Unknown IDs shall be treated as invalid (FLT-03).

### 3.9 Ancillary standard interface (ANC)
- **ANC-01** The controller shall implement the **host** side of the ancillary interface as defined in `doc/anc-interface-spec.md` (ANC-IF rev 1.8). This covers:
  - 2×8 connector and pinout
  - ANC_5V and ANC_3V3
  - DATA buffer with OE tied to EN
  - buffered I²C, AUX1–4, ID decoding and ESD
  - hot-plug behaviour
  - interface profiles P1 (addressable LED), P2 (serial), P3 (simple I/O) and P4 (SPI).
- **ANC-02** The tree assembly shall be an ANC-IF ancillary board with ID code ID1 ("Tree v1"), profile P1.
- **ANC-03** Firmware shall hold the board definition table required by ANC-IF (IF-P1-01) and support all four profiles.

### 3.10 Controller I²C bus register

| Address | Device | Use |
|---|---|---|
| 0x20 | 16-bit I/O expander | 7-segment display (host side of buffer) |
| 0x21 | reserved | future host use |
| others | available to ancillary boards | board side, via buffer |

## 4. XIAO pin allocation

| XIAO | GPIO | Signal | ANC pin |
|---|---|---|---|
| D6 | GP0 | ANC DATA (via 74AHCT1G126) | 11 |
| D7 | GP1 | ANC_EN (switch EN, DATA buffer OE, I²C buffer EN; 10 kΩ pull-down) | – |
| D0 | GP26 | ANC_FAULT_n (overcurrent; 10 kΩ pull-up) | – |
| D1/A1 | GP27 | ANC_ID (ADC) | 9 |
| D2/A2 | GP28 | BUTTONS (ADC ladder) | – |
| D4 | GP6 | I²C1 SDA – display expander; to ANC via buffer | 7 |
| D5 | GP7 | I²C1 SCL – display expander; to ANC via buffer | 5 |
| D10 | GP3 | AUX1 (SPI0 MOSI capable) via 1 kΩ | 4 |
| D8 | GP2 | AUX2 (SPI0 SCK capable) via 1 kΩ | 2 |
| D9 | GP4 | AUX3 (SPI0 MISO capable) via 1 kΩ | 1 |
| D3/A3 | GP29 | AUX4 (ADC3 capable; SPI CS) via 1 kΩ | 3 |

All 11 GPIO are allocated.

## 5. Controller PCB – functional blocks (KiCad hierarchical design)

The controller carrier is split into **seven hierarchical sheets** under one top sheet. Reference designators match `doc/controller-bom.md`.

### 5.1 Top-sheet block diagram

```
                     ┌──────────────┐
         USB-C ─────►│ S1 MCU       │──VBUS / +3V3 (power nets)
                     │ XIAO RP2040  │
                     └┬─┬─┬─┬─┬─┬─┬─┘
       ANC_EN ────────┘ │ │ │ │ │ └──── AUX1..4_MCU ─────────────┐
       ANC_FAULT_n ─────┘ │ │ │ └────── BTN_ADC ◄── S6 BUTTONS   │
       ANC_DATA_MCU ──────┘ │ └──────── ANC_ID ◄─────────────┐   │
       I2C_SDA/SCL ◄────────┘                                │   │
            │                                                │   │
            ├──► S5 DISPLAY                                  │   │
            │                                                │   │
            └──► S4 I2C_BUFFER ──ANC_SDA/SCL──────────────►┐ │   │
                                                           │ │   │
 VBUS ─► S2 ANC_POWER ──ANC_5V / ANC_3V3─────────────────► S7 ANC_CONNECTOR (J1)
 ANC_EN ─►    │  └──ANC_FAULT_n ──► S1                     ▲
 VBUS ─► S3 ANC_DATA_BUFFER ──ANC_DATA─────────────────────┘
```

### 5.2 Global nets (power symbols)

| Net | Source | Used by |
|---|---|---|
| GND | – | all sheets |
| VBUS | S1 (XIAO 5V pin) | S2, S3 |
| +3V3 | S1 (XIAO 3V3 pin) | S2 (FAULT pull-up), S4, S5, S6, S7 (ID pull-up) |
| ANC_5V | S2 | S7 |
| ANC_3V3 | S2 | S4 (board-side pull-ups), S7 |

Add a PWR_FLAG on VBUS, +3V3, ANC_5V, ANC_3V3 and GND, so that ERC passes on rails sourced by the module or by a switch.

### 5.3 Hierarchical signal nets

| Net | Driven by | Received by | Notes |
|---|---|---|---|
| ANC_EN | S1 (GP1) | S2 (U2 EN), S3 (U5 OE), S4 (U6 EN) | 10 kΩ pull-down R2 lives in S2 |
| ANC_FAULT_n | S2 (U2 FAULT) | S1 (GP26) | open-drain; pull-up R3 in S2 |
| ANC_DATA_MCU | S1 (GP0) | S3 (U5 A) | 3.3 V |
| ANC_DATA | S3 (via R4) | S7 (J1-11) | 5 V |
| I2C_SDA, I2C_SCL | S1 (GP6/GP7) ↔ | S4, S5 | host bus; pull-ups R6/R7 in S4 |
| ANC_SDA, ANC_SCL | S4 (U6 B side) ↔ | S7 (J1-7/5) | board bus; pull-ups R8/R9 in S4 |
| ANC_ID | S7 (R29 / J1-9) | S1 (GP27) | analogue |
| BTN_ADC | S6 | S1 (GP28) | analogue |
| AUX1_MCU … AUX4_MCU | S1 (GP3, GP2, GP4, GP29) ↔ | S7 (via R30–R33) | 3.3 V, bidirectional |

### 5.4 Sheet definitions

**S1 – MCU** (`mcu.kicad_sch`)
- Contents: U1 XIAO RP2040 (castellated footprint).
- Function: processor and USB, and the source of VBUS and +3V3.

| Port | KiCad type | Net | Connects to |
|---|---|---|---|
| 5V pin | power out | VBUS | S2, S3 |
| 3V3 pin | power out | +3V3 | S2, S4, S5, S6, S7 |
| D7 / GP1 | output | ANC_EN | S2, S3, S4 |
| D0 / GP26 | input | ANC_FAULT_n | S2 |
| D6 / GP0 | output | ANC_DATA_MCU | S3 |
| D4 / GP6 | bidirectional | I2C_SDA | S4, S5 |
| D5 / GP7 | bidirectional (open-drain; clock stretching) | I2C_SCL | S4, S5 |
| D1 / GP27 | input (analogue) | ANC_ID | S7 |
| D2 / GP28 | input (analogue) | BTN_ADC | S6 |
| D10 / GP3 | bidirectional | AUX1_MCU | S7 |
| D8 / GP2 | bidirectional | AUX2_MCU | S7 |
| D9 / GP4 | bidirectional | AUX3_MCU | S7 |
| D3 / GP29 | bidirectional | AUX4_MCU | S7 |

**S2 – ANC_POWER** (`anc_power.kicad_sch`)
- Contents:
  - U2 TPS2553 and R1 (RILIM 71.5 kΩ)
  - R2 (EN pull-down 10 kΩ) and R3 (FAULT pull-up 10 kΩ)
  - U4 XC6206 LDO
  - C1 and C8 (input), C6 and C11 (ANC_5V output), C9 and C10 (LDO).
- Function: switched, current-limited ANC_5V with an overcurrent flag, and the ANC_3V3 derived from it (PWR-03 to PWR-08).

| Port | KiCad type | Net | Connects to |
|---|---|---|---|
| VBUS | power in | VBUS | S1 |
| +3V3 | power in | +3V3 | S1 (FAULT pull-up) |
| ANC_EN | input | ANC_EN | S1 |
| ANC_FAULT_n | output (open-drain) | ANC_FAULT_n | S1 |
| ANC_5V | power out | ANC_5V | S7 |
| ANC_3V3 | power out | ANC_3V3 | S4, S7 |

**S3 – ANC_DATA_BUFFER** (`anc_data.kicad_sch`)
- Contents: U5 74AHCT1G126, C2, R4 (220 Ω series), R5 (10 kΩ pull-down, on the connector side of R4).
- Function: 3.3 V → 5 V level shift, tri-stated whenever ANC_EN is low (ANC-IF §5.2).

| Port | KiCad type | Net | Connects to |
|---|---|---|---|
| VBUS | power in | VBUS | S1 (U5 VCC) |
| ANC_EN | input | ANC_EN | S1 (U5 OE) |
| ANC_DATA_MCU | input | ANC_DATA_MCU | S1 |
| ANC_DATA | output (tri-state) | ANC_DATA | S7 |

**S4 – I2C_BUFFER** (`i2c.kicad_sch`)
- Contents:
  - U6 TCA9517A, with C3 and C4
  - R6 and R7: host-side pull-ups, 4.7 kΩ to +3V3
  - R8 and R9: board-side pull-ups, 4.7 kΩ to ANC_3V3
  - test pads TP1 SDA, TP2 SCL, TP3 GND and TP4 +3V3 (CTL-07).
- Function: host I²C pull-ups, and an isolating buffer to the ANC connector (ANC-IF §5.3).
- Wiring: A side = host, B side = connector; VCCA = VCCB = +3V3.

| Port | KiCad type | Net | Connects to |
|---|---|---|---|
| +3V3 | power in | +3V3 | S1 |
| ANC_3V3 | power in | ANC_3V3 | S2 (B-side pull-ups) |
| ANC_EN | input | ANC_EN | S1 (U6 EN) |
| I2C_SDA | bidirectional | I2C_SDA | S1, S5 |
| I2C_SCL | bidirectional | I2C_SCL | S1, S5 |
| ANC_SDA | bidirectional | ANC_SDA | S7 |
| ANC_SCL | bidirectional | ANC_SCL | S7 |

**S5 – DISPLAY** (`display.kicad_sch`)
- Contents: U7 XL9555 (A0–A2 to GND → 0x20; INT not connected), C5, LED1–LED16, R10–R25 (820 Ω).
- Function: 2-digit, 16-segment static red display (DSP-01 to DSP-B5).
- Wiring: LEDs are wired from +3V3 → R → LED anode, with the cathode to the expander pin (active-low sink).
- **Pin mapping.** Both digits use the **same bit order**, so firmware needs one 8-entry segment table for both. Port 0 drives digit 1 and port 1 drives digit 2. The order was chosen to make the PCB easier to route:

  | Port bit | Segment | Digit 1: U7 pin, LED | Digit 2: U7 pin, LED |
  |---|---|---|---|
  | 0 | f | P0_0 = 4, LED6 | P1_0 = 13, LED14 |
  | 1 | e | P0_1 = 5, LED5 | P1_1 = 14, LED13 |
  | 2 | a | P0_2 = 6, LED1 | P1_2 = 15, LED9 |
  | 3 | g | P0_3 = 7, LED7 | P1_3 = 16, LED15 |
  | 4 | d | P0_4 = 8, LED4 | P1_4 = 17, LED12 |
  | 5 | b | P0_5 = 9, LED2 | P1_5 = 18, LED10 |
  | 6 | c | P0_6 = 10, LED3 | P1_6 = 19, LED11 |
  | 7 | DP | P0_7 = 11, LED8 (Hz) | P1_7 = 20, LED16 (%) |

  Bit masks for the digits 0–9, with active-high segments (invert for the active-low expander outputs): 0 = 0x77, 1 = 0x60, 2 = 0x3E, 3 = 0x7C, 4 = 0x69, 5 = 0x5D, 6 = 0x5F, 7 = 0x64, 8 = 0x7F, 9 = 0x7D.

  The net names (SEG1_A … SEG2_DP) always name the segment, not the pin.

| Port | KiCad type | Net | Connects to |
|---|---|---|---|
| +3V3 | power in | +3V3 | S1 |
| I2C_SDA | bidirectional | I2C_SDA | S1, S4 |
| I2C_SCL | input | I2C_SCL | S1, S4 |

**S6 – BUTTONS** (`buttons.kicad_sch`)
- Contents: SW1, SW2, R26 (10 kΩ pull-up), R27 (10 kΩ, BTN1), R28 (4.7 kΩ, BTN2), C7 (100 nF).
- Function: two-button resistor ladder on one ADC input (UI-02).

| Port | KiCad type | Net | Connects to |
|---|---|---|---|
| +3V3 | power in | +3V3 | S1 |
| BTN_ADC | output (analogue) | BTN_ADC | S1 (GP28) |

**S7 – ANC_CONNECTOR** (`anc_connector.kicad_sch`)
- Contents:
  - J1, the 2×8 pin header (hand-fit)
  - U8 and U9 SRV05-4 ESD arrays (VCC pins not connected)
  - R29: ID pull-up, 10 kΩ 1 %
  - R30–R33: AUX series resistors, 1 kΩ
  - R34–R37: AUX pull-downs, 4.7 kΩ, **DNP**. These are an RP2350 A2-stepping option only (erratum E9, CTL-09); place them between the MCU pin and R30–R33.
- Function: the ANC-IF rev 1.6 host connector, with ESD protection on every signal pin (IF-E50/E51).
- Placement: put the ESD arrays and R30–R33 close to J1.

| Port | KiCad type | Net | Connects to | J1 pin |
|---|---|---|---|---|
| ANC_5V | power in | ANC_5V | S2 | 15, 16 |
| ANC_3V3 | power in | ANC_3V3 | S2 | 13 |
| +3V3 | power in | +3V3 | S1 (R29) | – |
| ANC_DATA | input | ANC_DATA | S3 | 11 |
| ANC_SDA | bidirectional | ANC_SDA | S4 | 7 |
| ANC_SCL | bidirectional | ANC_SCL | S4 | 5 |
| ANC_ID | output (analogue) | ANC_ID | S1 (GP27) | 9 |
| AUX1_MCU … AUX4_MCU | bidirectional | AUX1–4_MCU | S1 | AUX1 4, AUX2 2, AUX3 1, AUX4 3 (via R30–R33) |
| GND | power | GND | – | 6, 8, 10, 12, 14 |

ESD coverage:
- U9: DATA, ID, ANC_SDA, ANC_SCL
- U8: AUX1–AUX4 (connector side of R30–R33).

### 5.5 Component allocation summary

| Sheet | Components |
|---|---|
| S1 MCU | U1 |
| S2 ANC_POWER | U2, U4, R1–R3, C1, C6, C8–C11 |
| S3 ANC_DATA_BUFFER | U5, R4, R5, C2 |
| S4 I2C_BUFFER | U6, R6–R9, C3, C4, TP1–TP4 |
| S5 DISPLAY | U7, C5, LED1–16, R10–R25 |
| S6 BUTTONS | SW1, SW2, R26–R28, C7 |
| S7 ANC_CONNECTOR | J1, U8, U9, R29, R30–R33, R34–R37 (DNP) |

## 6. Open items
1. ANC connector part selection and mechanical position (see ANC-IF open items).
2. Enclosure design: the 3D-printed base that holds the baseplate strip (BASE-03) and the S100 model.
3. Final button function mapping.
4. Red LED part selection, resistor value from the prototype, segment-mask method.
5. Check XL9555 behaviour on the prototype (power-up state, sink current) against DSP-B1–B3.
6. Confirm the RILIM value against the TPS2553 IOS equations.
7. Controller BOM: see `doc/controller-bom.md`.
8. Baseplate receptacle part: confirm that the chosen 2×8 2.0 mm female header mates with the PZ200-2-08-W pins at the right height (drawing check, then a test fit) – BASE-04.
9. ~~JLC panel limits for one combined panel – PNL-01.~~ Closed: two panels (v0.21).
10. ~~Tree R1 part number – TREE-05.~~ Closed: 0805W8F1101T5E, C17375 (v0.21).

# Controller PCB layout notes

These notes cover the S100 Tree controller carrier board, `controller.kicad_pcb`. They record the layout decisions and the reasons for them, the routing plan, and what is still open. The system spec is [doc/s100-tree-system-spec.md](../doc/s100-tree-system-spec.md). The connector pinout is set by [doc/anc-interface-spec.md](../doc/anc-interface-spec.md) (ANC-IF rev 1.7).

## Board

| Item | Value |
|---|---|
| Name | **S100-Mini**, Issue 0. The board title block and every schematic sheet carry both. |
| Top-side marking | F.SilkS, in the group `Side 1 marking`. It is the stock ESD-susceptibility logo (`Symbol:ESD-Logo_6.6x6mm_SilkScreen`, reference LOGO1) centred at (110.0, 139.0), with "Side 1" under it. It sits in the open area above the XIAO and right of the power block, and is placed clear of pads, courtyards and via holes. LOGO1 is board-only and excluded from the BOM and position files. |
| Bottom-side art | B.SilkS, in the group `S100-Mini bottom art`, in the clear area above TP1–TP3 (y 101–125.4). It reads correctly when viewed from the bottom. From top to bottom:<ul><li>a three-row zig-zag band like the S100 display bezel, with a rule underneath;</li><li>a knockout name plate: a solid silk block with "S100-Mini" cut out of it, like the drive's model label;</li><li>"Issue 0" and "Side 2", one at each end of the line as seen from below;</li><li>a rule, then "Luke Orehawa ©2026".</li></ul>Each text item is nudged to keep its strokes off via holes, because fab clears silk around holes. Only two vias fall inside the name-plate letters. When you change the issue, edit the "Issue 0" text and keep it clear of vias. |
| Outline | 30 × 70 mm, portrait. Edge.Cuts runs from x 100.425 to 130.425 and y 96.3 to 166.3 mm. **Corners have a 1.5 mm radius**, larger than the rounded inside corners a printed pocket gets from the nozzle, so the board seats fully without the corners binding. |
| Locator notch | **Right edge, y 157.5–160.0 (2.5 mm tall), 1.5 mm deep** (inner wall at x 128.925). All four corners have a 0.5 mm radius, which suits JLCPCB's ≥ 1.0 mm router bit.<ul><li>A matching rib on the enclosure engages the notch. It holds the board against the insertion and removal force on J1, which acts along y.</li><li>It sits just above J1, so that force goes straight into the rib rather than through the rest of the board.</li><li>Suggested rib: about 2.2 mm tall × 1.3 mm deep, which leaves about 0.15 mm clearance per side for printing tolerance.</li><li>Keep copper and AUX routing at x ≤ 128.4 beside the notch (0.5 mm edge clearance).</li></ul> |
| Mask / diffuser holes | **H1 and H2:** drilled Ø 2.5 mm non-plated holes for the 3D-printed segment mask and diffuser to locate on.<ul><li>They use the project footprint `controller:LocatingHole_2.5mm_NPTH`, with a courtyard of r 1.5 mm. KiCad's stock M2.5 mounting hole has an r 2.75 mm courtyard for a screw head, which would overlap LED8 and R26.</li><li>Positions: H1 is top-left at (105.0, 99.0), just left of LED8. H2 is bottom-right of the display and key cluster at (126.6, 108.5), below SW2. It was moved from (121.3, 107.7) to clear the path from R18–R25 up to digit 2.</li><li>They are board-only: no schematic symbol, and excluded from the BOM and position files.</li><li>Drilled holes register to the copper better than routed outline cutouts.</li><li>Pegs about 2.2 mm across give a snug fit (see doc/enclosurenotes.md).</li><li>Copper is kept at least 0.5 mm away. C5's GND via sits below C5 for this reason.</li></ul> |
| Stack-up | 2 layers, 1.6 mm, 1 oz copper. Do not order 2 oz: it raises JLCPCB's minimum track and space to 0.16 mm and breaks the fine-pitch rules below. |
| Assembly | JLCPCB Economic PCBA, single-sided, all SMD parts on the top. |
| Hand-fit after delivery | U1 (XIAO RP2040, bottom side) and J1. Both are excluded from the BOM and the position files, in the schematic and on the board, so JLCPCB's upload sees no BOM/POS mismatch. Neither is DNP. U1's footprint type is SMD. Order both separately. TP1–TP3 (bare bottom-side pads) are also excluded from the BOM and position files. |
| Fiducials | **FID1 at (102.25, 101.65) and FID2 at (128.25, 155.85)**, top side, diagonally opposite, for the 0.65 mm-pitch U6/U7 and the 0402 LEDs.<ul><li>Footprint `Fiducial:Fiducial_1mm_Mask2mm`: a 1 mm copper dot in a 2 mm mask opening, with a 1.0 mm pad clearance so a 1.5 mm radius stays bare.</li><li>Board-only: no schematic symbol, and excluded from the BOM and position files.</li></ul> |
| Look | Modelled on the front panel of an industrial motor inverter (drive). A 2×2 button cluster sits at the top right: SW1/SW2 are the real buttons in the right column, and the left column holds two dummy buttons moulded into the cover. The two digits are right-aligned against the cluster, with the unit-indicator row (Hz … %) above them. |

## Design rules

The default netclass is 0.2 mm track and 0.2 mm clearance. Board setup allows tracks down to 0.15 mm.

`controller.kicad_dru` has no local exceptions, so every copper gap is at least 0.2 mm. This matches the pad-to-track minimum flagged by JLCPCB's DFM check.

The earlier `ESD SOT-23-6 channel` rule (0.15 mm next to U8/U9) has been removed. There is only 0.955 mm between the pad rows, which fits **one** 0.2 mm track at 0.2 mm clearance, not two. So:

- U8's AUX3 now runs down the centre of the channel (x 124.4), about 0.375 mm from each pad row, and enters pin 3 from the right.
- U8's AUX1 right-hand lane moved from x 126.45 to x 126.55, 0.25 mm from pins 4 and 5.

The earlier `U6 VSSOP pitch` rule has been removed. U6 now uses `controller:VSSOP-8_3x3mm_P0.65mm_PadW0.45`, a copy of the stock `Package_SO:VSSOP-8_3x3mm_P0.65mm` with pads narrowed from 0.50 to 0.45 mm, which matches TI's DGK land pattern. The pads now sit 0.20 mm apart, which meets the default clearance. More importantly, it leaves room for a solder-mask web between pins: about 0.1 mm after JLCPCB's mask expansion, against the 0.15 mm gap before, which left no mask at all. The footprint lives in the project library, so "Update footprints from library" keeps the narrow pads.

This rule is within JLCPCB's 2-layer standard capability at 1 oz: track width and space 0.10 mm minimum. J1's annular ring is about 0.26 mm, against a 0.18 mm minimum.

No track passes between J1's pads with the rev 1.7 pinout. The earlier `J1 pad gap` rule has been removed.

## Placement

From top to bottom:

1. **Display and keys (S5, S6):**
   - LED1–LED16 are 0402 parts (TUOZHAN TZ-P2-0402RTIA1-0.45T, C779449) with 820 Ω resistors. They form two compact digits, each 3.2 × 5.6 mm between segment centres, on a 4.8 mm pitch. LED8 and LED16 are the unit indicators above the digits.
   - **LED resistors R10–R25:**
     - They form two identical blocks, mirrored about U7's centre line: R10–R17 for digit 1 on the left, R18–R25 for digit 2 on the right.
     - Each block has 4 resistors in each of two rows, on a 1.9 mm pitch. The upper row is at y 113.6 and the lower row at y 117.2.
     - The lower row is offset +0.95 mm (half a pitch). This lets the upper row's +3V3 stubs run up between the lower-row resistors, and the lower row's LED lines run up between the upper-row resistors, without crossing.
     - Left block slots: upper row at x 103.0, 104.9, 106.8 and 108.7; lower row at x 103.95, 105.85, 107.75 and 109.65. The resistors are placed to suit the digit 1 routing, not in reference order: upper row R17, R10, R16, R13; lower row R15, R14, R11, R12 (left to right). Each resistor still feeds its own LED: R10 → LED1, R11 → LED2 and so on.
     - Right block slots: upper row at x 122.6, 124.5, 126.4 and 128.3; lower row at x 123.55, 125.45, 127.35 and 129.25. Placed to suit the digit 2 routing: upper row R22, R23, R18, R19; lower row R21, R24, R20, R25 (left to right). Each resistor still feeds its own LED: R18 → LED9 … R25 → LED16.
     - All are at 90°, with the +3V3 pad (pad 1) at the bottom.
     - LED1, LED4, LED7 and LED8 are rotated 180° so their cathodes face the U7 side; digit 2's LEDs keep their orientation. Both U7 ports use the same segment order (bit 0–7 = f, e, a, g, d, b, c, DP), chosen for routing. See the S5 pin-mapping table in the system spec (v0.18), which firmware must use.
   - U7 and C5 sit to the right of the resistors.
   - SW1 and SW2 are XUNPU TS-1088-AR02016 switches (C720477, Basic, 3.9 × 2.9 mm, 2.0 mm high). They are stacked at x 127.0, y 101.17 and 105.17, a 4.0 mm pitch, against the right edge.
   - The dummy buttons (cover only, no copper) complete the 2×2 cluster at x 123.0. Their r 1.5 mm outlines are on User.Comments. Keep tall parts out from under them.
   - The digits are right-aligned to the cluster: digit centres at x 113.73 and 118.53, y 103.17, about 0.9 mm clear of the dummy buttons.
   - LED16 (%) is above the right digit. LED8 (Hz) is 12 mm to its left, which leaves room on the filter for an "Hz V A rpm %" row.
   - The R26–R28/C7 button ladder sits in a row right of U7, under the right resistor block: R26 (124.0), R27 (125.6), R28 (127.2) and C7 (128.8), all at y 121.9. R26 is at 270° so its +3V3 pad faces the rail above. It was moved from under the switches, along with H2, so that R18–R25 have a clear top-copper path up to digit 2. R27 and R28 connect to SW1 and SW2 at the top right, so those two lines need a bottom-layer hop.
2. **I²C buffer:** U6 at (116.3, 128.8), with R6 (121.0), R7 (122.6) and C4 (125.8) beside it at y 128.8.
   - **C3 (100 nF) decouples U6.** It sits directly above U6 at (116.3, 126.21), rotated 180°, just clear of U6's courtyard. Its +3V3 pad ties into U6's pin 8 supply track about 1.5 mm from the pin. Its GND pad drops to a via under U6's body at (115.525, 127.45).
   - U6's reference label sits below the chip, clear of C3.
3. **U1, the XIAO RP2040:**
   - It is on the **bottom side**, rotated so the USB-C connector leaves the left edge (CTL-04). Its power pads are at the bottom left: VBUS (pad 14) at (103.0, 150.5), GND (13), 3V3 (12).
   - The top copper above it is free and holds parts of the power block and the signal chain.
   - **The XIAO footprint has a no-via keepout over the whole module area:** x 100.0–121.1, y 133.0–151.3. Tracks are allowed on both layers, but every via must sit outside it. A U1 pad that needs a via therefore runs on bottom copper to just above the top pad row (y ≤ 132.4) or just below the bottom row (y ≥ 152.2).
   - It is hand-soldered after delivery. The Assembly field says so.
4. **R30–R37 (AUX series resistors and DNP pull-downs):** they stay at the top right, x 122–128, y 137–144.
5. **Power block (S2, S3 supply), bottom left.** It sits between the XIAO's power pads and J1's supply pins 13–16:

   | Part | Position | Role |
   |---|---|---|
   | U2 | (104.0, 147.0), 90° | ANC_5V switch. IN and OUT are both on the left. |
   | C1, C8 | (104.2, 150.2), (104.2, 151.8) | VBUS input caps, on the VBUS line |
   | C11, C6 | (102.45, 140.43), (102.45, 143.4), both 90° | ANC_5V output caps. They run parallel to the left edge, with the ANC_5V pad at the bottom, so panel break-out flex doesn't load them across their length. C6 (100 nF) is nearest U2 pin 6. Courtyard to edge is 1.3 mm and pad to edge 1.6 mm (it was 0.3 mm). |
   | R1 | (104.5, 143.3) | ILIM |
   | R2 | (106.6, 145.0) | EN pull-down |
   | R3 | (103.6, 130.3), 0° | FAULT pull-up. It sits above the module, next to the U1 pad-1 via and the +3V3 vias. |
   | U5, C2 | (108.4, 151.0) 180°, (108.9, 154.4) | DATA buffer on VBUS |
   | U4, C9, C10 | (107.0, 157.6) 180°, (103.4, 157.6), (110.3, 157.9) | ANC_3V3 LDO |

6. **Signal chain above J1:**
   - R4 (114.9, 147.5) and R5 (114.3, 152.0) carry DATA.
   - R29 (115.6, 138.0) is the ID pull-up. Its ID pad drops straight into U9's channel.
   - R8 and R9 are the ANC-side I²C pull-ups. They sit side by side at (118.0, 150.2) and (119.6, 150.2), both at 90°, with their ANC_3V3 pads at the bottom. Those pads are linked and go down to a via at (118.8, 152.5), just outside the XIAO keepout. Their SDA and SCL pads are at the top (y 149.4).
   - U9 (116.4, 155.5) carries DATA, ID, SDA and SCL. U8 (124.4, 155.5) carries AUX1–AUX4.
7. **J1:**
   - HCTL PZ200-2-08-W (C2906014), a 2×8 right-angle unshrouded pin header on 2.0 mm pitch. Footprint `controller:PinHeader_2x08_P2.00mm_Horizontal_HCTL_PZ200` (outline from KiCad's stock 2×08 2.00 mm horizontal header; body silkscreen clipped 0.25 mm inside the edge).
   - It sits at (116.4, 162.3), rotated 180°. Pin 1 is at the right, and the odd row is the inner row.
   - Its pins run from x 109.4 (pins 15/16) to 123.4 (pins 1/2). The plastic body (y 164.7–166.4) sits on the bottom edge, overhanging it by about 0.1 mm; the pins overhang it by about 4.3 mm.
8. **Bottom side:** TP1–TP3 test pads, which have no assembly cost.

## J1 pinout (ANC-IF rev 1.7) on this board

| x (mm) | 109.4 | 111.4 | 113.4 | 115.4 | 117.4 | 119.4 | 121.4 | 123.4 |
|---|---|---|---|---|---|---|---|---|
| Inner row (odd) | 15 ANC_5V | 13 ANC_3V3 | 11 DATA | 9 ID | 7 SDA | 5 SCL | 3 AUX4 | 1 AUX3 |
| Outer row (even) | 16 ANC_5V | 14 GND | 12 GND | 10 GND | 8 GND | 6 GND | 4 AUX1 | 2 AUX2 |

- **Power** sits at the left end, next to the power block.
- **Signals:** every signal except AUX1 and AUX2 is on the inner row and is reached from directly above.
- **GND:** the GND pins are through-hole and join the bottom pour without any routing.

## Power rail sizing

Each rail is sized for **twice its worst-case current**. The minimum width keeps the temperature rise at 10 °C or less at that doubled current (IPC-2221, outer layer, 1 oz). The ideal width also keeps the voltage drop small and gives a stiffer supply. Use the ideal width wherever it fits. Drop to the minimum only for short necks, such as between pads or in a congested lane.

| Net (segment) | Worst case | Design current (2×) | Ideal width | Min width | Vias (0.3 mm drill / 0.6 mm pad) |
|---|---|---|---|---|---|
| VBUS (U1 pad 14 → U2 IN, U5) | 0.45 A: U2 at its maximum trip (0.42 A), plus U5 and the DATA load | 0.9 A | 0.8 mm | 0.3 mm | **2** at the bottom-to-top transition (1 is the minimum) |
| ANC_5V (U2 OUT → J1 15/16, U4 IN) | 0.42 A: U2 constant-current limit, including the ANC_3V3 feed | 0.85 A | 0.8 mm | 0.3 mm | None planned. If one is ever needed, use 2. |
| ANC_3V3 (U4 OUT → C10 → J1 13) | 0.1 A (ANC-IF §5.1). Under a fault, U2 caps it at 0.42 A. | 0.2 A | 0.5 mm | 0.25 mm | None planned. If needed, use 2 (1 minimum). |
| ANC_3V3 branch (J1 13 → R8/R9) | 1.4 mA (two 4.7 kΩ pull-ups) | – | 0.25 mm | 0.15 mm | 2: a bottom hop from (111.4, 153.6) to (118.8, 152.5) |
| +3V3 trunk (U1 pad 12 → U6, U7, LED resistor rows) | About 40 mA: 28 mA of LEDs, U6 5 mA, U7, the pull-ups and the ladder. This excludes the RP2040, which draws inside the module. | 0.1 A | 0.4 mm | 0.2 mm | **2**, at (101.3, 131.3) and (101.3, 132.3), above the module (1 is the minimum) |
| +3V3 branches (to each IC and resistor) | ≤ 5 mA each | – | 0.25 mm | 0.15 mm | – |
| GND | 0.45 A of ANC return, J1 → U1 pad 13 | 0.9 A | Solid B.Cu pour | – | 1 per SMD GND pad or cluster, outside the XIAO keepout. J1 GND pins and U1 pad 13 join the pour directly. |
| Signals (DATA, I²C, AUX, ID, EN, FAULT) | ≤ 20 mA (a shorted DATA through 220 Ω) | – | 0.2 mm | 0.15 mm | 1 per MCU-side line (U1 is on the bottom) |

**Basis for the numbers:**

- **Heating:**
  - IPC-2221 widths for a 10 °C rise on 1 oz outer copper are 0.03 mm at 0.2 A, 0.12 mm at 0.5 A, 0.30 mm at 1 A and 0.78 mm at 2 A.
  - So below about 0.3 A the fab minimum and the voltage drop set the width, not heating.
- **Drop:**
  - 1 oz copper has a sheet resistance of about 0.5 mΩ per square.
  - The ANC_5V route from U2 to J1 is about 25 mm long. At 0.8 mm wide it is about 15 mΩ, a 6 mV drop at 0.42 A. At 0.3 mm it is about 41 mΩ, a 17 mV drop.
  - The TPS2553 switch adds about 85 mΩ (36 mV).
  - The total stays far above the 4.40 V minimum at J1 as long as VBUS is at least 4.75 V.
- **Vias:**
  - A 0.3 mm via with JLCPCB's nominal 18–20 µm plating is about 1.6 mΩ and carries roughly 1 A at a 10 °C rise.
  - One via is therefore enough on every rail. Two on VBUS and +3V3 halve the drop and cover a weak barrel.
  - 0.3 / 0.6 mm is the project default and within JLCPCB's standard 2-layer capability.
- **Necking at pads:**
  - SOT-23 pads are about 0.6 mm wide, so neck the 0.8 mm tracks down to the pad width within about 0.5 mm of the pad.
  - A neck that short has no thermal effect.
  - Never run a 0.8 mm track alongside a 0.95 mm-pitch pin row.
- **Thermal, U4:**
  - XC6206, SOT-23-3. It dissipates (5.0 − 3.3) V × 0.1 A = 0.17 W at full ANC_3V3, roughly 40 °C above ambient on minimum copper.
  - Give its VIN and VOUT pads at least 0.5 mm of copper, and its GND pad a via next to the pad.
- **Thermal, U2:**
  - With its output shorted, U2 holds 0.42 A and dissipates about 2 W until its thermal shutdown or firmware drops EN (FLT-01).
  - Keep the IN and OUT copper full width as close to the pins as the necking allows, and put a GND via at pin 2.
- **Netclasses (in `controller.kicad_pro`):**
  - `PWR` (VBUS, ANC_5V): 0.8 mm track, 0.2 mm clearance, 0.3/0.6 mm via
  - `PWR_LO` (ANC_3V3, +3V3): 0.4 mm track, 0.2 mm clearance, 0.3/0.6 mm via
  - The router starts at these widths. Necks and branches are drawn narrower by hand, and DRC checks them only against the 0.15 mm board minimum.

## Power routing (as built)

The whole board is routed. DRC with schematic parity shows 0 violations, 0 warnings and 0 unconnected items, and ERC is clean.

**Ground:**
- There are two GND pours: `GND_BOTTOM` on B.Cu and `GND_TOP` on F.Cu. Both have 0.25 mm clearance and 0.5 mm thermal-relief gaps and spokes.
- Stitching vias tie the two pours together around the board, outside the XIAO keepout. The board has 186 vias, 111 of them GND.

**Vias near pads:** no via sits in a pad, and every via is at least 0.2 mm from any pad edge. JLCPCB's mask expansion would otherwise expose the edge of a tented via's ring next to the pad, and solder would wick away from the joint.

**Routing style:**

- **No 90° bends.** Every right-angle corner is a 45° chamfer: legs up to 1.0 mm on 0.4 mm and wider tracks, 0.5 mm on narrower ones, shorter where the space is tight. The only right-angle junctions left are inside pads, where two tracks meet at a pad centre.
- **Pad entries:**
  - Each track enters a pad straight and centred, along the pad's axis. Where a route arrives diagonally, it straightens out before the pad edge, so no track meets a pad at its corner.
  - Each track is no wider than the side of the pad it enters.
- **Balanced passive pads.** The power copper on a passive's pad stays close to the copper on its GND side, to avoid tombstoning:
  - VBUS runs through C8 and C1 at 0.6 mm, against 0.3 mm GND.
  - C11 and C6 each sit on their own 0.5 mm stub off the 0.8 mm ANC_5V trunk, so the trunk current doesn't flow through them.

| Net | Widths | Path |
|---|---|---|
| VBUS | 0.8 at the vias, 0.6 trunk, 0.5 branch | U1 pad 14 → bottom copper straight down to two vias at (102.6, 153.8) and (103.6, 153.8) → 0.6 mm trunk straight up x 103.05, through C8 and C1, into U2 pin 1. A 0.5 mm branch along y 153.8 feeds U5 pin 5 from below, and C2 through a 45° jog and a horizontal lead-in. |
| ANC_5V | 0.8 trunk, 0.5 cap stub, 0.5 branch | U2 pin 6 → left to the trunk at x 101.425. The trunk runs down to J1 pin 15 (y 161.3) and, through a 45° corner, pin 16 (y 163.3). The trunk also runs up from the U2 tap to y 141.2, and C6 and C11 each hang off it on a short 0.5 mm stub. A 0.5 mm branch at y 158.4 feeds C9, then U4 pin 3 through a 45° jog and a horizontal lead-in. |
| ANC_3V3 | 0.5 to J1, 0.25 to the pull-ups | U4 pin 2 → C10 → down x 111.4 → J1 pin 13. A 0.25 mm branch goes up x 111.4 to a via at (111.4, 153.6). Bottom copper then runs along y 153.6 to a via at (118.8, 152.5), which feeds R8 and R9. The hop sits below the pad row and outside the keepout. Return current from J1's GND pins to U1 pad 13 passes to its lower left, so the hop doesn't cut it. |
| +3V3, source | 0.4 | U1 pad 12 → bottom copper up to y 148.6, left along it, then up the left edge at x 101.3 (under the module, tracks only) → two vias at (101.3, 131.3) and (101.3, 132.3), just above the module. |
| +3V3, distribution | 0.4 trunk, rails and LED stubs; 0.25 branches | Top copper: up x 101.3 (with a spur to R3) to a **corridor along y 124.8**, from x 101.3 to 127.2, between U7 and U6. Taps off the corridor: <ul><li>the two LED resistor blocks, routed identically: a feed up an upper-row column (x 106.8 on the left, x 122.6 on the right) to a rail at y 119.0 under the lower row. Stubs go down to the lower-row pads and up between them to the upper-row pads, and each rail ends in 45° corners into its outer resistors.</li><li>U6 pins 1 and 8 from above</li><li>R29, under the U6 body at x 116.6</li><li>U7 pin 24, under the U7 body at x 116.35, then on up to C5</li><li>R26, by a short stub down from the right rail</li><li>down x 127.2 to the R6, R7, C3 and C4 row along y 129.6</li></ul> |

**GND vias** (0.3/0.6 mm, all outside the XIAO keepout):

| Location | Serves |
|---|---|
| (104.985, 152.775) and (105.9, 152.75) | C1 and C8. These also take U2 pin 2. |
| (102.725, 132.225) | C6, C11 and R1, through one 0.3 mm top-copper spine up x 103.3 to just above the module |
| (106.725, 132.425) | R2, by a track straight up x 106.725 |
| (109.675, 155.6) | C2. It also takes U5 pin 3, which reaches C2 under the U5 body. |
| (103.4, 155.6) | C9 |
| (109.1, 159.6) | U4 and C10 |
| (113.0, 152.9) | R5 |
| (114.05, 155.5) | U9 pin 2, 0.25 mm from the pad |
| None | U8 pin 2 joins nearby GND copper with a short top-layer track. Its old via touched the pad. |
| (114.2, 130.75) | U6 |
| (115.3, 115.625), (117.45, 116.6), (115.2, 121.8) | U7 pins 2/3, 21 and 12, under the body |
| (120.5, 111.6) | C5, from below (the bottom-right mask hole is above it) |
| (115.525, 127.45) | C3, under U6's body |
| (125.0, 126.95) | C4 |
| (124.82, 103.17) | SW1 and SW2 |
| (128.8, 120.0) | C7 |

R34–R37 (the DNP AUX pull-downs, CTL-09) are routed, with their GND pads tied in. They are deliberately DNP.

**Consequences for signal routing:**

- The +3V3 corridor (y 124.8) and the block feeds (x 106.8 and 122.6) are on top copper. I²C_MCU (to U7 pins 22 and 23, and R6/R7), BTN_ADC (to the ladder) and anything else crossing them must hop on bottom copper.
- **DATA:** reaches R5 pad 1 from the right. The R5 GND track and via occupy the left side.
- **ANC_SCL:** taps R9's top pad from the right, at x ≈ 120.6 (R9 moved to x 119.6).
- **FAULT:** U1 pad 1 → via at about (103.0, 132.3) → R3 pad 2 is right there. The line on to U2 pin 4 runs down x 105.5, between R1 and R2.
- **MCU-side signal vias** sit outside the module outline (see U1 above). Where a line has to cross the module, it does so on bottom copper.

## Routing the ANC connector signals (J1, U8, U9)

**Every protected signal passes over its TVS pin on its way to J1, with no stubs and no vias.** For each SOT-23-6, the four tracks come down from above in a fixed order:

- **Left side:** enters pin 1 from above, leaves to the left, and runs down the left of the package.
- **Under the body, left track:** enters pin 3's inner edge and leaves from its bottom.
- **Under the body, right track:** enters pin 4's inner edge.
- **Right side:** passes pin 6 on the right of the package.

| TVS pin | U9 | U8 | Lands on J1 |
|---|---|---|---|
| 1, left side | DATA | AUX4 | U9: pin 11 from above (lane x ≈ 113.6). U8: pin 3 from above (lane x ≈ 121.6). |
| 3, under body, left | ID | AUX3 | U9: pin 9 straight down. U8: pin 1. |
| 4, under body, right | SDA | AUX2 | U9: pin 7 straight down. U8: leaves pin 4's right edge and runs round J1's right end into pin 2. |
| 6, right side | SCL | AUX1 | U9: pin 5 from above (lane x ≈ 120.0). U8: down the right, under J1's body at y ≈ 164.7, up into pin 4. |

- **GND, pin 2:** each needs a via to the bottom pour, between the left-side lane and the pad: about (114.3, 155.5) for U9 and (122.6, 155.5) for U8.
- **VP, pin 5:** left unconnected. This avoids feeding ANC_5V back through the TVS (see the schematic note).
- **Pull-ups:** R8 (SDA) and R9 (SCL) sit side by side, between the SDA lane (x ≈ 116.7) and the SCL lane (x ≈ 120.6). SDA taps R8 from the left and SCL taps R9 from the right.
- **ANC_ID:** R29's ID pad drops into U9's channel. The XIAO's ID pad (U1 pad 2, bottom) joins with one via above the module at about (105.5, 132.3).

### Where each signal comes from

| Signals | Source | Route down to the ESD parts |
|---|---|---|
| DATA | U5 Y (top-left of U5) | Up to y 146.9, right to R4, then down through R5 to U9 pin 1 |
| ID | R29 | Straight down |
| SDA, SCL | U6's right-hand pins | Down to the right of R29; SDA stays left of SCL |
| AUX1–AUX4 | The right pads of R30–R33 | Down the right side, then left. AUX4, from the lowest resistor, turns left first and ends furthest left, which is the order U8 needs. |

The MCU-side lines (EN, FAULT, DATA_MCU, I²C, AUX_MCU) start on the XIAO's bottom-side pads, so each needs one via, placed outside the module keepout.

## Open items

- [x] Add the `PWR` and `PWR_LO` netclasses.
- [x] Route all power rails and the GND vias.
- [x] Route the signals, including the GND pads of R34–R37.
- [x] Add a GND via for every SMD GND pad, a top GND pour, and stitching between the pours.
- [x] Move every via out of pads and at least 0.2 mm from any pad edge.
- [x] Clean up the silkscreen.
  - U1's and J1's outlines are clipped back from pads and the board edge, and U1 has a new pin-1 dot. Both clipped footprints are saved in `controller.pretty`.
  - U1's reference is 1.0 mm high with a 0.15 mm line.
  - LED1–LED16 references are hidden, so white silk doesn't show through the diffuser.
  - The small power-block and signal-chain references are hidden to clear overlaps.
- [x] Exclude U1, J1 and TP1–TP3 from the BOM and position files (hand-fit or bare pads).
- [x] Add two fiducials.
- [x] Move C3 next to U6 for decoupling.
- [x] Move C6 and C11 off the board edge.
- [x] Narrow U6's pads to 0.45 mm so a solder-mask web fits between pins, and drop the `U6 VSSOP pitch` rule.
- [ ] Enclosure:
  - Support the board behind J1 and the USB-C, and under SW1/SW2, which are 0.38 mm from the edge.
  - Leave about 4–5 mm under the board for the XIAO and USB-C, and about 2 mm for J1's pins.
- [ ] U1 on the bottom:
  - Check clearance under the XIAO.
  - Check that the BOOT and RESET buttons can still be reached (CTL-05).
  - Keep exposed copper and untented vias out of the module area (CTL-02).
- [x] `controller-bom.md` reflects the hand-fit XIAO (option E), in v0.9.
- [ ] Before ordering, run JLCPCB's DFM check on the Gerbers.

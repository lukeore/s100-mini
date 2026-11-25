# Controller enclosure notes

These notes give the controller PCB data needed to design the 3D-printed enclosure, the segment mask and the diffuser for the S100 Tree controller. The source of truth is `controller/controller.kicad_pcb`. The PCB layout decisions are recorded in [controller/layoutnotes.md](../controller/layoutnotes.md). If the board changes, re-check the numbers here.

## Coordinate system

- **Origin:** the top-left corner of the board outline's bounding box, viewed from the **top (component) side**.
- **Axes:** +x to the right, +y **down** towards J1. All dimensions are in mm.
- **Converting to KiCad absolute coordinates:** add (100.425, 96.3).
- **Board stack:** Z = 0 is the top copper surface. The bottom surface is at Z = −1.6.

The display and keys are at the top (low y). The ANC connector J1 is at the bottom (y ≈ 70) and plugs in along y. The XIAO module is on the underside.

## Board shape

| Feature | Value |
|---|---|
| Size | 30.0 × 70.0 mm |
| Thickness | 1.6 mm FR-4 |
| Corner radius | **R 1.5 mm** on all four corners. Any pocket corner radius up to 1.5 mm clears it, so the board can't bind on printed inside corners. |
| Locator notch | Right edge, open to the right: **x 28.5 → 30.0 (1.5 deep), y 61.2 → 63.7 (2.5 tall)**. All four notch corners have a 0.5 mm radius. |

```
      x=0                         x=30
 y=0   ╭───────────────────────────╮
       │  H1   [display]  (SW)(SW) │
       │                      H2   │
       │                           │
       │           ...             │
       │                           │
 y=61.2│                        ┌──┘   ← locator notch, 1.5 deep
 y=63.7│                        └──┐
       │        [ J1 body ]        │
 y=70  ╰─────┬───────────────┬─────╯
               └─ J1 pins ─┘          ← overhang the bottom edge by about 4.3 mm
```

### Locator notch

- **Purpose:** a rib on the enclosure wall engages the notch. It holds the board against the force of plugging the ancillary board into J1 and pulling it out again, which acts along y.
- **Position:** the notch sits just above J1, so that force goes straight into the rib instead of loading the screws or the board edges.
- **Suggested rib:** 2.1–2.2 mm tall (y) × 1.3 mm deep (x), with a small chamfer on the leading edge.
- **Fit:** the rib must locate the board in y without play. Keep its clearance tight, about 0.15 mm per side, and adjust after a test print.

## Display mask and diffuser locating holes

The mask and diffuser locate on two drilled, non-plated holes:

| Hole | Diameter | Position (board coordinates) | KiCad absolute | Where |
|---|---|---|---|---|
| H1 | 2.5 mm | **(4.575, 2.700)** | (105.0, 99.0) | Top-left of the display, left of the Hz indicator LED8 |
| H2 | 2.5 mm | **(26.175, 12.200)** | (126.6, 108.5) | Bottom-right of the display and key cluster, below SW2 |

The holes are 21.600 mm apart in x and 9.500 mm apart in y, so 23.597 mm centre to centre. Hold this spacing exactly in CAD and take the tolerance up in the peg diameter. Rounding it would put the pegs out of position.

**Pegs:** design them at about **2.2 mm** diameter, at least 1.6 mm long (through the board), with a lead-in chamfer. That size allows for the drilled-hole tolerance below and the usual oversize on printed pins. If the fit is loose, step up to 2.3 mm.

## Display layout (for the segment mask)

- **LEDs:** 16 red LEDs, TUOZHAN TZ-P2-0402RTIA1-0.45T. Package 1.0 × 0.5 mm, **0.45 mm tall**.
- **Light source:** each LED is the light source for one segment. Its centre is the footprint centre given below.
- **Orientation:** horizontal segments (a, d, g) have the LED's long axis along x. Vertical segments (b, c, e, f) have it along y.

| Element | Digit 1 (left) | Digit 2 (right) |
|---|---|---|
| Digit centre (segment g) | (13.305, 6.870) | (18.105, 6.870) |
| a, top | LED1 (13.305, 4.070) | LED9 (18.105, 4.070) |
| b, top right | LED2 (14.905, 5.470) | LED10 (19.705, 5.470) |
| c, bottom right | LED3 (14.905, 8.270) | LED11 (19.705, 8.270) |
| d, bottom | LED4 (13.305, 9.670) | LED12 (18.105, 9.670) |
| e, bottom left | LED5 (11.705, 8.270) | LED13 (16.505, 8.270) |
| f, top left | LED6 (11.705, 5.470) | LED14 (16.505, 5.470) |
| g, middle | LED7 (13.305, 6.870) | LED15 (18.105, 6.870) |
| Unit indicator above the digits | LED8 (7.105, 2.670), "Hz" | LED16 (19.105, 2.670), "%" |

**Digit geometry:**
- Segment centres are 3.2 mm apart in x (left to right segments) and 5.6 mm in y (a to d). The digits are on a 4.8 mm pitch.
- The 12 mm between LED8 and LED16 leaves room on the front label for a unit row, for example "Hz V A rpm %", with an LED behind Hz and %.

**Mask design:** walls between segments stop light bleeding into neighbouring segments. The nearest other parts are the switches to the right and the LED resistors below y ≈ 15 (see the heights below).

## Keys

| Item | Position (board coordinates) | Notes |
|---|---|---|
| SW1 actuator | (26.575, 4.870) | XUNPU TS-1088-AR02016, body 3.9 × 2.9 mm, about 2.0 mm tall, top-actuated |
| SW2 actuator | (26.575, 8.870) | As SW1 |
| Dummy button, top | (22.575, 4.870), r 1.5 | Moulded in the cover only; nothing on the PCB |
| Dummy button, bottom | (22.575, 8.870), r 1.5 | As above |

- **Layout:** the four buttons form a 2 × 2 cluster on a 4.0 mm pitch, like the drive keypad. The real switches are in the right column.
- **Cover plungers:** they must reach the switch tops, about 2.0 mm above the board.
- **Dummy buttons:** nothing on the board sits under them that's taller than 0.6 mm.
- **H2:** sits below SW2. Its edge is about 0.6 mm below the SW2 switch body and about 3.4 mm from the bottom dummy button's outline. Keep the H2 peg clear of the SW2 plunger guide.

## Component heights and keep-outs

**Top side** (Z above the board surface):

| Part | Height | Where (board coordinates) |
|---|---|---|
| J1, ANC pin header (unshrouded) | about 4.0 mm (2 rows × 2.0 mm; confirm against the HCTL PZ200-2-08-W drawing) | Body x ≈ 8.0 → 24.2, y ≈ 68.4 → 70.1. The pins overhang the bottom edge to y ≈ 74.3. |
| SW1, SW2 | about 2.0 mm | See Keys |
| U7 (TSSOP-24), U6 (VSSOP-8), SOT-23 parts | ≤ 1.45 mm | U7 is in the middle around y 18–26. U2/U4/U5/U8/U9 are at y 50–63. |
| 0603 passives | ≤ 0.9 mm | Throughout |
| LEDs | 0.45 mm | Display area |

**Bottom side** (Z below the bottom surface):

| Part | Notes |
|---|---|
| U1, Seeed XIAO RP2040 | Module 21 × 17.5 mm, hand-soldered by its castellated edge. Footprint x ≈ −0.34 → 20.75, y ≈ 37.15 → 55.05. Allow about 4.5 mm below the board for the module and its USB-C receptacle. Measure your module and confirm. |
| USB-C opening | On the **left edge**, centred at about y 46.1. The receptacle face sits about 0.3 mm beyond the board's left edge. Its height below the board comes from the module: measure, or take it from `controller/3dmodels/Seeed_XIAO_RP2040_v26.step`. |
| XIAO BOOT and RESET buttons | On the module's outward face, pointing down into the enclosure floor. Add pin-hole access (CTL-05) at the positions given on Seeed's drawing for the module as fitted. |
| J1 pins | Protrude about 1.2 mm below the bottom surface, at y ≈ 65–67, x ≈ 9–23 |
| TP1–TP4 | Flat test pads at (4.6, 31.7), (8.6, 31.7), (12.6, 31.7) and (16.6, 31.7): I2C SDA, SCL, GND and +3V3. Leave them reachable if you want a probe access hole. |

## Manufacturing tolerances (JLCPCB standard, 2-layer)

These are typical values from JLCPCB's published capabilities. Confirm them at ordering time.

| Feature | Tolerance | Allow for it by |
|---|---|---|
| Outline size (CNC routed) | ±0.2 mm | Pocket clearance of 0.25–0.3 mm per side: a pocket of about 30.6 × 70.6 mm |
| Board thickness, 1.6 mm | ±10 % (1.44–1.76 mm) | Clamping features that tolerate ±0.16 mm, such as a crush rib or a sprung clip, not a fixed 1.6 mm slot |
| Non-plated hole diameter (H1, H2) | about ±0.1–0.2 mm | A 2.2 mm peg into a 2.5 mm hole fits down to a 2.3 mm hole |
| Hole position relative to the copper / LEDs | Better than the outline (drilled with the other holes) | Locate the mask on H1/H2, not on the board edge. That keeps the mask aligned to the LEDs. |
| Notch size and position | ±0.2 mm (routed) | Rib 0.15 mm per side under the notch; adjust after a test print |
| Corner radius | Router-defined, R 1.5 nominal | Pocket corners ≤ R 1.5 |

**Printing:** FDM parts typically print holes about 0.1–0.2 mm undersize and pins slightly oversize. Do one test print of the pocket, rib and pegs before the final enclosure.

## Exporting the outline to CAD

Export the board outline, mask holes and dummy-button circles as DXF in KiCad coordinates:

```
kicad-cli pcb export dxf --layers Edge.Cuts,User.Comments,F.Fab --mode-single --output-units mm --output controller-outline.dxf controller/controller.kicad_pcb
```

Subtract (100.425, 96.3) to get the board coordinates used in these notes. For a 3D reference, use **File → Export → STEP** in the PCB editor, which gives the board with all component models.

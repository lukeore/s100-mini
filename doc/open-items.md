# S100-Mini open items and document status

Open items collected from every project document, and the state of the
specifications against the CAD. Last reviewed 24 Nov 2026, with Issue 0 of the
project manual (`doc/manual/`). Most items close at bring-up; the "Closes at"
column names the bring-up checklist step in the manual's chapter 9.

Tick an item off here when it closes, and update the source document it came
from.

## 1. Open items

| Area | Item | Closes at |
|---|---|---|
| Power | Confirm the R1 = 71.5 kΩ trip window (330–420 mA) against the TPS2553 I<sub>OS</sub> equations. If 75 kΩ is ever substituted, lower `ANC_LIMIT_MA` to 280. | bench |
| Power | Measure the WS2812B-Mini (C114583) current; set `LED_MA_PER_CH` and `LED_IDLE_MA` | bring-up 10 |
| Power | Confirm the XIAO 3V3 regulator margin (≈ 80 mA load; no Seeed rating) | soak |
| ID | Confirm the ±0.04 ratio windows against measured RP2040 ADC error | bring-up 8 |
| Display | XL9555 power-up state and sink current; 820 Ω brightness behind the mask. (Segment wiring confirmed on hardware 28 Nov 2026: matches the S5 map, bring-up 6.) | bring-up 13 |
| Signal | DATA edge quality at D1 (scope) | bring-up 12 |
| Mech | Baseplate socket mating height with the PZ200 pins (test fit) | first assembly |
| Mech | Enclosure: holes for BOOT/RESET, support behind J1, USB-C and under SW1/SW2; 4–5 mm under the board for the XIAO | enclosure design |
| Firmware | Run `hal_rp2` on hardware; write `tests/hw/` | bring-up |
| Firmware | Confirm the v1.29.0 rp2 build for the XIAO, and that `usb.device` supports two CDC interfaces | bring-up 3–4 |
| Firmware | P3 and P4 board drivers; AUX1 loopback check; non-GRB colour order; per-board function lists | when a board needs them |
| Firmware | Final tree function list and key mapping (TREE-04, UI-04) | user decision |
| Firmware | mpremote uploads vs the watchdog (PLC-07c): confirm the interrupt reaches `main.py`, that the WDT can be stretched to 8.3 s, and that PLC mode resumes after an upload; check `reset_cause()` after `mpremote reset` (firmware_spec.md §8 item 6) | bring-up |
| Simulator | Confirm the webassembly npm release matches v1.29.0 | – |

## 2. Known gaps between documents and CAD

- The tree boards' footprint "Assembly" fields say "JLC" for the front LEDs.
  They don't affect the order files used, and `tools/assembly_maps.py`
  overrides them.
- `design/tree-led-circuit.md`, referred to by older notes, was never written.
- Tree A side 1: the ANC_5V pour connects to pads solidly (no thermal relief),
  unlike the other three faces. This makes the 5V pads of C11–C21 and D11–D21
  slow to hand-solder. Consider switching it to thermal reliefs at the next
  board issue.
- Tree LED footprint vs part (found at the first build, 1 Dec 2026): C22371519
  (sold as WS2812B-MINI-V3J) has gull-wing leads, but the tree footprint
  (`LED_WS2812B-Mini_PLCC4_3.5x3.5mm`) suits the J-lead form. Resolved by a BOM
  change, not a new board issue: the J-lead form soldered without trouble, so
  the tree LED is now Worldsemi WS2812B-Mini, C114583 (system spec v0.22).
  Boards built with C22371519 need the leads bent under the body before
  soldering (manual ch. 9, "Hand-soldering the tree").

"""Export JLCPCB BOM + CPL for the two panels with EVERY real part placed by JLC.

The Fabrication Toolkit output in */production/ follows the KiCad
exclude_from_bom / exclude_from_pos / dnp flags, which still mark the hand-fit
parts (XIAO, J1 headers, base sockets, back-face tree LEDs). This script reads
the panel PCBs directly and ignores those flags, so the files cover the full
JLC-populated build.

Left out on purpose: board-only items (fiducials, holes, logos, KiKit tooling),
test points, the A-B solder joints, and the RP2350-only CTRL_R34-R37.

Coordinates use the same convention as Fabrication Toolkit (origin at the aux
axis, Y up). Rotation offsets per footprint are learned from the existing
Fabrication Toolkit CPLs, so already-checked parts keep the rotation JLC saw
before. Footprints that never appeared in those CPLs get offset 0 and are listed
on stdout. Check them in JLC's placement preview.

Usage:  python tools/export_jlc_all.py
"""
import csv
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# LCSC numbers missing or not usable in the board files (checked 2026-11-23).
LCSC_OVERRIDE = {
    "CTRL_R1": "C23103",   # UNI-ROYAL 0603WAF7152T5E 71.5k 1% (Extended)
    "CTRL_R4": "C22962",   # UNI-ROYAL 0603WAF2200T5E 220R 1% (Basic)
    "TREEB_R1": "C17375",  # UNI-ROYAL 0805W8F1101T5E 1.10k 1% (Extended)
    "PLATE_J1": "C18722940",  # HanElectricity 2005FV-2x8P (BASE-04 candidate)
    "PLATE_J2": "C18722940",
}

SKIP_PREFIX = ("KIKIT_", "KiKit_")
SKIP_REFS = {f"CTRL_R{n}" for n in range(34, 38)}  # RP2350 A2 option, stays DNP
SKIP_RE = re.compile(r"_(FID|H|TP|LOGO|JP)\d+$")

PANELS = [
    ("panel/controller_plate_panel.kicad_pcb",
     ["panel/production/s100_fob_iss0_rev1_positions.csv"],
     "panel/production/s100_fob_iss0_jlc_all"),
    ("tree/tree_panel.kicad_pcb",
     ["tree/production/tree_fob_iss0_positions.csv"],
     "tree/production/tree_fob_iss0_jlc_all"),
]


def footprints(pcb_text):
    for blk in re.split(r"\n\t\(footprint ", pcb_text)[1:]:
        name = re.match(r'"([^"]+)"', blk).group(1).split(":")[-1]
        props = dict(re.findall(r'\(property "([^"]+)" "([^"]*)"', blk))
        at = re.search(r"\n\t\t\(at ([^)]*)\)", blk).group(1).split()
        layer = re.search(r'\(layer "([^"]+)"\)', blk).group(1)
        yield {
            "ref": props.get("Reference", ""),
            "value": props.get("Value", ""),
            "fp": name,
            "lcsc": props.get("LCSC", "").strip(),
            "x": float(at[0]), "y": float(at[1]),
            "rot": float(at[2]) if len(at) > 2 else 0.0,
            "layer": "bottom" if layer == "B.Cu" else "top",
        }


def norm(a):
    a = round(a % 360.0, 3)
    return 0.0 if a == 360.0 else a


def designator_key(ref):
    m = re.match(r"(.*?)(\d+)$", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def main():
    for pcb, old_cpls, out in PANELS:
        text = (ROOT / pcb).read_text(encoding="utf-8")
        ox, oy = map(float, re.search(r"\(aux_axis_origin ([^)]*)\)", text).group(1).split())
        fps = [f for f in footprints(text) if f["ref"]]

        old = {}
        for c in old_cpls:
            with open(ROOT / c, encoding="utf-8-sig") as fh:
                for r in csv.DictReader(fh):
                    old[r["Designator"]] = float(r["Rotation"])
        offset = {}
        for f in fps:
            if f["ref"] in old:
                offset.setdefault(f["fp"], norm(old[f["ref"]] - f["rot"]))

        parts, unknown_rot, missing = [], set(), []
        for f in fps:
            ref = f["ref"]
            if ref.startswith(SKIP_PREFIX) or ref in SKIP_REFS or SKIP_RE.search(ref):
                continue
            lcsc = LCSC_OVERRIDE.get(ref, f["lcsc"])
            if not re.fullmatch(r"C\d+", lcsc):
                missing.append(ref)
                continue
            if f["fp"] not in offset:
                unknown_rot.add(f["fp"])
            f["lcsc"] = lcsc
            f["X"] = round(f["x"] - ox, 6)
            f["Y"] = round(oy - f["y"], 6)
            f["R"] = norm(f["rot"] + offset.get(f["fp"], 0.0))
            parts.append(f)
        parts.sort(key=lambda f: designator_key(f["ref"]))

        groups = defaultdict(list)
        for f in parts:
            groups[(f["value"], f["fp"], f["lcsc"])].append(f["ref"])
        with open(ROOT / f"{out}_bom.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["Comment", "Designator", "Footprint", "Quantity", "LCSC Part #"])
            for (val, fp, lcsc), refs in sorted(groups.items(), key=lambda kv: designator_key(kv[1][0])):
                w.writerow([val, ",".join(refs), fp, len(refs), lcsc])
        with open(ROOT / f"{out}_cpl.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["Designator", "Mid X", "Mid Y", "Rotation", "Layer"])
            for f in parts:
                w.writerow([f["ref"], f"{f['X']:.6f}", f"{f['Y']:.6f}", f["R"], f["layer"]])

        sides = defaultdict(int)
        for f in parts:
            sides[f["layer"]] += 1
        print(f"{out}: {len(parts)} placements, {len(groups)} BOM lines, sides {dict(sides)}")
        if missing:
            print("  NO LCSC (left out):", ", ".join(missing))
        if unknown_rot:
            print("  rotation offset unknown (check in JLC preview):", ", ".join(sorted(unknown_rot)))


if __name__ == "__main__":
    main()

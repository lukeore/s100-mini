"""Hand-assembly aids: one locator image per part number, plus the hand-fit order list.

For every distinct part (grouped by LCSC number) on each product, draws the board
face(s) it sits on with only that part highlighted: courtyard outline, pads in
gold, pad 1 in red, and the reference beside it. Side 2 views are drawn as seen
looking at the back of the board (mirrored left-right), the way you hold it
when soldering.

Outputs (in assembly/):
  tree/NN_<part>.png, controller/NN_<part>.png  one page per part, hand-fit parts first
  handfit_order.csv                             hand-fit parts per set (LCSC BOM-tool format)

Usage (from the repo root):
  "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" tools\\assembly_maps.py [--sets N]
"""
import argparse
import csv
import math
import re
from collections import defaultdict
from pathlib import Path

import pcbnew
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assembly"

# product -> [(board file, title, prefix used in panel refs)]
PRODUCTS = {
    "tree": [("tree/tree_a.kicad_pcb", "Tree A (LO-003)", "TREEA"),
             ("tree/tree_b.kicad_pcb", "Tree B (LO-004)", "TREEB")],
    "controller": [("controller/controller.kicad_pcb", "S100-Mini (LO-002)", "CTRL"),
                   ("plate/plate.kicad_pcb", "Baseplate (LO-005)", "PLATE")],
}

# Same overrides as tools/export_jlc_all.py: LCSC numbers missing in the board files.
LCSC_OVERRIDE = {"CTRL_R1": "C23103", "CTRL_R4": "C22962", "TREEB_R1": "C17375",
                 "PLATE_J1": "C18722940", "PLATE_J2": "C18722940"}
NOT_A_PART = re.compile(r"^(FID|H|TP|LOGO|JP)\d+$")
NEVER_FIT = {"CTRL_R34", "CTRL_R35", "CTRL_R36", "CTRL_R37"}   # RP2350 A2 option only
# Boards ordered bare and assembled entirely by hand (Issue 0: the tree panel, decided 2026-11-24).
ALL_HAND = {"TREEA", "TREEB"}
# JLC-only numbers that cannot be bought from LCSC: buy at retail.
RETAIL = {"C9900177322": "Seeed Studio XIAO RP2040 (Seeed part 102010428): buy from Seeed or a distributor"}
# Display names where the board has no MPN field.
MPN_NAME = {"C18722940": "HanElectricity 2005FV-2x8P", "C2906014": "HCTL PZ200-2-08-W",
            "C9900177322": "Seeed XIAO RP2040"}
# Hand-solder losses: extra parts per order line, as (fraction, minimum).
SPARES = {"C22371519": (0.10, 3), "C49678": (0.10, 5), "C15850": (0, 2), "C17375": (0, 2)}

PX_PER_MM = 14
MARGIN = 40
HEADER = 230
GAP = 50

BOARD_FILL = (222, 236, 222)
BOARD_EDGE = (40, 110, 60)
SILK = (190, 205, 190)
PAD_OTHER = (175, 175, 175)
PAD_HI = (230, 170, 20)
PAD1 = (220, 30, 30)
CRTYD_HI = (200, 0, 160)


def font(size, bold=False):
    for name in (("arialbd.ttf",) if bold else ()) + ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def polys(polyset):
    """SHAPE_POLY_SET -> list of (outline points, [hole points]) in mm."""
    out = []
    for i in range(polyset.OutlineCount()):
        def pts(chain):
            return [(pcbnew.ToMM(chain.CPoint(j).x), pcbnew.ToMM(chain.CPoint(j).y))
                    for j in range(chain.PointCount())]
        out.append((pts(polyset.Outline(i)), [pts(polyset.Hole(i, h)) for h in range(polyset.HoleCount(i))]))
    return out


def item_poly(item, layer):
    ps = pcbnew.SHAPE_POLY_SET()
    try:
        item.TransformShapeToPolygon(ps, layer, 0, pcbnew.FromMM(0.02), pcbnew.ERROR_INSIDE)
    except Exception:
        return []
    return polys(ps)


def lcsc_of(fp, full_ref):
    if full_ref in LCSC_OVERRIDE:
        return LCSC_OVERRIDE[full_ref]
    m = re.search(r"C\d+", field(fp, "LCSC"))
    return m.group(0) if m else ""


def field(fp, name):
    return fp.GetFieldText(name).strip() if fp.HasField(name) else ""


class BoardView:
    def __init__(self, path, title, prefix):
        self.board = pcbnew.LoadBoard(str(ROOT / path))
        self.title, self.prefix = title, prefix
        ps = pcbnew.SHAPE_POLY_SET()
        self.board.GetBoardPolygonOutlines(ps, False)
        self.outline = polys(ps)
        xs = [p[0] for o, _ in self.outline for p in o]
        ys = [p[1] for o, _ in self.outline for p in o]
        self.x0, self.x1, self.y0, self.y1 = min(xs), max(xs), min(ys), max(ys)
        self.silk = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
        for d in self.board.GetDrawings():
            if d.GetLayer() in self.silk:
                self.silk[d.GetLayer()] += item_poly(d, d.GetLayer())
        self.pads = {}
        for fp in self.board.GetFootprints():
            self.pads[fp.GetReference()] = [
                (p.GetNumber(), p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH),
                 p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu), item_poly(p, pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu))
                for p in fp.Pads()]

    def size(self):
        return (int((self.x1 - self.x0) * PX_PER_MM) + 2 * MARGIN,
                int((self.y1 - self.y0) * PX_PER_MM) + 2 * MARGIN + 50)

    def render(self, back, highlight):
        """highlight: list of footprints to mark. back: draw side 2 as seen from the back."""
        w, h = self.size()
        side = "Side 2 (back) - viewed from the back" if back else "Side 1 (front)"
        title = f"{self.title}  -  {side}"
        tw = int(ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(title, font=font(30, bold=True))) + 2 * MARGIN
        shift = max(0, (tw - w) // 2)          # narrow boards: widen the panel to fit the title, board centred
        w = max(w, tw)
        img = Image.new("RGB", (w, h), "white")
        d = ImageDraw.Draw(img)

        def tx(p):
            x = (self.x1 - p[0]) if back else (p[0] - self.x0)
            return (MARGIN + shift + x * PX_PER_MM, MARGIN + 50 + (p[1] - self.y0) * PX_PER_MM)

        for o, holes in self.outline:
            d.polygon([tx(p) for p in o], fill=BOARD_FILL, outline=BOARD_EDGE, width=3)
            for hole in holes:
                d.polygon([tx(p) for p in hole], fill="white", outline=BOARD_EDGE, width=2)
        for o, holes in self.silk[pcbnew.B_SilkS if back else pcbnew.F_SilkS]:
            d.polygon([tx(p) for p in o], fill=SILK)
            for hole in holes:
                d.polygon([tx(p) for p in hole], fill=BOARD_FILL)

        hi_refs = {fp.GetReference() for fp in highlight}
        for ref, pads in self.pads.items():
            if ref in hi_refs:
                continue
            for num, tht, on_f, on_b, shapes in pads:
                if tht or (on_b if back else on_f):
                    for o, _ in shapes:
                        d.polygon([tx(p) for p in o], fill=PAD_OTHER)

        lbl = font(26, bold=True)
        for fp in highlight:
            cy = fp.GetCourtyard(pcbnew.B_CrtYd if back else pcbnew.F_CrtYd)
            shapes = polys(cy) if cy.OutlineCount() else []
            if shapes:
                for o, _ in shapes:
                    d.polygon([tx(p) for p in o], outline=CRTYD_HI, width=5)
            else:
                bb = fp.GetBoundingBox(False)
                a = tx((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop())))
                b = tx((pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())))
                d.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])], outline=CRTYD_HI, width=5)
            for num, tht, on_f, on_b, pshapes in self.pads[fp.GetReference()]:
                for o, _ in pshapes:
                    d.polygon([tx(p) for p in o], fill=PAD1 if num == "1" else PAD_HI, outline=(60, 60, 60))
            bb = fp.GetBoundingBox(False)
            c = tx((pcbnew.ToMM(bb.Centre().x), pcbnew.ToMM(bb.GetTop())))
            text = fp.GetReference()
            tw = d.textlength(text, font=lbl)
            box = [c[0] - tw / 2 - 5, c[1] - 40, c[0] + tw / 2 + 5, c[1] - 8]
            d.rectangle(box, fill="white", outline=CRTYD_HI, width=2)
            d.text((box[0] + 5, box[1] + 2), text, fill=(0, 0, 0), font=lbl)

        d.text((MARGIN, 10), title, fill=(30, 30, 30), font=font(30, bold=True))
        return img


def collect(views):
    """Group fitted parts by LCSC number across all boards of a product."""
    groups = defaultdict(lambda: {"refs": [], "where": defaultdict(list), "handfit": False, "value": "", "mpn": "",
                                  "fp": "", "desc": ""})
    for v in views:
        for fp in v.board.GetFootprints():
            ref = fp.GetReference()
            full = f"{v.prefix}_{ref}"
            if NOT_A_PART.match(ref) or full in NEVER_FIT or fp.IsBoardOnly():
                continue
            lcsc = lcsc_of(fp, full) or f"NOLCSC-{fp.GetValue()}"
            # Hand-fit if the whole board is hand-assembled, the part is flagged out of the JLC BOM,
            # or its Assembly field says so.
            hand = (v.prefix in ALL_HAND or fp.IsExcludedFromBOM() or fp.IsDNP()
                    or "hand-fit" in field(fp, "Assembly").lower())
            g = groups[(lcsc, hand)]
            g["lcsc"] = lcsc
            g["refs"].append(full)
            g["where"][(id(v), fp.GetLayer() == pcbnew.B_Cu)].append(fp)
            g["view"] = g.get("view", {})
            g["view"][id(v)] = v
            g["handfit"] = hand
            g["value"] = g["value"] or fp.GetValue()
            g["mpn"] = g["mpn"] or MPN_NAME.get(lcsc) or field(fp, "MPN")
            g["fp"] = g["fp"] or fp.GetFPID().GetLibItemName().wx_str()
            g["desc"] = g["desc"] or field(fp, "Function") or field(fp, "Description2")
    return groups


def refsort(r):
    m = re.match(r"(.*?)(\d+)$", r)
    return (m.group(1), int(m.group(2))) if m else (r, 0)


def page(lcsc, g):
    panels = []
    for (vid, back), fps in sorted(g["where"].items(), key=lambda kv: (g["view"][kv[0][0]].prefix, kv[0][1])):
        panels.append(g["view"][vid].render(back, fps))
    refs = sorted(g["refs"], key=refsort)
    line2 = f"Qty {len(refs)} per set   |   LCSC {lcsc}   |   value {g['value']}   |   footprint {g['fp']}"
    need = int(ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(line2, font=font(26))) + 2 * MARGIN
    w = max(sum(p.width for p in panels) + GAP * (len(panels) - 1), 1400, need)
    h = HEADER + max(p.height for p in panels)
    img = Image.new("RGB", (w, h), "white")
    x = 0
    for p in panels:
        img.paste(p, (x, HEADER))
        x += p.width + GAP
    d = ImageDraw.Draw(img)
    tag, colour = ("HAND-FIT", (200, 0, 0)) if g["handfit"] else ("placed by JLC", (0, 120, 60))
    name = g["mpn"] or g["value"]
    d.text((MARGIN, 18), name, fill=(0, 0, 0), font=font(48, bold=True))
    d.text((MARGIN + d.textlength(name, font=font(48, bold=True)) + 30, 30), tag, fill=colour, font=font(36, bold=True))
    d.text((MARGIN, 82), line2, fill=(40, 40, 40), font=font(26))
    short = ", ".join(r.split("_", 1)[1] for r in refs)
    wrap, cur = [], ""
    for tok in short.split(", "):
        if d.textlength(cur + tok + ", ", font=font(24)) > w - 2 * MARGIN:
            wrap.append(cur.rstrip(", "))
            cur = ""
        cur += tok + ", "
    wrap.append(cur.rstrip(", "))
    d.text((MARGIN, 120), "Refs: " + "\n      ".join(wrap[:3]), fill=(40, 40, 40), font=font(24))
    lx = w - 520
    d.rectangle([lx, 128, lx + 26, 150], fill=PAD1); d.text((lx + 34, 124), "pad 1", fill=(0, 0, 0), font=font(24))
    d.rectangle([lx + 140, 128, lx + 166, 150], fill=PAD_HI); d.text((lx + 174, 124), "other pads", fill=(0, 0, 0), font=font(24))
    d.rectangle([lx + 330, 128, lx + 356, 150], outline=CRTYD_HI, width=4); d.text((lx + 364, 124), "body", fill=(0, 0, 0), font=font(24))
    d.line([(0, HEADER - 8), (w, HEADER - 8)], fill=(180, 180, 180), width=2)
    return img


def slug(s):
    return re.sub(r"[^A-Za-z0-9.]+", "_", s).strip("_")[:40]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", type=int, default=1, help="number of complete sets to buy hand-fit parts for")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    order = defaultdict(lambda: {"qty": 0, "name": "", "refs": []})
    for product, boards in PRODUCTS.items():
        views = [BoardView(*b) for b in boards]
        groups = collect(views)
        keys = sorted(groups, key=lambda k: (not groups[k]["handfit"], refsort(sorted(groups[k]["refs"], key=refsort)[0])))
        (OUT / product).mkdir(exist_ok=True)
        for old in (OUT / product).glob("*.png"):
            old.unlink()
        for n, k in enumerate(keys, 1):
            g = groups[k]
            tag = "HAND" if g["handfit"] else "JLC"
            img = page(g["lcsc"], g)
            img.save(OUT / product / f"{n:02d}_{tag}_{slug(g['mpn'] or g['value'])}_{g['lcsc']}.png")
            print(f"{product} {n:02d} {tag:4s} {g['lcsc']:12s} x{len(g['refs']):3d}  {g['mpn'] or g['value']}")
            if g["handfit"]:
                o = order[g["lcsc"]]
                o["qty"] += len(g["refs"])
                o["name"] = g["mpn"] or g["value"]
                o["refs"] += g["refs"]

    with open(OUT / "handfit_order.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["LCSC Part Number", "Quantity", "Comment", "Per set", "Spares",
                    "For 10 boards (incl. spares)", "Designators", "Note"])

        def with_spares(k, need):
            frac, mn = SPARES.get(k, (0, 0))
            return need + (max(mn, math.ceil(need * frac)) if frac or mn else 0)

        for k, o in sorted(order.items()):
            need = o["qty"] * args.sets
            total = with_spares(k, need)
            w.writerow([k, total, o["name"], o["qty"], total - need, with_spares(k, o["qty"] * 10),
                        " ".join(sorted(o["refs"], key=refsort)), RETAIL.get(k, "LCSC")])
    print(f"wrote {OUT / 'handfit_order.csv'} for {args.sets} set(s)")


if __name__ == "__main__":
    main()

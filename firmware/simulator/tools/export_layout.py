"""Export board images and LED/button positions for the web simulator.

Run from the repository root with KiCad's Python:
    & "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" firmware\\simulator\\tools\\export_layout.py

For each view it renders the PCB twice with kicad-cli (orthographic, same size and zoom):
once as-is, and once with every footprint removed. The stripped render shows only the
board outline, which gives the exact mm -> pixel mapping (overhanging parts such as J1
would otherwise skew it). Output: firmware/simulator/assets/*.webp and layout.json.
Pass view ids to regenerate only those, e.g. `export_layout.py controller`.
"""
import json, os, re, subprocess, sys, tempfile

import pcbnew
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
OUT = os.path.join(ROOT, 'firmware', 'simulator', 'assets')
CLI = 'C:/Program Files/KiCad/10.0/bin/kicad-cli.exe'
PX_PER_MM = 8.0          # output image scale
RENDER_SCALE = 2         # render oversampling before downscale

# view id, pcb, side, items regex, vertical crop in mm below the board's top edge (None = whole board)
VIEWS = [
    ('controller', 'controller/controller.kicad_pcb', 'top', r'^(LED\d+|SW[12])$', (0, 17)),  # display + buttons
    ('tree_a_front', 'tree/tree_a.kicad_pcb', 'top', r'^D\d+$', None),
    ('tree_b_front', 'tree/tree_b.kicad_pcb', 'top', r'^D\d+$', None),
    ('tree_a_back', 'tree/tree_a.kicad_pcb', 'bottom', r'^D\d+$', None),
    ('tree_b_back', 'tree/tree_b.kicad_pcb', 'bottom', r'^D\d+$', None),
]
ONLY = sys.argv[1:]      # optional: view ids to regenerate, e.g. controller


def render(pcb, side, w, h, dst):
    subprocess.run([CLI, 'pcb', 'render', '--side', side, '--width', str(w), '--height', str(h),
                    '--background', 'transparent', '--quality', 'high', '--zoom', '0.8', '-o', dst, pcb],
                   check=True, capture_output=True)
    return Image.open(dst).convert('RGBA')


def strip_footprints(text):
    """Remove every top-level (footprint ...) block from .kicad_pcb text."""
    out, i, n = [], 0, len(text)
    while True:
        j = text.find('\n\t(footprint ', i)
        if j < 0:
            out.append(text[i:])
            return ''.join(out)
        out.append(text[i:j])
        k, depth, quoted = j + 2, 0, False
        while k < n:
            c = text[k]
            if quoted:
                if c == '\\':
                    k += 1
                elif c == '"':
                    quoted = False
            elif c == '"':
                quoted = True
            elif c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0:
                    break
            k += 1
        i = k + 1


def alpha_bbox(img, level=250):
    """Bounding box of opaque pixels; the soft render shadow is semi-transparent and is ignored."""
    return img.getchannel('A').point(lambda a: 255 if a >= level else 0).getbbox()


def main():
    os.makedirs(OUT, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='simlayout_')
    path = os.path.join(OUT, 'layout.json')
    layout = {}
    if ONLY and os.path.exists(path):
        with open(path) as f:
            layout = json.load(f)
    for vid, rel, side, pattern, crop in VIEWS:
        if ONLY and vid not in ONLY:
            continue
        pcb = os.path.join(ROOT, rel)
        board = pcbnew.LoadBoard(pcb)
        bb = board.GetBoardEdgesBoundingBox()
        x0, y0 = pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY())
        wmm, hmm = pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())
        want_layer = pcbnew.B_Cu if side == 'bottom' else pcbnew.F_Cu
        items = []
        for fp in board.GetFootprints():
            ref = fp.GetReference()
            if re.match(pattern, ref) and fp.GetLayer() == want_layer:
                p = fp.GetPosition()
                items.append((ref, pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)))

        # stripped copy: outline only
        stripped = os.path.join(tmp, vid + '_bare.kicad_pcb')
        with open(pcb, encoding='utf-8') as f:
            text = f.read()
        with open(stripped, 'w', encoding='utf-8') as f:
            f.write(strip_footprints(text))

        # render canvas with the board's aspect plus margin for overhangs
        w = int(wmm * PX_PER_MM * RENDER_SCALE / 0.7)
        h = int(hmm * PX_PER_MM * RENDER_SCALE / 0.7)
        full = render(pcb, side, w, h, os.path.join(tmp, vid + '_full.png'))
        cal = render(stripped, side, w, h, os.path.join(tmp, vid + '_bare.png'))
        bx0, by0, bx1, by1 = alpha_bbox(cal)
        sx, sy = (bx1 - bx0) / wmm, (by1 - by0) / hmm
        if abs(sx - sy) / sx > 0.02:
            sys.exit('%s: non-uniform scale %.3f / %.3f px/mm' % (vid, sx, sy))
        s = (sx + sy) / 2

        # crop to everything visible, then downscale
        cx0, cy0, cx1, cy1 = alpha_bbox(full)
        cx0, cy0 = min(cx0, bx0), min(cy0, by0)
        cx1, cy1 = max(cx1, bx1), max(cy1, by1)
        if crop:
            cy0 = max(cy0, round(by0 + crop[0] * s))
            cy1 = min(cy1, round(by0 + crop[1] * s))
        img = full.crop((cx0, cy0, cx1, cy1))
        a = img.getchannel('A').point(lambda v: 255 if v >= 250 else 0)   # drop the shadow
        img.putalpha(a)
        k = PX_PER_MM / s
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
        name = vid + '.webp'
        img.save(os.path.join(OUT, name), 'WEBP', quality=88, method=6)

        def to_px(xm, ym):
            u = (x0 + wmm - xm) if side == 'bottom' else (xm - x0)   # bottom view is mirrored in x
            return ((bx0 + u * s - cx0) * k, (by0 + (ym - y0) * s - cy0) * k)

        layout[vid] = {
            'image': 'assets/' + name, 'width': img.width, 'height': img.height,
            'px_per_mm': PX_PER_MM, 'side': side,
            'items': {ref: [round(px, 1), round(py, 1)] for ref, xm, ym in sorted(items)
                      for px, py in [to_px(xm, ym)]},
        }
        print('%-13s %4dx%-4d %d items' % (vid, img.width, img.height, len(items)))

    with open(path, 'w') as f:
        json.dump(layout, f, indent=1)
    print('wrote', path)


main()

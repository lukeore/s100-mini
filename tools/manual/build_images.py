"""Build every image the project manual uses, into doc/manual/img/.

Run from the repository root with KiCad's Python (it needs pcbnew and Pillow):
  & "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" tools\\manual\\build_images.py [step ...]
Steps (default: all): glb leds blender boards calib panels sch post
Set MANUAL_QUICK=1 for fast low-quality Blender previews.

Intermediate files (GLB exports, raw renders) go to doc/manual/.cache/, which is not committed.
"""
import json
import os
import shutil
import subprocess
import sys

import pcbnew
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
CLI = r'C:\Program Files\KiCad\10.0\bin\kicad-cli.exe'
BLENDER = r'C:\Program Files\Blender Foundation\Blender 5.1\blender.exe'
MAN = os.path.join(ROOT, 'doc', 'manual')
IMG = os.path.join(MAN, 'img')
CACHE = os.path.join(MAN, '.cache')
RAW = os.path.join(CACHE, 'raw')
GLB = os.path.join(CACHE, 'glb')

BOARDS = {                       # name: (pcb path, schematic path)
    'controller': ('controller/controller', 'controller/controller'),
    'tree_a': ('tree/tree_a', 'tree/tree_a'),
    'tree_b': ('tree/tree_b', 'tree/tree_b'),
    'plate': ('plate/plate', 'plate/plate'),
}
STAGE = (243, 245, 244)          # page "stage" colour behind renders (matches --stage in manual.css)
NIGHT = (14, 20, 24)             # cover background (matches --ink-deep)

# Colours for the lit LEDs: the firmware's Multicolour function (app/effects.py PALETTE, star GOLD)
PALETTE = ((255, 0, 0), (0, 200, 0), (0, 60, 255), (255, 110, 0), (180, 0, 255))
GOLD = (255, 170, 0)
RED = (255, 36, 20)


def run(args, **kw):
    print('  $', ' '.join(os.path.basename(a) if i == 0 else a for i, a in enumerate(args)))
    subprocess.run(args, check=True, cwd=ROOT, **kw)


def step_glb():
    os.makedirs(GLB, exist_ok=True)
    for name, (pcb, _) in BOARDS.items():
        run([CLI, 'pcb', 'export', 'glb', '--force', '--user-origin', '0x0mm', '--subst-models',
             '--include-tracks', '--include-pads', '--include-zones', '--include-silkscreen',
             '--include-soldermask', '-o', os.path.join(GLB, name + '.glb'), pcb + '.kicad_pcb'],
            capture_output=True)


def step_leds():
    """LED positions for the lit renders: tree pixels in Multicolour, display showing '0.2' (function 2, running)."""
    lit_display = {'LED6', 'LED5', 'LED1', 'LED4', 'LED2', 'LED3', 'LED8',      # digit 1 '0' + Hz DP
                   'LED13', 'LED9', 'LED15', 'LED12', 'LED10'}                    # digit 2 '2'
    out = {}
    for name, (pcb, _) in BOARDS.items():
        b = pcbnew.LoadBoard(os.path.join(ROOT, pcb + '.kicad_pcb'))
        items = []
        for fp in b.GetFootprints():
            ref = fp.GetReference()
            p = fp.GetPosition()
            side = 'B' if fp.IsFlipped() else 'F'
            if name.startswith('tree') and ref.startswith('D') and ref[1:].isdigit():
                n = int(ref[1:])
                rgb = GOLD if n in (16, 26) else PALETTE[(n - 1) % len(PALETTE)]
                items.append([p.x / 1e6, p.y / 1e6, side, list(rgb), 2.6])
            elif name == 'controller' and ref in lit_display:
                items.append([p.x / 1e6, p.y / 1e6, side, list(RED), 0.9])
        out[name] = items
    os.makedirs(CACHE, exist_ok=True)
    with open(os.path.join(CACHE, 'leds.json'), 'w') as f:
        json.dump(out, f)
    print('  leds:', {k: len(v) for k, v in out.items()})


def step_blender():
    os.makedirs(RAW, exist_ok=True)
    views = [a for a in sys.argv[2:] if a in ('hero', 'night', 'exploded', 'top')] or []
    run([BLENDER, '-b', '--python', os.path.join(ROOT, 'tools', 'manual', 'render_assembly.py'), '--',
         GLB, RAW, os.path.join(CACHE, 'leds.json')] + views, capture_output=True)


def render(pcb, out, w, h, side='top', rotate=None, zoom='0.9', perspective=False, floor=False):
    args = [CLI, 'pcb', 'render', '--side', side, '--width', str(w), '--height', str(h), '--zoom', zoom,
            '--background', 'transparent', '--quality', 'high', '-o', out]
    if rotate:
        args += ['--rotate', rotate]
    if perspective:
        args += ['--perspective']
    if floor:
        args += ['--floor']
    run(args + [pcb], capture_output=True)


SIZES = {'controller': (1200, 2600), 'tree_a': (1600, 2600), 'tree_b': (1800, 2000), 'plate': (2400, 1200)}


def step_boards():
    os.makedirs(RAW, exist_ok=True)
    for name, (pcb, _) in BOARDS.items():
        w, h = SIZES[name]
        for side in ('top', 'bottom'):
            render(pcb + '.kicad_pcb', os.path.join(RAW, '%s_%s.png' % (name, side)), w, h, side=side)
    render('controller/controller.kicad_pcb', os.path.join(RAW, 'controller_iso_top.png'), 2000, 2000,
           rotate='-40,0,-30', zoom='0.8', perspective=True)
    render('controller/controller.kicad_pcb', os.path.join(RAW, 'controller_iso_bottom.png'), 2000, 2000,
           side='bottom', rotate='-40,0,30', zoom='0.8', perspective=True)


VCUT_GUIDE = (8, 145, 178, 230)  # V-score guide lines on the panel render (cyan, as panel/panel_3d_vcuts_hidden.png)


def vcut_free_panel(src, dst):
    """Copy a KiKit V-cut panel without its V-cut lines and labels, which sit on Edge.Cuts.

    Left in, they cut the outline into pieces and the 3D renderer falls back to a solid rectangle,
    hiding the routed slots. Returns the outer frame (x0, y0, x1, y1) and the V-cut lines in mm."""
    b = pcbnew.LoadBoard(src)
    cuts, drop = [], []
    for d in b.GetDrawings():
        if d.GetLayer() != pcbnew.Edge_Cuts:
            continue
        if d.GetClass() == 'PCB_TEXT' and d.GetText() == 'V-CUT':
            drop.append(d)
        elif (d.GetClass() == 'PCB_SHAPE' and d.GetShape() == pcbnew.SHAPE_T_SEGMENT
              and d.GetWidth() == pcbnew.FromMM(0.3)):          # KiKit draws V-cuts 0.3 mm wide
            s, e = d.GetStart(), d.GetEnd()
            cuts.append(tuple(pcbnew.ToMM(v) for v in (s.x, s.y, e.x, e.y)))
            drop.append(d)
    for d in drop:
        b.Remove(d)
    bb = b.GetBoardEdgesBoundingBox()
    frame = tuple(pcbnew.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
    pcbnew.SaveBoard(dst, b)
    return frame, cuts


def draw_vcuts(png, frame, cuts):
    """Draw the V-cut lines as dashed guides on a top render, mapped by the board's alpha bounding box."""
    from PIL import ImageDraw
    im = Image.open(png).convert('RGBA')
    # opaque pixels only: the renderer's soft shadow reaches alpha ~115 and would widen the box
    l, t, r, btm = im.getchannel('A').point(lambda a: 255 if a > 250 else 0).getbbox()
    sx, sy = (r - l) / (frame[2] - frame[0]), (btm - t) / (frame[3] - frame[1])
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    w, dash, gap = max(3, round(sx * 0.3)), round(sx * 2.2), round(sx * 1.4)
    for x0, y0, x1, y1 in cuts:
        # KiKit runs V-cut lines 3 mm past the panel edge; stop the guides at the edge
        x0, x1 = (min(max(v, frame[0]), frame[2]) for v in (x0, x1))
        y0, y1 = (min(max(v, frame[1]), frame[3]) for v in (y0, y1))
        p0 =(l + (x0 - frame[0]) * sx, t + (y0 - frame[1]) * sy)
        p1 = (l + (x1 - frame[0]) * sx, t + (y1 - frame[1]) * sy)
        n = max(abs(p1[0] - p0[0]), abs(p1[1] - p0[1]))
        pos = 0.0
        while pos < n:
            a, b = pos / n, min(pos + dash, n) / n
            dr.line([(p0[0] + (p1[0] - p0[0]) * a, p0[1] + (p1[1] - p0[1]) * a),
                     (p0[0] + (p1[0] - p0[0]) * b, p0[1] + (p1[1] - p0[1]) * b)], fill=VCUT_GUIDE, width=w)
            pos += dash + gap
    Image.alpha_composite(im, ov).save(png)


def step_panels():
    os.makedirs(RAW, exist_ok=True)
    tmp = os.path.join(CACHE, 'panel_ctrl_plate_novcut.kicad_pcb')
    frame, cuts = vcut_free_panel(os.path.join(ROOT, 'panel', 'controller_plate_panel.kicad_pcb'), tmp)
    out = os.path.join(RAW, 'panel_ctrl_plate.png')
    render(tmp, out, 1600, 2200, zoom='0.95')
    draw_vcuts(out, frame, cuts)
    render('tree/tree_panel.kicad_pcb', os.path.join(RAW, 'panel_tree.png'), 2200, 2200, zoom='0.95')


def step_sch():
    d = os.path.join(IMG, 'sch')
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):             # empty it rather than delete it: OneDrive can hold the folder open
        os.remove(os.path.join(d, f))
    for name, (_, sch) in BOARDS.items():
        tmp = os.path.join(CACHE, 'sch_' + name)
        shutil.rmtree(tmp, ignore_errors=True)
        run([CLI, 'sch', 'export', 'svg', '--no-background-color', '-o', tmp, sch + '.kicad_sch'], capture_output=True)
        for f in sorted(os.listdir(tmp)):
            shutil.copy(os.path.join(tmp, f), os.path.join(d, f.replace(' ', '_')))
    print('  sheets:', sorted(os.listdir(d)))


def trim(im, pad=0.03):
    """Crop to content plus a margin. Returns (image, (dx, dy)): raw pixel -> trimmed pixel offset."""
    bb = im.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
    if not bb:
        return im, (0, 0)
    im = im.crop(bb)
    p = int(max(im.size) * pad)
    out = Image.new('RGBA', (im.width + 2 * p, im.height + 2 * p), (0, 0, 0, 0))
    out.paste(im, (p, p))
    return out, (p - bb[0], p - bb[1])


def feather(im, frac=0.07):
    """Fade alpha to zero at the frame edges, so the shadow catcher's soft falloff never shows as a box."""
    from PIL import ImageChops, ImageFilter
    w, h = im.size
    m = Image.new('L', (w, h), 0)
    e = int(min(w, h) * frac)
    m.paste(255, (e, e, w - e, h - e))
    m = m.filter(ImageFilter.GaussianBlur(e / 2.2))
    im.putalpha(ImageChops.multiply(im.getchannel('A'), m))
    return im


def flatten(src, dst, bg=STAGE, max_px=1800, pad=0.03, quality=88, soft=False):
    """Trim, scale and flatten onto bg. Returns (scale, dx, dy): final = (raw + d) * scale."""
    im = Image.open(src).convert('RGBA')
    if soft:
        im = feather(im)
    im, (dx, dy) = trim(im, pad)
    s = max_px / max(im.size)
    if s < 1:
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    else:
        s = 1.0
    base = Image.new('RGBA', im.size, bg + (255,))
    base.alpha_composite(im)
    base.convert('RGB').save(dst, quality=quality, optimize=True, progressive=True)
    print('  ->', os.path.relpath(dst, ROOT), base.size)
    return s, dx, dy, base.size


def step_calib():
    """Render outline-only copies of each board with the same framing as step_boards, so the
    mm -> pixel transform of every board render is known exactly. Also dump footprint positions."""
    fps = {}
    for name, (pcb, _) in BOARDS.items():
        b = pcbnew.LoadBoard(os.path.join(ROOT, pcb + '.kicad_pcb'))
        e = b.GetBoardEdgesBoundingBox()
        fps[name] = {'edge': [e.GetLeft() / 1e6, e.GetTop() / 1e6, e.GetRight() / 1e6, e.GetBottom() / 1e6],
                     'fp': {fp.GetReference(): [fp.GetPosition().x / 1e6, fp.GetPosition().y / 1e6,
                                                'B' if fp.IsFlipped() else 'F', fp.GetValue()]
                            for fp in b.GetFootprints()}}
        nb = pcbnew.BOARD()
        for d in b.GetDrawings():
            if d.GetLayerName() == 'Edge.Cuts':
                nb.Add(d.Duplicate())
        bare = os.path.join(CACHE, 'bare_' + name + '.kicad_pcb')
        nb.Save(bare)
        w, h = SIZES[name]
        render(bare, os.path.join(RAW, 'bare_%s.png' % name), w, h)
    with open(os.path.join(CACHE, 'footprints.json'), 'w') as f:
        json.dump(fps, f)


def raw_transform(name, edge):
    """mm -> raw pixel for the top render: px = ax*x + bx, py = ay*y + by (from the bare outline render)."""
    im = Image.open(os.path.join(RAW, 'bare_%s.png' % name)).convert('RGBA')
    l, t, r, btm = im.getchannel('A').point(lambda a: 255 if a > 128 else 0).getbbox()
    ax = (r - l) / (edge[2] - edge[0])
    ay = (btm - t) / (edge[3] - edge[1])
    return ax, l - ax * edge[0], ay, t - ay * edge[1], im.width


def step_post():
    os.makedirs(IMG, exist_ok=True)
    jobs = [('assembly_hero', STAGE, 1800, 0.04), ('assembly_night', NIGHT, 2000, 0.02),
            ('assembly_exploded', STAGE, 1800, 0.03), ('assembly_top', STAGE, 2000, 0.03),
            ('controller_iso_top', STAGE, 1400, 0.03), ('controller_iso_bottom', STAGE, 1400, 0.03),
            ('panel_ctrl_plate', (255, 255, 255), 1500, 0.01), ('panel_tree', (255, 255, 255), 1800, 0.01)]
    for name in BOARDS:
        for side in ('top', 'bottom'):
            jobs.append(('%s_%s' % (name, side), STAGE, 1600, 0.03))
    with open(os.path.join(CACHE, 'footprints.json')) as f:
        fps = json.load(f)
    calib = {}
    for name, bg, px, pad in jobs:
        src = os.path.join(RAW, name + '.png')
        if not os.path.exists(src):
            print('  (missing %s)' % name)
            continue
        s, dx, dy, size = flatten(src, os.path.join(IMG, name + '.jpg'), bg, px, pad, soft=name.startswith('assembly'))
        board, _, side = name.rpartition('_')
        if board in BOARDS and side in ('top', 'bottom'):
            ax, bx, ay, by, w = raw_transform(board, fps[board]['edge'])
            if side == 'bottom':              # seen from below: x mirrored about the image centre
                ax, bx = -ax, w - bx
            calib[name] = {'ax': ax * s, 'bx': (bx + dx) * s, 'ay': ay * s, 'by': (by + dy) * s,
                           'w': size[0], 'h': size[1]}
    with open(os.path.join(IMG, 'calib.json'), 'w') as f:
        json.dump({'calib': calib, 'boards': fps}, f, indent=1)


STEPS = {'glb': step_glb, 'leds': step_leds, 'blender': step_blender, 'boards': step_boards, 'calib': step_calib,
         'panels': step_panels, 'sch': step_sch, 'post': step_post}

if __name__ == '__main__':
    chosen = [a for a in sys.argv[1:] if a in STEPS] or list(STEPS)
    for s in chosen:
        print('[%s]' % s)
        STEPS[s]()

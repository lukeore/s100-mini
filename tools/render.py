"""Render both sides of the tree boards and the baseplate to labelled PNGs.
Usage (from the repo root): "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" tools\\render.py . [LO-002 LO-003 ...]
Side 1 = top (front) face, Side 2 = bottom (back) face. Output: <board>-side1.png / <board>-side2.png next to each PCB."""
import os, subprocess, sys, tempfile, time
try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit('Pillow is not installed in this Python. Install it with:\n'
             '  & "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" -m pip install pillow')

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
CLI = 'C:/Program Files/KiCad/10.0/bin/kicad-cli.exe'
BOARDS = [('controller/controller', 'S100-Mini', 'LO-002', (1000, 2000)),  # 30 x 70 mm
          ('tree/tree_a', 'S100-Mini Tree A', 'LO-003', (1300, 1950)),     # 84 x 142 mm (with star and legs)
          ('tree/tree_b', 'S100-Mini Tree B', 'LO-004', (1600, 1600)),     # 84 x 100 mm
          ('plate/plate', 'S100-Mini baseplate', 'LO-005', (1900, 900))]   # 108 x 36 mm strip
ZOOM = '0.85'                                                               # leave a margin so no edge is cropped
SIDES = [('top', 1, 'top face'), ('bottom', 2, 'bottom face')]


def font(size):
    for name in ('arialbd.ttf', 'arial.ttf', 'DejaVuSans-Bold.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


ONLY = sys.argv[2:]                                                          # optional: board IDs to render, e.g. LO-002
for path, title, bid, (w, h) in BOARDS:
    if ONLY and bid not in ONLY:
        continue
    pcb = os.path.join(ROOT, path + '.kicad_pcb')
    for side, n, desc in SIDES:
        raw = os.path.join(tempfile.gettempdir(), os.path.basename(path) + '_%s_raw.png' % side)
        subprocess.run([CLI, 'pcb', 'render', '--side', side, '--width', str(w), '--height', str(h), '--zoom', ZOOM,
                        '--background', 'opaque', '--quality', 'high', '-o', raw, pcb], check=True, capture_output=True)
        img = Image.open(raw).convert('RGB')
        band = 110
        out = Image.new('RGB', (img.width, img.height + band), 'white')
        out.paste(img, (0, band))
        d = ImageDraw.Draw(out)
        d.text((30, 14), 'Side %d' % n, fill=(0, 90, 40), font=font(56))
        d.text((260, 22), '%s  %s  –  %s' % (title, bid, desc), fill=(40, 40, 40), font=font(34))
        d.line([(0, band - 2), (out.width, band - 2)], fill=(180, 180, 180), width=2)
        dst = os.path.normpath(os.path.join(ROOT, path + '-side%d.png' % n))
        tmp = os.path.join(tempfile.gettempdir(), os.path.basename(dst))
        out.save(tmp)
        for attempt in range(10):                       # OneDrive / an open viewer can hold the file briefly
            try:
                os.replace(tmp, dst)
                break
            except OSError as e:
                if attempt == 9:
                    sys.exit('could not write %s (%s) - close any program showing it and run again' % (dst, e))
                time.sleep(1.0)
        print('wrote', dst)

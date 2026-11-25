"""Trial panelisation of the four S100-Mini boards (LO-002 controller, LO-003 tree A, LO-004 tree B, LO-005 baseplate).

Reads the real Edge.Cuts outlines from the KiCad boards, packs one complete set into a JLC customer panel in a few
candidate layouts, and writes:
  panel/panel_trial_<layout>.dxf   one DXF per layout (mm, layers BOARD / RAIL / TOOLING / LIMIT / CONTACT / NOTES)
  panel/panel_trial.pdf            all layouts, one A3 landscape page each, drawn at 1:1 so a print can be measured

Rules used (see spec PNL-01..05): 2 mm routed gap between boards and to the rails, 5 mm rails on the two long edges
with indicative tooling holes and fiducials, JLC Economic PCBA panel limit 250 x 250 mm.
Red circles mark the places where two outlines are at the minimum gap: those features set the panel size.

Usage (repo root):  & "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" tools\\panel_trial.py .
This is a sizing study only; the production panel is to be built with KiKit (PNL-05)."""
import math, os, sys
import pcbnew

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
OUT = os.path.join(ROOT, 'panel')
GAP = 2.0          # routed gap (mm)
RAIL = 5.0         # rail width (mm)
LIMIT = 250.0      # JLC Economic PCBA max panel (mm, both directions)
BOARDS = [('ctrl', 'controller/controller', 'LO-002 S100-Mini'),
          ('A', 'tree/tree_a', 'LO-003 Tree A'),
          ('B', 'tree/tree_b', 'LO-004 Tree B'),
          ('plate', 'plate/plate', 'LO-005 Baseplate')]


# ---------------------------------------------------------------- geometry
class Piece:
    def __init__(self, name, label, rings, area):
        self.name, self.label, self.rings, self.area = name, label, rings, area
        self._prep()

    def _prep(self):
        xs = [p[0] for r in self.rings for p in r]
        ys = [p[1] for r in self.rings for p in r]
        self.bb = (min(xs), min(ys), max(xs), max(ys))
        self.segs = []
        for r in self.rings:
            for i in range(len(r)):
                (x1, y1), (x2, y2) = r[i], r[(i + 1) % len(r)]
                self.segs.append((x1, y1, x2, y2, min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)))

    @property
    def w(self):
        return self.bb[2] - self.bb[0]

    @property
    def h(self):
        return self.bb[3] - self.bb[1]

    def map(self, fn, label=None):
        q = Piece(self.name, label or self.label, [[fn(x, y) for x, y in r] for r in self.rings], self.area)
        if hasattr(self, 'parts'):
            q.parts = self.parts
        return q

    def rot(self, k):
        """Rotate by k x 90 deg and move the bbox corner to the origin."""
        p = self
        for _ in range(k % 4):
            p = p.map(lambda x, y: (-y, x))
        return p.at(0, 0)

    def at(self, x, y):
        dx, dy = x - self.bb[0], y - self.bb[1]
        return self.map(lambda a, b: (a + dx, b + dy))

    def moved(self, dx, dy):
        return self.map(lambda a, b: (a + dx, b + dy))


def group(name, label, pieces):
    """Treat several placed pieces as one rigid piece (for rotating a nested pair)."""
    g = Piece(name, label, [r for p in pieces for r in p.rings], sum(p.area for p in pieces))
    g.parts = [(p.name, p.label, len(p.rings)) for p in pieces]
    return g


def ungroup(g):
    out, i = [], 0
    for name, label, n in getattr(g, 'parts', [(g.name, g.label, len(g.rings))]):
        out.append(Piece(name, label, g.rings[i:i + n], 0))
        i += n
    return out


def rect(name, x0, y0, x1, y1):
    return Piece(name, name, [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]], (x1 - x0) * (y1 - y0))


def pt_seg(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L))
    cx, cy = x1 + t * dx, y1 + t * dy
    return math.hypot(px - cx, py - cy), (cx, cy)


def seg_seg(a, b):
    """Distance between two segments and a point midway between their closest points."""
    x1, y1, x2, y2 = a[:4]
    x3, y3, x4, y4 = b[:4]
    d1 = (x2 - x1) * (y3 - y1) - (y2 - y1) * (x3 - x1)
    d2 = (x2 - x1) * (y4 - y1) - (y2 - y1) * (x4 - x1)
    d3 = (x4 - x3) * (y1 - y3) - (y4 - y3) * (x1 - x3)
    d4 = (x4 - x3) * (y2 - y3) - (y4 - y3) * (x2 - x3)
    if d1 * d2 < 0 and d3 * d4 < 0:
        return 0.0, (x1, y1)
    best = None
    for (px, py), (sx1, sy1, sx2, sy2) in (((x1, y1), b[:4]), ((x2, y2), b[:4]), ((x3, y3), a[:4]), ((x4, y4), a[:4])):
        d, c = pt_seg(px, py, sx1, sy1, sx2, sy2)
        if best is None or d < best[0]:
            best = (d, ((px + c[0]) / 2, (py + c[1]) / 2))
    return best


def inside(px, py, ring):
    c = False
    for i in range(len(ring)):
        (x1, y1), (x2, y2) = ring[i], ring[i - 1]
        if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
            c = not c
    return c


def near_pairs(p, q, lim):
    """Yield (distance, point) for segment pairs of p and q closer than lim."""
    a, b = p.bb, q.bb
    if a[2] + lim < b[0] or b[2] + lim < a[0] or a[3] + lim < b[1] or b[3] + lim < a[1]:
        return
    qs = [t for t in q.segs if not (t[6] + lim < a[0] or a[2] + lim < t[4] or t[7] + lim < a[1] or a[3] + lim < t[5])]
    for s in p.segs:
        if s[6] + lim < b[0] or b[2] + lim < s[4] or s[7] + lim < b[1] or b[3] + lim < s[5]:
            continue
        for t in qs:
            if s[6] + lim < t[4] or t[6] + lim < s[4] or s[7] + lim < t[5] or t[7] + lim < s[5]:
                continue
            d, c = seg_seg(s, t)
            if d < lim:
                yield d, c


def clash(p, others, gap=GAP):
    for q in others:
        for _ in near_pairs(p, q, gap - 1e-6):
            return True
        a, b = p.bb, q.bb
        if not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]):
            if inside(*p.rings[0][0], q.rings[0]) or inside(*q.rings[0][0], p.rings[0]):
                return True
    return False


def slide(p, dx, dy, others, limit=400):
    """Move p along (dx, dy) from a free start until it reaches the gap to something; return the last free position."""
    assert not clash(p, others), p.name + ' start position not free'
    moved = 0.0
    for step in (1.0, 0.1, 0.02):
        while moved < limit:
            q = p.moved(dx * step, dy * step)
            if q.bb[0] < -1e-9 or q.bb[1] < -1e-9 or clash(q, others):   # x = 0 / y = 0 is the panel edge
                break
            p, moved = q, moved + step
    return p


def contacts(pieces, lim=GAP + 0.15):
    """Points where two different outlines are within lim (the features that set the packing)."""
    pts = []
    for i, p in enumerate(pieces):
        for q in pieces[i + 1:]:
            for d, c in near_pairs(p, q, lim):
                if all(math.hypot(c[0] - x, c[1] - y) > 3 for x, y, _ in pts):
                    pts.append((c[0], c[1], p.label.split()[0] + ' / ' + q.label.split()[0]))
    return pts


# ---------------------------------------------------------------- read boards
def load():
    out = {}
    for name, path, label in BOARDS:
        b = pcbnew.LoadBoard(os.path.join(ROOT, path + '.kicad_pcb'))
        poly = pcbnew.SHAPE_POLY_SET()
        assert b.GetBoardPolygonOutlines(poly, False), path + ': outline is not closed'
        rings = []
        for i in range(poly.OutlineCount()):
            for ring in [poly.Outline(i)] + [poly.Hole(i, h) for h in range(poly.HoleCount(i))]:
                rings.append([(ring.CPoint(k).x / 1e6, ring.CPoint(k).y / 1e6) for k in range(ring.PointCount())])
        out[name] = Piece(name, label, rings, poly.Area() / 1e12).at(0, 0)
    return out


# ---------------------------------------------------------------- layouts
def nested_pair(A, B):
    """Tree A upright with tree B upside down beside it, slid in until the gap; search B's height offset."""
    Br = B.rot(2)
    best = None
    for dy in [i * 2.0 for i in range(-6, int((A.h - Br.h) / 2) + 7)]:
        q = slide(Br.at(A.w + GAP + 1, dy), -1, 0, [A])
        pair = group('AB', 'pair', [A, q])
        score = pair.w * pair.h
        if best is None or score < best[0]:
            best = (score, dy)
    dy0 = best[1]
    for dy in [dy0 + i * 0.5 for i in range(-4, 5)]:
        q = slide(Br.at(A.w + GAP + 1, dy), -1, 0, [A])
        pair = group('AB', 'pair', [A, q])
        if pair.w * pair.h <= best[0]:
            best = (pair.w * pair.h, dy, q)
    if len(best) == 2:
        best = best + (slide(Br.at(A.w + GAP + 1, dy0), -1, 0, [A]),)
    a = A.at(0, 0)
    q = best[2]
    g = group('AB', 'Tree A + Tree B (nested)', [a, q])
    off = g.bb
    return group('AB', g.label, [a.moved(-off[0], -off[1]), q.moved(-off[0], -off[1])])


def finish(name, title, notes, pieces):
    """Add rails on the top and bottom (long) edges, fit the panel to the boards, and collect the contact points."""
    x0 = min(p.bb[0] for p in pieces)
    y0 = min(p.bb[1] for p in pieces)
    pieces = [p.moved(-x0, RAIL + GAP - y0) for p in pieces]
    W = max(p.bb[2] for p in pieces)
    H = max(p.bb[3] for p in pieces) + GAP + RAIL
    parts = [q for p in pieces for q in ungroup(p)]
    return dict(name=name, title=title, notes=notes, W=W, H=H, parts=parts,
                rails=[rect('rail', 0, 0, W, RAIL), rect('rail', 0, H - RAIL, W, H)],
                contacts=contacts(parts))


def layouts(P):
    A, B, C, PL = P['A'], P['B'], P['ctrl'], P['plate']
    pair = nested_pair(A, B)
    L = []

    # 1: reference, everything upright side by side (no nesting)
    pl = PL.rot(1).at(0, 0)
    a = A.at(pl.bb[2] + GAP, 0)
    b = B.at(a.bb[2] + GAP, 0)
    c = C.at(b.bb[2] + GAP, 0)
    L.append(finish('L1', 'Reference: no nesting, boards upright in a row',
                    ['Shows the panel size if the trees are not nested.',
                     'Baseplate turned 90 deg; trees and controller upright.'], [pl, a, b, c]))

    # 2: nested trees upright; baseplate on its end and controller upright in the column to their right
    pr = pair.at(0, 0)
    pl = slide(PL.rot(1).at(pr.bb[2] + GAP + 1, 0), -1, 0, [pr])
    c = slide(C.at(pr.bb[2] + GAP + 1, 400), 0, -1, [pr, pl])
    c = slide(c, -1, 0, [pr, pl])
    L.append(finish('L2', 'Nested trees upright, baseplate and controller in a column beside them',
                    ['Tree B turned 180 deg and nested against tree A.',
                     'Baseplate turned 90 deg, slid left into the trees;',
                     'controller slid up to it and then left.'], [pr, pl, c]))

    # 3: nested trees upright; baseplate and controller lying under them
    pr = pair.at(0, 0)
    pl = slide(slide(PL.at(0, 400), 0, -1, [pr]), -1, 0, [pr])
    c = slide(C.rot(1).at(pl.bb[2] + GAP + 1, 400), 0, -1, [pr, pl])
    c = slide(c, -1, 0, [pr, pl])
    L.append(finish('L3', 'Nested trees upright, baseplate and controller lying under them',
                    ['Tree B turned 180 deg and nested against tree A.',
                     'Baseplate and controller (turned 90 deg) slid up into the trees.'], [pr, pl, c]))

    # 3b: as 3 but the controller stands upright and is nested up under the trees; search its start x / rotation
    def env(ps):
        x0, y0 = min(p.bb[0] for p in ps), min(p.bb[1] for p in ps)
        x1, y1 = max(p.bb[2] for p in ps), max(p.bb[3] for p in ps)
        return (x1 - x0) * (y1 - y0 + 2 * (RAIL + GAP))
    best = None
    for k in (0, 2):
        cr = C.rot(k)
        x = pl.bb[2] + GAP + 1
        while x <= max(pr.bb[2], pl.bb[2] + GAP + 1 + 40):
            c = slide(slide(cr.at(x, 400), 0, -1, [pr, pl]), -1, 0, [pr, pl])
            a = env([pr, pl, c])
            if best is None or a < best[0]:
                best = (a, c, k)
            x += 2.0
    L.append(finish('L3b', 'As L3, controller upright and nested under the trees',
                    ['Tree B turned 180 deg and nested against tree A.',
                     'Baseplate lying under the trees; controller upright',
                     '(turned %d deg), slid up into the trees and left.' % (90 * best[2])], [pr, pl, best[1]]))

    # 4: nested trees lying down on top, baseplate and controller below
    prr = pair.rot(1).at(0, 0)
    pl = slide(PL.at(0, 400), 0, -1, [prr])
    c = slide(C.at(pl.bb[2] + GAP, 400), 0, -1, [prr, pl])
    L.append(finish('L4', 'Nested trees on their side above the baseplate, controller beside it',
                    ['Tree pair turned 90 deg (tree tops point left/right).',
                     'Tree bottoms face the open panel sides: needs a side frame',
                     'for the tabs (PNL-04).'], [prr, pl, c]))

    return L


# ---------------------------------------------------------------- DXF (R12, mm, y up)
def write_dxf(path, lay):
    H = lay['H']
    e = []

    def poly(ring, layer):
        e.extend(['0', 'POLYLINE', '8', layer, '66', '1', '70', '1', '10', '0', '20', '0', '30', '0'])
        for x, y in ring:
            e.extend(['0', 'VERTEX', '8', layer, '10', '%.4f' % x, '20', '%.4f' % (H - y), '30', '0'])
        e.extend(['0', 'SEQEND', '8', layer])

    def circle(x, y, r, layer):
        e.extend(['0', 'CIRCLE', '8', layer, '10', '%.4f' % x, '20', '%.4f' % (H - y), '30', '0', '40', '%.4f' % r])

    def text(x, y, s, size, layer='NOTES'):
        e.extend(['0', 'TEXT', '8', layer, '10', '%.4f' % x, '20', '%.4f' % (H - y), '30', '0', '40', '%.3f' % size, '1', s])

    for p in lay['parts']:
        for r in p.rings:
            poly(r, 'BOARD')
        text(p.bb[0] + 3, (p.bb[1] + p.bb[3]) / 2, p.label, 3)
    for r in lay['rails']:
        poly(r.rings[0], 'RAIL')
    for x, y, kind in rail_marks(lay):
        circle(x, y, 1.0 if kind == 'hole' else 0.5, 'TOOLING')
    poly([(0, H - LIMIT), (LIMIT, H - LIMIT), (LIMIT, H), (0, H)], 'LIMIT')
    for x, y, _ in lay['contacts']:
        circle(x, y, 1.5, 'CONTACT')
    text(0, -4, '%s  %s  panel %.1f x %.1f mm' % (lay['name'], lay['title'], lay['W'], lay['H']), 3.5)
    with open(path, 'w', newline='\r\n') as f:
        f.write('\n'.join(['0', 'SECTION', '2', 'HEADER', '9', '$ACADVER', '1', 'AC1009', '9', '$INSUNITS', '70', '4',
                           '0', 'ENDSEC', '0', 'SECTION', '2', 'ENTITIES'] + e + ['0', 'ENDSEC', '0', 'EOF']) + '\n')


def rail_marks(lay):
    """Indicative tooling holes (2.0 mm, 3 per panel) and fiducials (1.0 mm, 3 per panel) on the rails."""
    W, H = lay['W'], lay['H']
    return [(5, RAIL / 2, 'hole'), (W - 5, RAIL / 2, 'hole'), (5, H - RAIL / 2, 'hole'),
            (12, RAIL / 2, 'fid'), (W - 12, RAIL / 2, 'fid'), (12, H - RAIL / 2, 'fid')]


# ---------------------------------------------------------------- PDF (A3 landscape, 1:1)
MM = 72 / 25.4
PW, PH = 420 * MM, 297 * MM


def pdf_str(s):
    return '(' + s.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)') + ')'


def page(lay, total_area):
    ox, oy = 15.0, 32.0                       # panel origin on the sheet (mm from left / top)
    c = []

    def X(x):
        return (ox + x) * MM

    def Y(y):
        return PH - (oy + y) * MM

    def path(ring):
        c.append('%.2f %.2f m ' % (X(ring[0][0]), Y(ring[0][1])) +
                 ' '.join('%.2f %.2f l' % (X(x), Y(y)) for x, y in ring[1:]) + ' h')

    def circ(x, y, r):
        k = 0.5523 * r
        x, y = X(x), Y(y)
        r *= MM
        k *= MM
        c.append('%.2f %.2f m %.2f %.2f %.2f %.2f %.2f %.2f c %.2f %.2f %.2f %.2f %.2f %.2f c '
                 '%.2f %.2f %.2f %.2f %.2f %.2f c %.2f %.2f %.2f %.2f %.2f %.2f c h' % (
                     x + r, y, x + r, y + k, x + k, y + r, x, y + r, x - k, y + r, x - r, y + k, x - r, y,
                     x - r, y - k, x - k, y - r, x, y - r, x + k, y - r, x + r, y - k, x + r, y))

    def text(x_mm, y_mm, s, size=9, bold=False, rgb=(0, 0, 0)):
        c.append('%.3f %.3f %.3f rg BT /%s %.1f Tf %.2f %.2f Td %s Tj ET' % (
            rgb + ('F2' if bold else 'F1', size, x_mm * MM, PH - y_mm * MM, pdf_str(s))))

    W, H = lay['W'], lay['H']
    fits = W <= LIMIT and H <= LIMIT
    # JLC limit box (dashed)
    c.append('0.85 0.2 0.2 RG 0.6 w [4 3] 0 d')
    path([(0, 0), (LIMIT, 0), (LIMIT, LIMIT), (0, LIMIT)])
    c.append('S [] 0 d')
    text(ox + LIMIT - 62, oy + LIMIT + 4, 'JLC Economic PCBA limit 250 x 250 mm', 7, rgb=(0.85, 0.2, 0.2))
    # panel envelope
    c.append('0.97 0.97 0.97 rg 0 0 0 RG 0.3 w')
    path([(0, 0), (W, 0), (W, H), (0, H)])
    c.append('B')
    # rails
    c.append('0.75 0.75 0.75 rg')
    for r in lay['rails']:
        path(r.rings[0])
        c.append('f')
    # boards (outline + holes, even-odd fill)
    for p in lay['parts']:
        c.append('0.62 0.82 0.62 rg 0 0.25 0 RG 0.35 w')
        for r in p.rings:
            path(r)
        c.append('b*')
    # rail marks
    for x, y, kind in rail_marks(lay):
        c.append('1 1 1 rg' if kind == 'hole' else '0.8 0.55 0.2 rg')
        circ(x, y, 1.0 if kind == 'hole' else 0.5)
        c.append('f')
    # contact points
    c.append('0.9 0 0 RG 0.6 w')
    for x, y, _ in lay['contacts']:
        circ(x, y, 1.5)
        c.append('S')
    # board labels
    for p in lay['parts']:
        cx, cy = (p.bb[0] + p.bb[2]) / 2, (p.bb[1] + p.bb[3]) / 2
        text(ox + cx - len(p.label) * 0.95, oy + cy, p.label, 8, True, (0, 0.2, 0))
    # dimensions
    text(ox, oy - 3, '%.1f mm' % W, 8)
    text(ox + W + 2, oy + H / 2, '%.1f mm' % H, 8)
    # header and notes
    text(15, 12, '%s  -  %s' % (lay['name'], lay['title']), 14, True)
    text(15, 19, 'S100-Mini trial panel: one set of LO-002 / LO-003 / LO-004 / LO-005.  Printed on A3 at 100 %% this '
                 'drawing is 1:1.', 9)
    nx = max(280, ox + W + 18)                # notes column, clear of wide panels
    fs = 9 if nx <= 280 else 7.5
    lines = [('Panel %.1f x %.1f mm' % (W, H), True),
             ('%s JLC Economic PCBA 250 x 250 limit' % ('Within' if fits else 'EXCEEDS'), True),
             ('Area %.0f cm2, boards %.0f cm2' % (W * H / 100, total_area / 100), False),
             ('Board utilisation %.0f %%' % (100 * total_area / (W * H)), False),
             ('', False)] + [(n, False) for n in lay['notes']] + [
             ('', False),
             ('Rules', True),
             ('2.0 mm routed gap between boards and rails', False),
             ('5 mm rails on the long edges (grey)', False),
             ('Tooling holes 2.0 mm (white) and fiducials', False),
             ('1.0 mm (orange) are indicative only', False),
             ('Mouse-bite tabs are not drawn (PNL-04: only on', False),
             ('unseen edges - fin bottoms, slot sides, base rear)', False),
             ('', False),
             ('Red circles: outlines at the minimum gap.', True),
             ('These features set the panel size;', False),
             ('changing them is what shrinks the panel.', False)]
    yy = oy + 2
    for s, bold in lines:
        if s:
            rgb = (0.75, 0, 0) if 'EXCEEDS' in s else (0, 0, 0)
            text(nx, yy, s, fs, bold, rgb)
        yy += fs * 0.58
    if lay['contacts']:
        yy += 2
        text(nx, yy, 'Contacts', fs, True)
        yy += fs * 0.58
        seen = {}
        for _, _, who in lay['contacts']:
            seen[who] = seen.get(who, 0) + 1
        for who, n in seen.items():
            text(nx, yy, '%s : %d' % (who, n), fs)
            yy += fs * 0.58
    return '\n'.join(c)


def write_pdf(path, pages):
    objs = ['<< /Type /Catalog /Pages 2 0 R >>', None,
            '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>',
            '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>']
    kids = []
    for content in pages:
        data = content.encode('latin-1')
        objs.append('<< /Length %d >>\nstream\n' % len(data) + data.decode('latin-1') + '\nendstream')
        objs.append('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] /Contents %d 0 R '
                    '/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>' % (PW, PH, len(objs)))
        kids.append('%d 0 R' % len(objs))
    objs[1] = '<< /Type /Pages /Kids [%s] /Count %d >>' % (' '.join(kids), len(kids))
    out = bytearray(b'%PDF-1.4\n')
    offs = []
    for i, o in enumerate(objs):
        offs.append(len(out))
        out += ('%d 0 obj\n%s\nendobj\n' % (i + 1, o)).encode('latin-1')
    xref = len(out)
    out += ('xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1)).encode()
    out += b''.join(('%010d 00000 n \n' % o).encode() for o in offs)
    out += ('trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, xref)).encode()
    with open(path, 'wb') as f:
        f.write(out)


if __name__ == '__main__':
    P = load()
    total = sum(p.area for p in P.values())
    for p in P.values():
        print('%-18s %6.1f x %6.1f mm  area %6.0f mm2' % (p.label, p.w, p.h, p.area))
    os.makedirs(OUT, exist_ok=True)
    pages = []
    for lay in layouts(P):
        write_dxf(os.path.join(OUT, 'panel_trial_%s.dxf' % lay['name']), lay)
        pages.append(page(lay, total))
        print('%s  %6.1f x %6.1f mm  %s  utilisation %2.0f %%  contacts %d  %s' % (
            lay['name'], lay['W'], lay['H'], 'fits ' if max(lay['W'], lay['H']) <= LIMIT else 'TOO BIG',
            100 * total / (lay['W'] * lay['H']), len(lay['contacts']), lay['title']))
    write_pdf(os.path.join(OUT, 'panel_trial.pdf'), pages)
    print('wrote', os.path.join(OUT, 'panel_trial.pdf'))

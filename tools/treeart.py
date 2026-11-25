"""Silkscreen decorations for the tree boards: tinsel garlands (twisted rope + fringe) and small candy canes.
Art is generated in tree coordinates (x right, z up) and clipped so it never touches the board edge,
the slot, pads/footprints, existing text or the star."""
import math
import pcbnew

MM = 1e6
W = 0.15                 # silk line width (JLC minimum 0.15 mm)
EDGE_CLR = 0.6           # silk to board edge
KEEP_CLR = 0.4           # silk to footprints / text
MIN_RUN = 6.0            # drop garland pieces shorter than this (no stubs between LEDs)

# garland swags per tier: (x_end, z_end, sag) - symmetric about the centre line
SWAGS = [(31, 32, 6.0), (20, 46, 4.0), (27, 61, 6.0), (17, 75, 4.5), (19, 95, 5.0), (10, 107, 3.0)]


def _seg(b, grp, layer, a, c):
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(int(a[0] * MM), int(a[1] * MM)))
    s.SetEnd(pcbnew.VECTOR2I(int(c[0] * MM), int(c[1] * MM)))
    s.SetLayer(layer)
    s.SetWidth(int(W * MM))
    b.Add(s)
    grp.AddItem(s)


class Clip:
    def __init__(self, b, ps, layer, K, extra_polys):
        self.K = K
        self.inner = ps.CloneDropTriangulation() if hasattr(ps, 'CloneDropTriangulation') else pcbnew.SHAPE_POLY_SET(ps)
        self.inner.Deflate(int((EDGE_CLR + W / 2) * MM), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, int(0.01 * MM))
        side_cu = pcbnew.F_Cu if layer == pcbnew.F_SilkS else pcbnew.B_Cu
        self.rects = []
        for f in b.GetFootprints():
            if f.GetLayer() != side_cu:
                continue
            bb = f.GetBoundingBox(True)
            self.rects.append((bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM))
        for d in b.GetDrawings():
            if d.GetLayer() == layer and d.GetClass() == 'PCB_TEXT':
                bb = d.GetBoundingBox()
                self.rects.append((bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM))
        m = KEEP_CLR + W / 2
        self.rects = [(l - m, t - m, r + m, bt + m) for l, t, r, bt in self.rects]
        self.polys = extra_polys
        self.placed = {}          # spatial hash of placed art points, for spacing between features

    def ok(self, x, z):
        px, py = self.K(x, z)
        if not self.inner.Contains(pcbnew.VECTOR2I(int(px * MM), int(py * MM))):
            return False
        for l, t, r, bt in self.rects:
            if l <= px <= r and t <= py <= bt:
                return False
        for p in self.polys:
            if p.Contains(pcbnew.VECTOR2I(int(px * MM), int(py * MM))):
                return False
        return True

    def near_art(self, x, z, d):
        gx, gz = int(x // 2), int(z // 2)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for (ax, az) in self.placed.get((gx + i, gz + j), ()):
                    if math.hypot(ax - x, az - z) < d:
                        return True
        return False

    def mark(self, x, z):
        self.placed.setdefault((int(x // 2), int(z // 2)), []).append((x, z))


def _emit(b, grp, layer, clip, polyline, record=True):
    """Draw a polyline (tree coords), dropping any segment whose ends or midpoint fail the clip."""
    for a, c in zip(polyline, polyline[1:]):
        m = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
        if clip.ok(*a) and clip.ok(*c) and clip.ok(*m):
            _seg(b, grp, layer, clip.K(*a), clip.K(*c))
            if record:
                clip.mark(*m)


def garland(b, grp, layer, clip, xe, ze, sag):
    """Twisted tinsel rope draped from (-xe, ze) to (xe, ze), sagging by `sag`, with a short fringe below."""
    n = int(2 * xe / 0.12)
    path = [(-xe + 2 * xe * k / n, ze - sag * (1 - ((-xe + 2 * xe * k / n) / xe) ** 2)) for k in range(n + 1)]
    s_acc = [0.0]
    for a, c in zip(path, path[1:]):
        s_acc.append(s_acc[-1] + math.dist(a, c))
    norms = []
    for k in range(len(path)):
        a, c = path[max(k - 1, 0)], path[min(k + 1, len(path) - 1)]
        dx, dz = c[0] - a[0], c[1] - a[1]
        L = math.hypot(dx, dz) or 1
        norms.append((-dz / L, dx / L))
    amp, lam = 0.45, 1.8
    strands = [[(p[0] + nx * amp * math.sin(2 * math.pi * s / lam + ph), p[1] + nz * amp * math.sin(2 * math.pi * s / lam + ph))
                for p, (nx, nz), s in zip(path, norms, s_acc)] for ph in (0, math.pi)]
    # fringe: short strands hanging below the rope, alternating length, every 1.0 mm
    fringe = {}
    t, flip = 0.6, 0
    for k in range(len(path)):
        if s_acc[k] >= t:
            p, (nx, nz) = path[k], norms[k]
            L = 0.8 if flip else 1.2
            a = (p[0] - nx * (amp + 0.25), p[1] - nz * (amp + 0.25))
            fringe[k] = (a, (a[0] - nx * L + 0.15 * (1 if flip else -1), a[1] - nz * L))
            t += 1.0
            flip ^= 1
    # a path station is usable only if both strands (and its fringe) clear everything
    good = [all(clip.ok(*st[k]) for st in strands) and (k not in fringe or all(clip.ok(*q) for q in fringe[k]))
            for k in range(len(path))]
    runs, k = [], 0
    while k < len(path):
        if good[k]:
            j = k
            while j + 1 < len(path) and good[j + 1]:
                j += 1
            if s_acc[j] - s_acc[k] >= MIN_RUN:
                runs.append((k, j))
            k = j + 1
        else:
            k += 1
    for k0, k1 in runs:                                       # trim 0.3 mm off each end so cut ends look deliberate
        for st in strands:
            _emit(b, grp, layer, clip, st[k0 + 2:k1 - 1])
        for k in range(k0 + 2, k1 - 1):
            if k in fringe:
                _emit(b, grp, layer, clip, list(fringe[k]))


def cane_lines(x0, z0, ang, mirror):
    """Candy cane ~6.5 mm tall: outline of a 1.0 mm wide stick with a hook, plus diagonal stripes."""
    cl = [(0, z) for z in [i * 0.2 for i in range(0, 23)]]                      # shaft 0 -> 4.4
    r = 1.0
    cl += [(r - r * math.cos(math.radians(a)), 4.4 + r * math.sin(math.radians(a))) for a in range(10, 181, 10)]
    cl += [(2 * r, 4.4 - 0.2 * i) for i in range(1, 5)]                          # hook tip drops 0.8
    hw = 0.5
    out = []
    left, right = [], []
    for k in range(len(cl)):
        a, c = cl[max(k - 1, 0)], cl[min(k + 1, len(cl) - 1)]
        dx, dz = c[0] - a[0], c[1] - a[1]
        L = math.hypot(dx, dz) or 1
        nx, nz = -dz / L, dx / L
        left.append((cl[k][0] + nx * hw, cl[k][1] + nz * hw))
        right.append((cl[k][0] - nx * hw, cl[k][1] - nz * hw))
    out.append(left)
    out.append(right)
    out.append([left[0], right[0]])
    out.append([left[-1], right[-1]])
    for k in range(2, len(cl) - 3, 4):                                           # stripes
        out.append([left[k], right[k + 2]])
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    sx = -1 if mirror else 1

    def tr(p):
        x, z = p[0] * sx, p[1] - 3.0
        return (x0 + x * ca - z * sa, z0 + x * sa + z * ca)
    return [[tr(p) for p in pl] for pl in out]


def candy_canes(b, grp, layer, clip, want, seed):
    import random
    rnd = random.Random(seed)
    cands = [(x, z) for x in range(-38, 39, 2) for z in range(14, 112, 2) if abs(x) >= 3]
    rnd.shuffle(cands)
    placed = []
    for (x, z) in cands:
        if len(placed) >= want:
            break
        if any(math.hypot(x - px, z - pz) < 13 for px, pz in placed):
            continue
        ang = rnd.choice((-20, -12, 12, 20))
        lines = cane_lines(x, z, ang, x < 0)
        pts = [p for pl in lines for p in pl]
        if not all(clip.ok(*p) for p in pts):
            continue
        if any(clip.near_art(*p, 1.0) for p in pts):
            continue
        for pl in lines:
            _emit(b, grp, layer, clip, pl, record=False)
        for p in pts:
            clip.mark(*p)
        placed.append((x, z))
    return len(placed)


def decorate(b, ps, K, star_poly=None, seed=1):
    report = []
    for layer, side in ((pcbnew.F_SilkS, 'front'), (pcbnew.B_SilkS, 'back')):
        grp = pcbnew.PCB_GROUP(b)
        grp.SetName(f'Tinsel and candy canes ({side})')
        b.Add(grp)
        polys = []
        if star_poly is not None:
            sp = pcbnew.SHAPE_POLY_SET(star_poly)
            sp.Inflate(int(0.6 * MM), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, int(0.01 * MM))
            polys.append(sp)
        clip = Clip(b, ps, layer, K, polys)
        for xe, ze, sag in SWAGS:
            garland(b, grp, layer, clip, xe, ze, sag)
        n = candy_canes(b, grp, layer, clip, 7, seed + (0 if side == 'front' else 100))
        report.append((side, len(list(grp.GetItems())), n))
    return report

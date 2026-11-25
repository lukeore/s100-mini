"""Draft PCBs: tree board A, tree board B, baseplate.  Usage: treedraft.py <repo root>

Rebuilds tree/tree_a.kicad_pcb, tree/tree_b.kicad_pcb and plate/plate.kicad_pcb FROM SCRATCH (hand edits are lost).
Run tools/schgen.py first: each board is linked to its schematic's netlist (paths, values, fields, pad nets).
Needs treeart.py (silkscreen tinsel and candy canes) in the same folder. Use only while the boards are drafts;
once layout/routing starts in KiCad, use Update PCB from Schematic (F8) instead."""
import sys, os, io, math, json, shutil
import pcbnew
ROOT = sys.argv[1]
KFP = 'C:/Program Files/KiCad/10.0/share/kicad/footprints'
CLIB = os.path.join(ROOT, 'controller', 'controller.pretty')
MM = 1e6
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))

# ---------------- geometry (z = height above baseplate top surface) ----------------
X0, Y0 = 150.0, 180.0                     # KiCad position of tree axis at z = 0
K = lambda x, z: (X0 + x, Y0 - z)         # tree (x, z) -> KiCad
ZB = 4.5                                  # board B mating edge above base; keep connector placement fixed
B_BOTTOM_Z = 0.0                           # match board A's body outline, without its tabs
A_TAB_BOTTOM = -1.6 - 1.635               # extend only the board A tabs' bottom edge
H_LAP = 60.0                              # cross-lap height
SLOT_W = 2.0                              # 2 mm slot width for an R1 PCB router
STAR_C, STAR_R, STAR_RI = 126.0, 14.0, 6.0   # tip at 140; back Mini LED fits between the side arms
NECK_HW = 4.5                                 # star neck half-width (9 mm neck); lower star points stand clear of it
ROUTER_R = 1.0                            # all outline corners >= R1.0 (JLC standard bit up to 2.0 mm)
B_TOP = 104.0                             # B's slotted top: shoulders ~9 mm wide
HDR_U = -15.0                             # header centre on B (front-view x); body clears board A
ROW_H = {'even': 1.75, 'odd': 3.75}       # header contact rows from board face at the mating face - TBC (C9131 drawing)

RIGHT = [(29, 0), (32, 13), (34, 13), (34, 17), (42, 17), (20, 50), (33, 50), (14, 82), (25, 82), (0, 118)]     # top tier apex under the neck, well below the star's lower points
FRONT_A = [(34, 21), (20, 21), (24, 36), (24, 56), (15, 88)]  # A front (right half; mirrored for left): bottom row pair (34,21)+(20,21)
BACK_A = [(26, 25), (17, 42), (17, 63), (11, 88)]             # A back, Mini hand-fit (inner bottom-row pair removed)
FRONT_B = [(34, 21), (25, 34), (15, 38), (24, 56), (15, 88)]  # B front: single bottom LED, second-row pair (25,34)+(15,38)
BACK_B = [(26, 25), (21, 35), (17, 63), (11, 88)]             # B back, Mini hand-fit (inner second-row pair removed)
JOINT_Z = [(24.0, 'GND'), (30.0, 'DATA_B_TO_A'), (36.0, 'ANC_5V'), (42.0, 'DATA_A_TO_B')]
TREE_LIB = os.path.join(ROOT, 'tree', 'tree.pretty')


def poly(pts):
    s = pcbnew.SHAPE_POLY_SET()
    s.NewOutline()
    for x, y in pts:
        s.Append(int(round(x * MM)), int(round(y * MM)))
    return s


def tpoly(pts):                           # tree coords -> KiCad poly
    return poly([K(x, z) for x, z in pts])


def rect(x0, z0, x1, z1):
    return tpoly([(x0, z0), (x1, z0), (x1, z1), (x0, z1)])


def circle(x, z, r, n=48):
    return tpoly([(x + r * math.cos(2 * math.pi * k / n), z + r * math.sin(2 * math.pi * k / n)) for k in range(n)])


def slot(x, z0, z1, closed_end):
    r = SLOT_W / 2
    if closed_end == 'high':
        ps = rect(x - r, z0, x + r, z1 - r)
        ps.BooleanAdd(circle(x, z1 - r, r))
    elif closed_end == 'low':
        ps = rect(x - r, z0 + r, x + r, z1)
        ps.BooleanAdd(circle(x, z0 + r, r))
    else:
        raise ValueError(f'Invalid slot closed end: {closed_end}')
    return ps


NOTCH_R = 1.2


def close_r(ps, r=None):
    """Morphological closing: every concave corner becomes at least radius r (router bit radius)."""
    r = ROUTER_R if r is None else r
    ps = ps.CloneDropTriangulation() if hasattr(ps, 'CloneDropTriangulation') else ps
    ps.Inflate(int(r * MM), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, int(0.005 * MM), True)
    ps.Deflate(int(r * MM), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, int(0.005 * MM))
    ps.Simplify()
    return ps


def body():
    pts = RIGHT + [(-x, z) for x, z in reversed(RIGHT[:-1])]
    return tpoly(pts)


def star():
    rr = [STAR_R if k % 2 == 0 else STAR_RI for k in range(10)]
    return tpoly([(rr[k] * math.cos(math.radians(90 + 36 * k)), STAR_C + rr[k] * math.sin(math.radians(90 + 36 * k))) for k in range(10)])


def new_board(title, comment):
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(2)
    ds = b.GetDesignSettings()
    ds.SetBoardThickness(int(1.6 * MM))
    tb = b.GetTitleBlock()
    tb.SetTitle(title)
    tb.SetRevision('Issue 0 – DRAFT')
    tb.SetDate('2026-11-15')
    tb.SetComment(0, comment)
    tb.SetComment(1, 'Luke Orehawa ©2026')
    return b


def net(b, name):
    n = b.FindNet(name)
    if n is None:
        n = pcbnew.NETINFO_ITEM(b, name)
        b.Add(n)
    return n


def outline(b, ps):
    for k in range(ps.OutlineCount()):
        for ch in [ps.Outline(k)] + [ps.Hole(k, h) for h in range(ps.HoleCount(k))]:
            raw = [ch.CPoint(m) for m in range(ch.PointCount())]
            pts_ = []
            for p_ in raw:                                    # drop near-duplicate vertices (< 20 um) left by offsetting
                if not pts_ or abs(p_.x - pts_[-1].x) + abs(p_.y - pts_[-1].y) > 20000:
                    pts_.append(p_)
            while len(pts_) > 3 and abs(pts_[0].x - pts_[-1].x) + abs(pts_[0].y - pts_[-1].y) <= 20000:
                pts_.pop()
            n = len(pts_)
            for m in range(n):
                a, c = pts_[m], pts_[(m + 1) % n]
                s = pcbnew.PCB_SHAPE(b)
                s.SetShape(pcbnew.SHAPE_T_SEGMENT)
                s.SetStart(a)
                s.SetEnd(c)
                s.SetLayer(pcbnew.Edge_Cuts)
                s.SetWidth(int(0.1 * MM))
                b.Add(s)


def text(b, s, x, y, layer, h=1.5, mirror=False, just=None):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s)
    t.SetPosition(V(x, y))
    t.SetLayer(layer)
    t.SetTextSize(V(h, h))
    t.SetTextThickness(int(h * 0.15 * MM))
    if mirror:
        t.SetMirrored(True)
    b.Add(t)
    return t


def line(b, pts, layer, w=0.15):
    for a, c in zip(pts, pts[1:]):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(*a))
        s.SetEnd(V(*c))
        s.SetLayer(layer)
        s.SetWidth(int(w * MM))
        b.Add(s)


def load(lib, name):
    f = pcbnew.FootprintLoad(lib, name)
    assert f is not None, name
    nick = os.path.basename(lib)[:-len('.pretty')] if lib.endswith('.pretty') else os.path.basename(lib)
    f.SetFPID(pcbnew.LIB_ID(nick, name))                      # keep the library nickname so it matches the schematic
    return f


def make_joint_fp():
    """tree:Joint_AB_4Pad - four 1.6 x 3.0 SMD pads on a 6 mm pitch (front-side library part, flipped onto the back face)."""
    f = pcbnew.FOOTPRINT(None)
    f.SetFPID(pcbnew.LIB_ID('tree', 'Joint_AB_4Pad'))
    f.SetLibDescription('S100-Mini tree board-to-board joint: 4 pads for right-angle solder fillets between board A and board B. '
                        'Pad 1 GND, 2 DATA B->A, 3 ANC_5V, 4 DATA A->B.')
    f.SetAttributes(pcbnew.FP_SMD | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    f.SetReference('JP**')
    f.SetValue('Joint_AB_4Pad')
    f.Reference().SetVisible(False)
    f.Reference().SetLayer(pcbnew.F_Fab)
    f.Value().SetLayer(pcbnew.F_Fab)
    f.Value().SetVisible(False)
    for k, (z, nn) in enumerate(JOINT_Z):
        p = pcbnew.PAD(f)
        p.SetNumber(str(k + 1))
        p.SetShape(pcbnew.PAD_SHAPE_RECTANGLE)
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        ls = pcbnew.LSET()
        ls.AddLayer(pcbnew.F_Cu)
        ls.AddLayer(pcbnew.F_Mask)
        p.SetLayerSet(ls)
        p.SetSize(V(1.6, 3.0))
        p.SetPosition(V(0, JOINT_Z[1][0] - z))
        f.Add(p)
    cy = pcbnew.PCB_SHAPE(f)
    cy.SetShape(pcbnew.SHAPE_T_RECTANGLE)
    cy.SetStart(V(-1.05, JOINT_Z[1][0] - JOINT_Z[-1][0] - 1.75))
    cy.SetEnd(V(1.05, JOINT_Z[1][0] - JOINT_Z[0][0] + 1.75))
    cy.SetLayer(pcbnew.F_CrtYd)
    cy.SetWidth(int(0.05 * MM))
    f.Add(cy)
    pcbnew.FootprintSave(TREE_LIB, f)


make_joint_fp()


def sexp(t):
    """Minimal s-expression parser (lists of str)."""
    import re
    toks = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', t)
    st = [[]]
    for k in toks:
        if k == '(':
            st.append([])
        elif k == ')':
            x = st.pop()
            st[-1].append(x)
        else:
            st[-1].append(k[1:-1].replace('\\"', '"') if k.startswith('"') else k)
    return st[0][0]


def link(b, sch):
    """Make the PCB match its schematic: footprint library IDs checked, symbol paths, values, attributes and pad nets."""
    import subprocess, tempfile
    nl = os.path.join(tempfile.gettempdir(), os.path.basename(sch) + '.net')
    subprocess.run(['C:/Program Files/KiCad/10.0/bin/kicad-cli.exe', 'sch', 'export', 'netlist', '--format', 'kicadsexpr',
                    '-o', nl, sch], check=True, capture_output=True)
    d = sexp(io.open(nl, encoding='utf-8').read())
    sec = {x[0]: x for x in d[1:] if isinstance(x, list)}
    comps = {}
    for c in sec['components'][1:]:
        kv = {x[0]: x for x in c[1:] if isinstance(x, list)}
        comps[kv['ref'][1]] = kv
    pads = {}
    for n in sec['nets'][1:]:
        name = [x for x in n if isinstance(x, list) and x[0] == 'name'][0][1]
        for nd in n:
            if isinstance(nd, list) and nd[0] == 'node':
                kv = {x[0]: x[1] for x in nd[1:]}
                pads[(kv['ref'], kv['pin'])] = name
    seen = set()
    for f in b.GetFootprints():
        r = f.GetReference()
        if r not in comps:
            continue
        seen.add(r)
        c = comps[r]
        assert c['footprint'][1] == f.GetFPIDAsString(), (r, c['footprint'][1], f.GetFPIDAsString())
        f.SetValue(c['value'][1])
        f.SetPath(pcbnew.KIID_PATH('/' + c['tstamps'][1]))
        f.SetSheetname('/')
        f.SetSheetfile(os.path.basename(sch))
        for fld in c.get('fields', ['fields'])[1:]:              # copy symbol fields (LCSC, Assembly, ...) as hidden fields
            nm, val = fld[1][1], (fld[2] if len(fld) > 2 else '')
            if nm == 'Footprint':
                continue
            new = not f.HasField(nm)
            f.SetField(nm, val)
            if new:
                fo = f.GetField(nm)
                fo.SetVisible(False)
                fo.SetLayer(pcbnew.B_Fab if f.IsFlipped() else pcbnew.F_Fab)
        for p in f.Pads():
            nn = pads.get((r, p.GetNumber()))
            if nn:
                p.SetNet(net(b, nn))
            else:
                p.SetNetCode(0)
    missing = sorted(set(comps) - seen, key=lambda r: (r[0], int(''.join(ch for ch in r if ch.isdigit()) or 0)))
    print(os.path.basename(sch), 'linked', len(seen), 'footprints; in schematic but not yet on the PCB:', ' '.join(missing))


def esd_logo(b, x, y):
    """ESD-sensitive logo on the top (Side 1) silkscreen, as on the S100-Mini: board-only, not in BOM / position files."""
    f = load(KFP + '/Symbol.pretty', 'ESD-Logo_6.6x6mm_SilkScreen')
    f.SetReference('LOGO1')
    f.SetValue('ESD-Logo_6.6x6mm_SilkScreen')
    f.Reference().SetVisible(False)
    f.Value().SetVisible(False)
    f.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_BOARD_ONLY)
    f.SetPosition(V(x, y))
    b.Add(f)
    return f


MARGINS = []


def place_leds(b, pts, first, back=False):
    n = first
    for x, z in pts:
        f = load(KFP + '/LED_SMD.pretty', 'LED_WS2812B-Mini_PLCC4_3.5x3.5mm')
        f.SetValue('WS2812B-MINI-V3J (Worldsemi C22371519)')
        if back:
            f.SetDNP(True)
            f.SetExcludedFromPosFiles(True)
        f.SetReference(f'D{n}')
        f.SetPosition(V(*K(x, z)))
        b.Add(f)
        if back:
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        MARGINS.append((b.GetTitleBlock().GetTitle()[-7:], f'D{n}', back, x, z))
        n += 1
    return n


FP_C = 'C_0805_2012Metric_Pad1.18x1.45mm_HandSolder'     # hand-fit 0805 (tree is a bare board, no JLC assembly)
FP_R = 'R_0805_2012Metric_Pad1.20x1.40mm_HandSolder'
CAP_DZ = 3.3                                              # cap centre below its LED centre (LED courtyard to cap courtyard ~0.3 mm)


def smd(b, lib, name, ref, value, x, z, rot=0, back=False):
    f = load(KFP + '/' + lib, name)
    f.SetReference(ref)
    f.SetValue(value)
    f.SetPosition(V(*K(x, z)))
    f.SetOrientationDegrees(rot)
    b.Add(f)
    if back:
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    return f


def inside(ps, f, m=0.6):
    """Every pad corner of f, grown by m, lies inside the board outline ps (edge clearance 0.5 mm + margin)."""
    for p in f.Pads():
        bb = p.GetBoundingBox()
        for x in (bb.GetLeft() - m * MM, bb.GetRight() + m * MM):
            for y in (bb.GetTop() - m * MM, bb.GetBottom() + m * MM):
                if not ps.Contains(pcbnew.VECTOR2I(int(x), int(y))):
                    return False
    return True


def ref_below(f, h=0.8):
    """Silk reference under the part (away from the LED above it), small, so it clears the LED outline."""
    t = f.Reference()
    t.SetTextSize(V(h, h))
    t.SetTextThickness(int(h * 0.15 * MM))
    t.SetPosition(f.GetPosition() + V(0, 1.75))
    t.SetTextAngleDegrees(0)


def place_caps(b, ps):
    """Cn decouples Dn: 100 nF 0805 directly below its LED, on the same face; above it if below is too near the edge."""
    for d in list(b.GetFootprints()):
        r = d.GetReference()
        if not (r.startswith('D') and r[1:].isdigit()):
            continue
        p = d.GetPosition()
        x, z = p.x / MM - X0, Y0 - p.y / MM
        f = smd(b, 'Capacitor_SMD.pretty', FP_C, 'C' + r[1:], '100nF', x, z - CAP_DZ, back=d.IsFlipped())
        if not inside(ps, f):
            f.SetPosition(V(*K(x, z + CAP_DZ)))
            print('cap', f.GetReference(), 'above its LED (edge)')
            assert inside(ps, f), f.GetReference()
            t = f.Reference()
            t.SetTextSize(V(0.8, 0.8))
            t.SetTextThickness(int(0.12 * MM))
            t.SetPosition(f.GetPosition() + V(0, -1.75))
            d.Reference().SetPosition(d.GetPosition() + V(0, 2.9))   # LED label moves under the LED, clear of the cap
        elif abs(x) < 0.1:                                           # star: label beside the cap, off the star outline
            ref_below(f)
            f.Reference().SetPosition(f.GetPosition() + V(2.9, 0))
            f.Reference().SetTextAngleDegrees(90)
        else:
            ref_below(f)


def joint(b, xpad, ref):
    """Bottom-side solder pads for the A-B right-angle joint (hand soldered): tree:Joint_AB_4Pad on the back face."""
    f = load(TREE_LIB, 'Joint_AB_4Pad')
    f.SetReference(ref)
    f.SetValue('A-B joint')
    f.SetPosition(V(*K(xpad, JOINT_Z[1][0])))
    b.Add(f)
    f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    for k, (z, nn) in enumerate(JOINT_Z):
        assert abs(f.FindPadByNumber(str(k + 1)).GetPosition().y / MM - K(xpad, z)[1]) < 1e-3
    f.Reference().SetVisible(False)
    f.Value().SetVisible(False)
    for (z, nn) in JOINT_Z:
        t = text(b, {'GND': 'G', 'DATA_B_TO_A': 'DBA', 'ANC_5V': '5V', 'DATA_A_TO_B': 'DAB'}[nn], K(xpad * 3.2, z)[0], K(xpad * 3.2, z)[1], pcbnew.B_SilkS, 1.0, True)
    return f


def save(b, path, title):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    link(b, os.path.splitext(path)[0] + '.kicad_sch')
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)
    pro = os.path.splitext(path)[0] + '.kicad_pro'
    d = json.load(open(os.path.join(ROOT, 'controller', 'controller.kicad_pro'), encoding='utf-8'))
    d.pop('sheets', None)
    d.pop('schematic', None)
    d.get('meta', {})['filename'] = os.path.basename(pro)
    json.dump(d, open(pro, 'w', encoding='utf-8', newline='\n'), indent=2)


ANC = {1: '/AUX3', 2: '/AUX2', 3: '/AUX4', 4: '/AUX1', 5: '/ANC_SCL', 6: 'GND', 7: '/ANC_SDA', 8: 'GND', 9: '/ANC_ID',
       10: 'GND', 11: '/ANC_DATA', 12: 'GND', 13: 'ANC_3V3', 14: 'GND', 15: 'ANC_5V', 16: 'ANC_5V'}

# ================= board A =================
A = new_board('S100-Mini Tree – board A', 'Front: 20 LEDs + star. Slot from the bottom. Legs locate in the baseplate.')
ps = body()
ps.BooleanAdd(star())
ps.BooleanAdd(rect(-NECK_HW, 104, NECK_HW, STAR_C))                   # neck: tree top -> star centre
for sx in (-1, 1):
    ps.BooleanAdd(rect(sx * 12, A_TAB_BOTTOM, sx * 18, 0.5))          # extended leg tab into the baseplate
ps = close_r(ps)                                                      # every inside corner >= ROUTER_R
for sx in (-1, 1):
    for xe, d in ((12, -1), (18, 1)):                                 # relief notches beside each tab root: the
        xa = sx * xe                                                  # bearing face stays flat, no router fillet
        xb = sx * (xe + d * 2 * NOTCH_R)
        n_ = rect(min(xa, xb), -2.0, max(xa, xb), NOTCH_R)
        n_.BooleanAdd(circle((xa + xb) / 2, NOTCH_R, NOTCH_R))
        ps.BooleanSubtract(n_)
ps.BooleanSubtract(slot(0, -5, H_LAP + 0.5 + ROUTER_R, 'high'))
ps.Simplify()
outline(A, ps)
n = place_leds(A, [(-x, z) for x, z in FRONT_A], 2 * len(FRONT_B) + 1)   # front: left side bottom -> top
fs = load(KFP + '/LED_SMD.pretty', 'LED_WS2812B-Mini_PLCC4_3.5x3.5mm')
fs.SetReference(f'D{n}'); fs.SetValue('WS2812B-MINI-V3J (Worldsemi C22371519)'); fs.SetPosition(V(*K(0, STAR_C))); A.Add(fs); n += 1
n = place_leds(A, list(reversed(FRONT_A)), n)                # front: right side top -> bottom
n = place_leds(A, [(-x, z) for x, z in BACK_A], n, back=True)            # back: left side up
fb = load(KFP + '/LED_SMD.pretty', 'LED_WS2812B-Mini_PLCC4_3.5x3.5mm')
fb.SetReference(f'D{n}'); fb.SetValue('WS2812B-MINI-V3J (Worldsemi C22371519)'); fb.SetDNP(True); fb.SetExcludedFromPosFiles(True)
fb.SetPosition(V(*K(0, STAR_C))); A.Add(fb); fb.Flip(fb.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT); n += 1
MARGINS.append(('board A', f'D{n - 1}', True, 0, STAR_C))
place_leds(A, list(reversed(BACK_A)), n, back=True)                   # back: right side down
joint(A, -2.2, 'JP1')                                        # back face, left of the slot (back quadrant)
text(A, 'S100-Mini Tree A', *K(-15, 9), pcbnew.F_SilkS, 1.5)
text(A, 'LO-003 Issue 0', *K(-15, 6.5), pcbnew.F_SilkS, 1.0)
text(A, 'Side 1', *K(-15, 4.2), pcbnew.F_SilkS, 1.0)
text(A, 'Side 2', *K(15, 9.0), pcbnew.B_SilkS, 1.0, True)
esd_logo(A, *K(-15, 14.0))                                   # above the name / ID / Side 1 block
if B_BOTTOM_Z:
    line(A, [K(-60, B_BOTTOM_Z), K(60, B_BOTTOM_Z)], pcbnew.Cmts_User, 0.1)
    text(A, f'board B bottom edge z={B_BOTTOM_Z}', *K(48, B_BOTTOM_Z + 1.5), pcbnew.Cmts_User, 1.0)
line(A, [K(-60, 0), K(60, 0)], pcbnew.Cmts_User, 0.1)
text(A, 'baseplate top surface z=0', *K(48, 1.5), pcbnew.Cmts_User, 1.0)
PSA = ps
# silkscreen star outline, both faces, 0.8 mm inside the board edge
so = star()
so.Deflate(int(0.8 * MM), pcbnew.CORNER_STRATEGY_ALLOW_ACUTE_CORNERS, int(0.005 * MM))
o = so.Outline(0)
pts = [(o.CPoint(i).x / MM, o.CPoint(i).y / MM) for i in range(o.PointCount())]
for lay in (pcbnew.F_SilkS, pcbnew.B_SilkS):
    line(A, pts + pts[:1], lay, 0.2)
place_caps(A, PSA)
import treeart
print('art A', treeart.decorate(A, PSA, K, star(), 1))
save(A, os.path.join(ROOT, 'tree', 'tree_a.kicad_pcb'), 'A')

# ================= board B =================
B = new_board('S100-Mini Tree – board B', 'Front: 20 LEDs. Slot from the top. PZ200-2-08-W pin header (C2906014) on the back face, ID + bulk C here.')
ps = body()
ps.BooleanSubtract(rect(-60, -10, 60, B_BOTTOM_Z))
ps.BooleanSubtract(rect(-60, B_TOP, 60, 200))
ps = close_r(ps)
ps.BooleanSubtract(slot(0, H_LAP - 0.5 - ROUTER_R, 300, 'low'))
ps.Simplify()
outline(B, ps)
place_leds(B, [(-x, z) for x, z in FRONT_B] + list(reversed(FRONT_B)), 1)              # B front first
place_leds(B, [(-x, z) for x, z in BACK_B] + list(reversed(BACK_B)), 2 * len(FRONT_B) + 2 * len(FRONT_A) + 1 + 2 * len(BACK_A) + 1 + 1, back=True)   # B back, end of chain
joint(B, +2.2, 'JP1')                                        # back face, right of the slot
hdr = load(CLIB, 'PinHeader_2x08_P2.00mm_Horizontal_HCTL_PZ200')
hdr.SetReference('J1')
hdr.SetValue('PZ200-2-08-W (hand-fit)')
hpos = V(*K(HDR_U, ZB + 4.0))
hdr.SetPosition(hpos)
hdr.SetOrientationDegrees(180)
B.Add(hdr)
hdr.Flip(hpos, pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
cy = hdr.GetBoundingBox(False)
if cy.GetBottom() / MM < Y0 - ZB:                            # preserve orientation against the unchanged mating datum
    hdr.SetOrientationDegrees(hdr.GetOrientationDegrees() + 180)
hdr.SetExcludedFromBOM(True)
hdr.SetExcludedFromPosFiles(True)
text(B, 'S100-Mini Tree B', *K(12, 9.0), pcbnew.F_SilkS, 1.5)
text(B, 'LO-004 Issue 0', *K(12, 6.5), pcbnew.F_SilkS, 1.0)
text(B, 'Side 1', *K(24, 6.5), pcbnew.F_SilkS, 1.0)
text(B, 'Side 2', *K(12, 9.0), pcbnew.B_SilkS, 1.0, True)
esd_logo(B, *K(12, 14.5))                                    # above the name / ID / Side 1 block
PSB = ps
place_caps(B, PSB)
# ID resistor and bulk cap: front face, just above J1 (back face), beside the pins they serve (ANC_ID pin 9 at u -14, ANC_5V 15/16 at u -8)
smd(B, 'Resistor_SMD.pretty', FP_R, 'R1', '1.10k 1%', -14.0, ZB + 9.0, rot=90)
smd(B, 'Capacitor_SMD.pretty', FP_C, 'C39', '10uF', -8.0, ZB + 9.0, rot=90)
print('art B', treeart.decorate(B, PSB, K, None, 7))
save(B, os.path.join(ROOT, 'tree', 'tree_b.kicad_pcb'), 'B')
for bd, ref, back, x, z in MARGINS:
    pp = PSA if bd.endswith('A') else PSB
    px, py = K(x, z)
    d = 1e9
    for k in range(pp.OutlineCount()):
        o = pp.Outline(k)
        for m in range(o.PointCount()):
            p1, p2 = o.CPoint(m), o.CPoint((m + 1) % o.PointCount())
            ax, ay, bx, by = p1.x / MM, p1.y / MM, p2.x / MM, p2.y / MM
            L = (bx - ax) ** 2 + (by - ay) ** 2
            t = 0 if L == 0 else max(0, min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / L))
            d = min(d, math.hypot(ax + t * (bx - ax) - px, ay + t * (by - ay) - py))
    need = 3.6 if back else 1.5
    if True:
        print('MARGIN', bd, ref, 'back' if back else 'front', round(d, 2))
HPADS = {int(p.GetNumber()): (p.GetPosition().x / MM - X0) for p in hdr.Pads()}
HROW = {int(p.GetNumber()): ('odd' if int(p.GetNumber()) % 2 else 'even') for p in hdr.Pads()}
print('B header pad u:', {k: round(v, 2) for k, v in sorted(HPADS.items())})
print('B header bbox bottom', hdr.GetBoundingBox(False).GetBottom() / MM, 'mating datum', Y0 - ZB, 'outline edge', Y0 - B_BOTTOM_Z, 'side', hdr.GetLayerName())

# ================= baseplate =================
TC = (210.0, 100.0)                                          # tree axis on the base
SC = (140.0, 105.0)                                          # S100-Mini board centre line x, front face y
# Strip only: extended 10 mm left of J1; otherwise just big enough for the receptacles and leg cut-outs.
# Stability comes from the 3D-printed enclosure it sits in, fixed with two M2.5 screws.
BX0, BY0 = 119.4, 83.3                                       # 10 mm left extension; upper leg cut-out top - 3
BW, BH = 227.0 - BX0, 119.0 - BY0                            # leg cut-out right + 3, J2 body bottom + 3
P = new_board('S100-Mini baseplate', 'Passive strip. Two 2x8 2.0 mm receptacles (hand-fit). Tree turned 45° to the viewer. Fits a 3D-printed enclosure.')
r = 3.0
pts = []
for cx, cy, a0 in ((BX0 + BW - r, BY0 + r, -90), (BX0 + BW - r, BY0 + BH - r, 0), (BX0 + r, BY0 + BH - r, 90), (BX0 + r, BY0 + r, 180)):
    pts += [(cx + r * math.cos(math.radians(a0 + 90 * k / 8)), cy + r * math.sin(math.radians(a0 + 90 * k / 8))) for k in range(9)]
base = poly(pts)
s2 = 1 / math.sqrt(2)
G = lambda X, Y: (TC[0] + (X + Y) * s2, TC[1] + (X - Y) * s2)   # tree global (X along A, Y along B) -> base KiCad


def rrect_g(xc, yc, L, W, ang, rr=0.5):
    """Rounded rectangle centred at KiCad (xc,yc), length L along angle ang (deg)."""
    out = []
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    hx, hy = L / 2 - rr, W / 2 - rr
    for (cx, cy, a0) in ((hx, -hy, -90), (hx, hy, 0), (-hx, hy, 90), (-hx, -hy, 180)):
        for k in range(7):
            a = math.radians(a0 + 90 * k / 6)
            px, py = cx + rr * math.cos(a), cy + rr * math.sin(a)
            out.append((xc + px * ca - py * sa, yc + px * sa + py * ca))
    return poly(out)


for X in (-15, 15):                                          # board A leg tabs (6 mm along A, 1.6 thick)
    xc, yc = G(X, 0)
    base.BooleanSubtract(rrect_g(xc, yc, 8.0, 2.0, 45, 1.0))   # obround: ends = R1.0 router radius, clear of the 6 x 1.6 tab
outline(P, base)

sock_lib = KFP + '/Connector_PinSocket_2.00mm.pretty'


def place_socket(ref, targets, label):
    f = load(sock_lib, 'PinSocket_2x08_P2.00mm_Vertical')
    loc = {int(p.GetNumber()): (p.GetPosition().x / MM, p.GetPosition().y / MM) for p in f.Pads()}
    # 2-D rigid fit (rotation only, no mirror) of socket pad k -> target k
    ks = sorted(targets)
    mx = sum(loc[k][0] for k in ks) / 16; my = sum(loc[k][1] for k in ks) / 16
    tx = sum(targets[k][0] for k in ks) / 16; ty = sum(targets[k][1] for k in ks) / 16
    sxx = sum((loc[k][0] - mx) * (targets[k][0] - tx) + (loc[k][1] - my) * (targets[k][1] - ty) for k in ks)
    sxy = sum((loc[k][0] - mx) * (targets[k][1] - ty) - (loc[k][1] - my) * (targets[k][0] - tx) for k in ks)
    th = math.atan2(sxy, sxx)
    res = max(math.hypot(tx + (loc[k][0] - mx) * math.cos(th) - (loc[k][1] - my) * math.sin(th) - targets[k][0],
                         ty + (loc[k][0] - mx) * math.sin(th) + (loc[k][1] - my) * math.cos(th) - targets[k][1]) for k in ks)
    renum = False
    if res > 0.05:
        # numbering is mirrored relative to the header: fit by geometry, then renumber pads to header pin numbers
        renum = True
        best = None
        for deg in range(0, 360, 45):
            c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
            pos = {k: (tx + (loc[k][0] - mx) * c - (loc[k][1] - my) * s, ty + (loc[k][0] - mx) * s + (loc[k][1] - my) * c) for k in ks}
            m = {}
            err = 0
            for k, (px, py) in pos.items():
                j = min(ks, key=lambda j: math.hypot(targets[j][0] - px, targets[j][1] - py))
                err = max(err, math.hypot(targets[j][0] - px, targets[j][1] - py))
                m[k] = j
            if len(set(m.values())) == 16 and (best is None or err < best[0]):
                best = (err, deg, m)
        res, deg, m = best
        th = math.radians(deg)
    # place: KiCad orientation is clockwise-positive in screen coords with y down -> use -th
    f.SetOrientationDegrees(-math.degrees(th))
    f.SetPosition(V(0, 0))
    org = f.FindPadByNumber('1').GetPosition()
    # position so that the pad centroid lands on the target centroid
    cx = sum(p.GetPosition().x for p in f.Pads()) / 16 / MM; cy = sum(p.GetPosition().y for p in f.Pads()) / 16 / MM
    f.SetPosition(V(tx - cx, ty - cy))
    f.SetReference(ref)
    f.SetValue(label)
    f.SetExcludedFromBOM(True)
    f.SetExcludedFromPosFiles(True)
    P.Add(f)
    for p in f.Pads():
        q = (p.GetPosition().x / MM, p.GetPosition().y / MM)
        j = min(ks, key=lambda j: math.hypot(targets[j][0] - q[0], targets[j][1] - q[1]))
        err = math.hypot(targets[j][0] - q[0], targets[j][1] - q[1])
        assert err < 0.05, (ref, p.GetNumber(), err)
        assert not renum                                       # pad numbers must match the schematic symbol
    return f, renum


# S100-Mini: J1 on the front face (toward the viewer, +y), pin 1 to the right; odd row farther from the board
J1X = {k: 7 - 2 * ((k - 1) // 2) for k in range(1, 17)}
t_s100 = {k: (SC[0] + 0.975 + J1X[k], SC[1] + ROW_H['odd' if k % 2 else 'even']) for k in range(1, 17)}
# Tree: header on B's back face (B at X=0, back face X=-0.8), contact at X=-0.8-h, Y=u
t_tree = {k: G(-0.8 - ROW_H[HROW[k]], HPADS[k]) for k in range(1, 17)}
f1, r1 = place_socket('J1', t_s100, 'S100-Mini socket (2x8 2.0 F, hand-fit)')
f2, r2 = place_socket('J2', t_tree, 'Tree socket (2x8 2.0 F, hand-fit)')
print('renumbered J1', r1, 'J2', r2)

# outlines for review on User.Comments / F.Fab
line(P, [(SC[0] - 15, SC[1]), (SC[0] + 15, SC[1]), (SC[0] + 15, SC[1] - 1.6), (SC[0] - 15, SC[1] - 1.6), (SC[0] - 15, SC[1])], pcbnew.Cmts_User)
text(P, 'S100-Mini PCB (edge-on), front face →viewer', SC[0], SC[1] - 4, pcbnew.Cmts_User, 1.2)
line(P, [(SC[0] - 25, SC[1] - 20), (SC[0] + 25, SC[1] - 20), (SC[0] + 25, SC[1] + 15), (SC[0] - 25, SC[1] + 15), (SC[0] - 25, SC[1] - 20)], pcbnew.Cmts_User, 0.1)
text(P, 'S100 model footprint TBD', SC[0], SC[1] - 22, pcbnew.Cmts_User, 1.2)
for X0_, Y0_, X1_, Y1_ in ((-42, 0, 42, 0), (0, -42, 0, 42)):
    line(P, [G(X0_, Y0_), G(X1_, Y1_)], pcbnew.Cmts_User, 0.3)
text(P, 'board A', *G(30, 4), pcbnew.Cmts_User, 1.2)
text(P, 'board B', *G(4, -30), pcbnew.Cmts_User, 1.2)
text(P, 'VIEWER ↓', BX0 + BW / 2, BY0 + BH + 4, pcbnew.Cmts_User, 2.0)
# labels in the free area between J1 (x <= 149.5) and J2 (x >= 189)
text(P, 'S100-Mini baseplate', 170, 94, pcbnew.F_SilkS, 1.5)
text(P, 'LO-005 Issue 0', 170, 97, pcbnew.F_SilkS, 1.5)
text(P, 'Side 1', 170, 100.5, pcbnew.F_SilkS, 1.5)
text(P, 'Side 2', 170, 94, pcbnew.B_SilkS, 1.5, True)
esd_logo(P, 170, 110)                                        # below "Side 1"
for i, (hx, hy) in enumerate(((BX0 + 4.5, BY0 + 4.5), (BX0 + BW - 4.5, BY0 + 4.5))):   # enclosure fixing, 4.5 mm from each corner
    h = load(KFP + '/MountingHole.pretty', 'MountingHole_2.7mm_M2.5')
    h.SetReference('H%d' % (i + 1))
    h.Reference().SetVisible(False)
    h.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_BOARD_ONLY)
    h.SetPosition(V(hx, hy))
    P.Add(h)
save(P, os.path.join(ROOT, 'plate', 'plate.kicad_pcb'), 'P')
print('tree socket centre', [round(v, 2) for v in G(-0.8 - 2.75, HDR_U)])

"""Generate the KiCad 10 schematics for tree board A, tree board B and the baseplate.
Usage: schgen.py <repo root>
Symbols are copied from the stock KiCad libraries and the controller library; UUIDs are deterministic
(uuid5 of project + reference) so treedraft.py can link the PCB footprints to them."""
import sys, os, re, uuid, io

ROOT = sys.argv[1]
KSYM = 'C:/Program Files/KiCad/10.0/share/kicad/symbols'
LIBS = {'LED': KSYM + '/LED.kicad_sym', 'Device': KSYM + '/Device.kicad_sym', 'power': KSYM + '/power.kicad_sym',
        'Connector_Generic': KSYM + '/Connector_Generic.kicad_sym',
        'controller': os.path.join(ROOT, 'controller', 'controller.kicad_sym')}
NS = uuid.UUID('6b1d3c52-8a0e-4c55-9d0e-3f6a2b7c9e11')
DATE = '2026-11-16'


def block_at(s, i):
    """Return end index (exclusive) of the s-expression starting at s[i] == '('."""
    d, k, ins = 0, i, False
    while True:
        c = s[k]
        if ins:
            if c == '\\':
                k += 1
            elif c == '"':
                ins = False
        elif c == '"':
            ins = True
        elif c == '(':
            d += 1
        elif c == ')':
            d -= 1
            if d == 0:
                return k + 1
        k += 1


_cache = {}


def libsym(lid):
    if lid in _cache:
        return _cache[lid]
    lib, name = lid.split(':')
    txt = _cache.setdefault(lib, io.open(LIBS[lib], encoding='utf-8').read())
    m = re.search(r'\(symbol\s+"%s"' % re.escape(name), txt)
    assert m, lid
    blk = txt[m.start():block_at(txt, m.start())]
    assert '(extends' not in blk, lid
    blk = '(symbol "%s"' % lid + blk[m.end() - m.start():]
    if lid == 'LED:WS2812B':
        blk = blk.replace('LED_SMD:LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm', FP_LED)
        blk = blk.replace('https://cdn-shop.adafruit.com/datasheets/WS2812B.pdf', LED_DATASHEET)
        blk = blk.replace('"RGB LED with integrated controller"',
                          '"RGB LED with integrated controller, 3.5 x 3.5 mm"')
        blk = blk.replace('LED*WS2812*PLCC*5.0x5.0mm*P3.2mm*',
                          'LED*WS2812B-Mini*PLCC4*3.5x3.5mm*')
    pins = {}
    for pm in re.finditer(r'\(pin\s+(\w+)\s+(\w+)\s*\(at\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\)', blk):
        tail = blk[pm.end():block_at(blk, pm.start())]
        num = re.search(r'\(number\s+"([^"]*)"', tail).group(1)
        pins[num] = (float(pm.group(3)), float(pm.group(4)), float(pm.group(5)), pm.group(1))
    props = {}
    for pm in re.finditer(r'\(property\s+"([^"]+)"\s+"((?:[^"\\]|\\.)*)"\s*\(at\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\)', blk):
        pb = blk[pm.start():block_at(blk, pm.start())]
        e = pb.index('(effects')
        props[pm.group(1)] = (float(pm.group(3)), float(pm.group(4)), float(pm.group(5)), pb[e:block_at(pb, e)],
                              '(hide yes)' in pb, pm.group(2))
    _cache[lid] = (blk, pins, props)
    return _cache[lid]


def rotp(dx, dy, rot):
    """Rotate a screen offset (y down) counter-clockwise on screen by rot degrees."""
    for _ in range((rot // 90) % 4):
        dx, dy = dy, -dx
    return dx, dy


def q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


def f(v):
    return ('%.4f' % v).rstrip('0').rstrip('.')


class Sheet:
    def __init__(self, proj, title, comments, paper='A3'):
        self.proj, self.title, self.comments, self.paper = proj, title, comments, paper
        self.root = str(uuid.uuid5(NS, proj + '/root'))
        self.items, self.used, self.npwr, self.nflg = [], [], 0, 0

    def uid(self, *k):
        return str(uuid.uuid5(NS, self.proj + '/' + '/'.join(map(str, k))))

    def sym(self, lid, ref, x, y, value=None, fp='', fields=(), in_bom=True, dnp=False, pos=True, show=('Reference', 'Value'),
            rot=0, ppos=None):
        blk, pins, props = libsym(lid)
        if lid not in self.used:
            self.used.append(lid)
        u = self.uid('sym', ref)
        out = ['  (symbol (lib_id %s) (at %s %s %d) (unit 1) (body_style 1) (exclude_from_sim no) (in_bom %s) (on_board %s)'
               ' (in_pos_files %s) (dnp %s) (uuid "%s")' % (q(lid), f(x), f(y), rot, 'yes' if in_bom else 'no',
                                                             'no' if ref.startswith('#') else 'yes', 'yes' if pos else 'no',
                                                             'yes' if dnp else 'no', u)]
        vals = {'Reference': ref, 'Value': value if value is not None else props['Value'][5], 'Footprint': fp,
                'Datasheet': props.get('Datasheet', (0, 0, 0, '', 1, ''))[5],
                'Description': props.get('Description', (0, 0, 0, '', 1, ''))[5]}
        order = ['Reference', 'Value', 'Footprint', 'Datasheet', 'Description']
        for k, v in fields:
            vals[k] = v
            order.append(k)
        for k in order:
            if k in props and k in ('Reference', 'Value'):
                px, py, pa, eff, hid, _ = props[k]
                hid = hid or k not in show
                if ppos and k in ppos:
                    dx, dy, just = ppos[k]
                    pa = 90 if rot in (90, 270) else 0          # field angle combines with the symbol rotation
                    eff = '(effects (font (size 1.27 1.27))%s)' % ('' if just == 'center' else ' (justify %s)' % just)
                else:
                    dx, dy = rotp(px, -py, rot)
                out.append('    (property %s %s (at %s %s %s)%s (show_name no) (do_not_autoplace no) %s)'
                           % (q(k), q(vals[k]), f(x + dx), f(y + dy), f(pa), ' (hide yes)' if hid else '', eff))
            else:
                out.append('    (property %s %s (at %s %s 0) (hide yes) (show_name no) (do_not_autoplace no) (effects (font (size 1.27 1.27))))'
                           % (q(k), q(vals[k]), f(x), f(y)))
        for n in pins:
            out.append('    (pin %s (uuid "%s"))' % (q(n), self.uid('pin', ref, n)))
        out.append('    (instances (project %s (path "/%s" (reference %s) (unit 1)))))' % (q(self.proj), self.root, q(ref)))
        self.items.append('\n'.join(out))
        res = {}
        for n, (px, py, a, _t) in pins.items():
            dx, dy = rotp(px, -py, rot)
            res[n] = (x + dx, y + dy, (a + rot) % 360)
        return res

    def junction(self, p):
        self.items.append('  (junction (at %s %s) (diameter 0) (color 0 0 0 0) (uuid "%s"))' % (f(p[0]), f(p[1]), self.uid('j', p)))

    def wire(self, a, b):
        self.items.append('  (wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))'
                          % (f(a[0]), f(a[1]), f(b[0]), f(b[1]), self.uid('w', a, b)))

    def label(self, name, x, y, ang):
        just = {0: 'left bottom', 90: 'left bottom', 180: 'right bottom', 270: 'right bottom'}[ang]
        self.items.append('  (label %s (at %s %s %d) (effects (font (size 1.27 1.27)) (justify %s)) (uuid "%s"))'
                          % (q(name), f(x), f(y), ang, just, self.uid('l', name, x, y)))

    def nc(self, p):
        self.items.append('  (no_connect (at %s %s) (uuid "%s"))' % (f(p[0]), f(p[1]), self.uid('nc', p)))

    def text(self, s, x, y, size=1.27, bold=False):
        self.items.append('  (text %s (exclude_from_sim no) (at %s %s 0) (effects (font (size %s %s)%s) (justify left top)) (uuid "%s"))'
                          % (q(s), f(x), f(y), size, size, ' (bold yes)' if bold else '', self.uid('t', s[:40], x, y)))

    def power(self, net, x, y, out=None):
        """Power symbol; `out` = screen direction (dx, dy) it points (default: GND down, rails up)."""
        self.npwr += 1
        gnd = net == 'GND'
        out = out or ((0, 1) if gnd else (0, -1))
        rot = ({(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270} if gnd else {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270})[out]
        pp = None
        if out[1] == 0:                                   # horizontal: keep the name readable beside the symbol
            pp = {'Value': (out[0] * (3.81 + 0.7 * len(net)), 0.0, 'center')}
        self.sym({'GND': 'power:GND', 'ANC_5V': 'controller:ANC_5V', 'ANC_3V3': 'controller:ANC_3V3'}[net],
                 '#PWR%03d' % self.npwr, x, y, value=net, rot=rot, ppos=pp)

    def flag(self, x, y):
        self.nflg += 1
        self.sym('power:PWR_FLAG', '#FLG%02d' % self.nflg, x, y)

    def stub(self, pin, kind, name=None, L=5.08):
        """Short wire outward from a pin end, then a label / power symbol / nothing."""
        x, y, a = pin
        import math
        dx, dy = -round(math.cos(math.radians(a))), round(math.sin(math.radians(a)))
        e = (x + dx * L, y + dy * L)
        self.wire((x, y), e)
        if kind == 'label':
            ang = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[(dx, dy)]
            self.label(name, e[0], e[1], ang)
        elif kind == 'power':
            self.power(name, *e, out=(dx, dy))
        return e

    def save(self, path):
        o = ['(kicad_sch', '  (version 20260306)', '  (generator "eeschema")', '  (generator_version "10.0")',
             '  (uuid "%s")' % self.root, '  (paper "%s")' % self.paper,
             '  (title_block (title %s) (date "%s") (rev "Issue 0 – DRAFT") (company "lukeore")' % (q(self.title), DATE)]
        o[-1] += ''.join(' (comment %d %s)' % (k + 1, q(c)) for k, c in enumerate(self.comments)) + ')'
        o.append('  (lib_symbols')
        for lid in self.used:
            o.append('    ' + libsym(lid)[0])
        o.append('  )')
        o += self.items
        o.append('  (sheet_instances (path "/" (page "1")))')
        o.append('  (embedded_fonts no))')
        io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(o) + '\n')


# ------------------------------------------------------------------ parts
FP_LED = 'LED_SMD:LED_WS2812B-Mini_PLCC4_3.5x3.5mm'
LED_VALUE = 'WS2812B-MINI-V3J'
LED_DATASHEET = 'https://www.lcsc.com/datasheet/C22371519.pdf'
FP_C = 'Capacitor_SMD:C_0805_2012Metric_Pad1.18x1.45mm_HandSolder'   # tree is a bare board: everything hand-fit
FP_R = 'Resistor_SMD:R_0805_2012Metric_Pad1.20x1.40mm_HandSolder'
FP_JOINT = 'tree:Joint_AB_4Pad'
FP_HDR = 'controller:PinHeader_2x08_P2.00mm_Horizontal_HCTL_PZ200'
FP_SKT = 'Connector_PinSocket_2.00mm:PinSocket_2x08_P2.00mm_Vertical'
STARS = {16: 'STAR (front)', 26: 'STAR (back)'}
PITCH = 25.4


def led(sh, n, x, y, back):
    note = ('Pixel %d' % n) + (' – ' + STARS[n] if n in STARS else '')
    assembly = ('Hand-fit on the back face after delivery (DNP at JLCPCB)'
                if back else 'JLC Standard PCBA, front face (Extended part)')
    p = sh.sym('LED:WS2812B', 'D%d' % n, x, y, LED_VALUE, FP_LED, dnp=back, pos=not back,
               fields=[('LCSC', 'C22371519'), ('Manufacturer', 'Worldsemi'), ('Assembly', assembly),
                       ('Pixel', note)])
    sh.power('ANC_5V', *p['1'][:2])
    sh.power('GND', *p['3'][:2])
    if n in STARS:
        sh.text(STARS[n], x + 2.54, y + 13.97, 1.27, True)
    return p['4'], p['2']          # DIN, DOUT


def chain(sh, refs, x0, y, back, din_label, dout_label):
    """One row of LEDs wired DOUT -> DIN; labels (or a no-connect) at the row ends."""
    prev = None
    for k, n in enumerate(refs):
        din, dout = led(sh, n, x0 + k * PITCH, y, back)
        if prev is None:
            sh.stub(din, 'label', din_label)
        else:
            sh.wire(prev[:2], din[:2])
        prev = dout
    if dout_label:
        sh.stub(prev, 'label', dout_label)
    else:
        sh.nc(prev)


def caps(sh, refs, x0, y, title):
    """Decoupling bank: one 100 nF per LED, ANC_5V / GND rails."""
    sh.text(title, x0 - 5.08, y - 16.51)
    tops, bots = [], []
    for k, n in enumerate(refs):
        p = sh.sym('Device:C', 'C%d' % n, x0 + k * 12.7, y, '100nF', FP_C,
                   fields=[('MPN', 'YAGEO CC0805KRX7R9BB104'), ('LCSC', 'C49678'), ('Assembly', 'Hand-fit (tree is a bare board)'),
                           ('Placement', 'next to D%d, same face' % n)])
        tops.append(p['1'][:2])
        bots.append(p['2'][:2])
    for a, b in zip(tops, tops[1:]):
        sh.wire(a, b)
    for a, b in zip(bots, bots[1:]):
        sh.wire(a, b)
    sh.power('ANC_5V', *tops[0])
    sh.power('GND', *bots[0])


def joint(sh, x, y, board):
    p = sh.sym('Connector_Generic:Conn_01x04', 'JP1', x, y, 'A-B joint', FP_JOINT, in_bom=False, pos=False,
               fields=[('Assembly', 'Not a part: right-angle solder fillets between board A and board B pads (back faces, beside the slot)')])
    sh.stub(p['1'], 'power', 'GND', 2.54)
    sh.stub(p['2'], 'label', 'DATA_B_TO_A', 15.24)
    sh.stub(p['3'], 'power', 'ANC_5V', 2.54)
    sh.stub(p['4'], 'label', 'DATA_A_TO_B', 15.24)
    sh.text('Board-to-board joint (TREE-02)\n1 GND   2 DATA B→A (after pixel 10)\n3 ANC_5V   4 DATA A→B (after pixel 30)\n'
            'Pads on the back face of board %s, x = %s2.2 mm from the slot centre, z = 24 / 30 / 36 / 42 mm.'
            % (board, '−' if board == 'A' else '+'), x - 15.24, y + 12.7)


def header(sh, pins, roles, L=5.08):
    """Wire a 2xN header: labels, outward power symbols, no-connects; same-net power pins in adjacent rows share a short bus."""
    groups = {}
    for n, (x, y, a) in pins.items():
        r = roles.get(int(n))
        if r is None:
            sh.nc((x, y))
        elif r in ('GND', 'ANC_5V', 'ANC_3V3'):
            groups.setdefault((r, a), []).append(int(n))
        else:
            sh.stub((x, y, a), 'label', r, L)
    for (r, a), ns in groups.items():
        ns.sort()
        runs, cur = [], [ns[0]]
        for n in ns[1:]:                                  # adjacent rows (pin numbers 2 apart) form one bus
            if n - cur[-1] == 2:
                cur.append(n)
            else:
                runs.append(cur)
                cur = [n]
        runs.append(cur)
        for run in runs:
            if len(run) == 1:
                sh.stub(pins[str(run[0])], 'power', r, L)
                continue
            ends = [sh.stub(pins[str(n)], None, None, L) for n in run]
            for e1, e2 in zip(ends, ends[1:]):
                sh.wire(e1, e2)
            mid = ends[(len(ends) - 1) // 2]
            for e in ends[1:-1]:
                sh.junction(e)
            if mid in (ends[0], ends[-1]):
                sh.junction(mid)
            sh.stub((mid[0], mid[1], a), 'power', r, 5.08)


def flags(sh, x, y, nets):
    for k, nn in enumerate(nets):
        xx = x + k * 25.4
        sh.power(nn, xx, y)
        sh.wire((xx, y), (xx + 10.16, y))
        sh.flag(xx + 10.16, y)


# ------------------------------------------------------------------ tree board A
A = Sheet('tree_a', 'S100-Mini Tree – board A',
          ['Board A: slot from the bottom, integral star, legs into the baseplate (TREE-01–07).',
           'Chain on this board: pixels 11–30 (D11–D30). Data in/out via joint JP1.',
           'Dn is pixel n of the 38-LED chain.'])
A.text('S100-Mini Tree – board A', 25.4, 20.32, 2.54, True)
A.text('- Front face (JLC Standard PCBA; C22371519 is an Extended part): D11–D21 WS2812B-MINI-V3J. D16 is the star, front.\n'
       '- Back face (hand-fitted, DNP at JLC): D22–D30 WS2812B-MINI-V3J. D26 is the star, back.\n'
       '- C11–C30: one 100 nF X7R 0805 per LED (hand-fit), next to its LED on the same face.\n'
       '- Power and data come from board B through the joint JP1; there is no connector on board A.',
       25.4, 26.67)
joint(A, 50.8, 63.5, 'A')
flags(A, 152.4, 55.88, ['ANC_5V', 'GND'])
A.text('Front face – pixels 11–21 (left side up, star, right side down)', 25.4, 88.9, 1.5, True)
chain(A, list(range(11, 22)), 45.72, 109.22, False, 'DATA_B_TO_A', 'A_FRONT_TO_BACK')
A.text('Back face – pixels 22–30, hand-fitted (left side up, star, right side down)', 25.4, 134.62, 1.5, True)
chain(A, list(range(22, 31)), 45.72, 154.94, True, 'A_FRONT_TO_BACK', 'DATA_A_TO_B')
caps(A, list(range(11, 31)), 45.72, 200.66, 'Decoupling: one 100 nF X7R 0805 per LED (C49678), hand-fit – each next to its LED, same face')
A.save(os.path.join(ROOT, 'tree', 'tree_a.kicad_sch'))

# ------------------------------------------------------------------ tree board B
B = Sheet('tree_b', 'S100-Mini Tree – board B',
          ['Board B: slot from the top; J1 (C2906014) on the back; ID R1, bulk C39 (TREE-01–07).',
           'Chain on this board: pixels 1–10 (D1–D10) then, after board A, pixels 31–38 (D31–D38).',
           'Dn is pixel n of the 38-LED chain.'])
B.text('S100-Mini Tree – board B', 25.4, 20.32, 2.54, True)
B.text('- J1: same 2x8 2.0 mm right-angle pin header as the S100-Mini J1 (HCTL PZ200-2-08-W, C2906014, unshrouded), hand-fitted on the back face; plugs into the baseplate.\n'
       '  Uses ANC_5V, GND, ANC_DATA and ANC_ID only (TREE-05). ANC_3V3, I2C and AUX1-4 are not connected.\n'
       '- R1: ANC-IF ID1 "Tree v1", 1.10 k 1 % from ANC_ID to GND (IF-E41). Nothing else on ANC_ID.\n'
       '- C39: bulk capacitance on ANC_5V, next to J1 (ANC-IF limit 100 uF total; 10 uF + 38 x 100 nF = 13.8 uF).\n'
       '- No pull-up or series resistor on ANC_DATA: the host has the 220 R series resistor and 10 k pull-down (IF-E11).',
       25.4, 26.67)
hx, hy = 63.5, 73.66
pj = B.sym('Connector_Generic:Conn_02x08_Odd_Even', 'J1', hx, hy, 'PZ200-2-08-W', FP_HDR, in_bom=False, pos=False,
           fields=[('LCSC', 'C2906014'), ('Manufacturer', 'HCTL'), ('Description2', '2.0 mm 2x8P right-angle pin header, unshrouded'),
                   ('Assembly', 'Hand-fit after delivery (not placed by JLCPCB), back face')])
ROLE = {6: 'GND', 8: 'GND', 10: 'GND', 12: 'GND', 14: 'GND', 15: 'ANC_5V', 16: 'ANC_5V', 9: 'ANC_ID', 11: 'ANC_DATA'}
header(B, pj, ROLE)
B.text('J1 pin use (ANC-IF): 1 AUX3, 2 AUX2, 3 AUX4, 4 AUX1, 5 SCL, 7 SDA, 13 ANC_3V3 – not used on the tree', hx - 25.4, hy + 17.78)
pr = B.sym('Device:R', 'R1', 101.6, 73.66, '1.10k 1%', FP_R, ppos={'Reference': (2.54, -1.27, 'left'), 'Value': (2.54, 1.27, 'left')},
           fields=[('MPN', 'UNI-ROYAL 0805W8F1101T5E'), ('LCSC', 'TBC – any 1.10 kΩ 1 % 0805'),
                   ('Assembly', 'Hand-fit, front face, next to J1'), ('Function', 'ANC-IF ID1 "Tree v1" (IF-E41)')])
B.stub(pr['1'], 'label', 'ANC_ID', 2.54)
B.power('GND', *pr['2'][:2])
pc = B.sym('Device:C', 'C39', 124.46, 73.66, '10uF', FP_C,
           fields=[('MPN', 'Samsung CL21A106KAYNNNE'), ('LCSC', 'C15850'), ('Assembly', 'Hand-fit, front face, next to J1'),
                   ('Function', 'Bulk capacitance on ANC_5V (TREE-03, ANC-IF §5.1 ≤ 100 uF)')])
B.power('ANC_5V', *pc['1'][:2])
B.power('GND', *pc['2'][:2])
joint(B, 180.34, 63.5, 'B')
flags(B, 266.7, 55.88, ['ANC_5V', 'GND'])
B.text('Front face – pixels 1–10 (left side up, right side down)', 25.4, 106.68, 1.5, True)
chain(B, list(range(1, 11)), 45.72, 127.0, False, 'ANC_DATA', 'DATA_B_TO_A')
B.text('Back face – pixels 31–38, hand-fitted, end of chain (left side up, right side down)', 25.4, 152.4, 1.5, True)
chain(B, list(range(31, 39)), 45.72, 172.72, True, 'DATA_A_TO_B', None)
caps(B, list(range(1, 11)) + list(range(31, 39)), 45.72, 218.44,
     'Decoupling: one 100 nF X7R 0805 per LED (C49678), hand-fit – each next to its LED, same face')
B.save(os.path.join(ROOT, 'tree', 'tree_b.kicad_sch'))

# ------------------------------------------------------------------ baseplate
P = Sheet('plate', 'S100-Mini baseplate',
          ['Passive: two receptacles wired pin for pin by function. Spec v0.19 BASE-01–04.',
           'No components other than the two hand-fitted receptacles (BASE-02).',
           'Receptacle part to be confirmed against the PZ200-2-08-W pin header (BASE-04).'], paper='A4')
P.text('S100-Mini baseplate', 25.4, 20.32, 2.54, True)
P.text('- J1 takes the S100-Mini J1 (PZ200-2-08-W 2x8 2.0 mm pin header, C2906014); J2 takes the tree board B J1 (same part).\n'
       '- Both receptacles: straight THT 2x8 2.0 mm female header, hand-fitted. Candidates: HanElectricity 2005FV-2x8P (C18722940),\n'
       '  CJT A2005HWV-2x8P (C225307) – check mating with the PZ200-2-08-W pins first (BASE-04, open item 8).\n'
       '- Every ANC-IF signal is passed through, so a future ancillary board can use the same baseplate.\n'
       '- No key on a plain female header: orientation is set by the mechanics (tree leg slots, S100 enclosure).',
       25.4, 26.67)
NAMES = {1: 'AUX3', 2: 'AUX2', 3: 'AUX4', 4: 'AUX1', 5: 'ANC_SCL', 6: 'GND', 7: 'ANC_SDA', 8: 'GND', 9: 'ANC_ID', 10: 'GND',
         11: 'ANC_DATA', 12: 'GND', 13: 'ANC_3V3', 14: 'GND', 15: 'ANC_5V', 16: 'ANC_5V'}
for ref, x, val, use in (('J1', 76.2, 'S100-Mini socket', 'Mates with the S100-Mini J1 (PZ200-2-08-W)'),
                         ('J2', 190.5, 'Tree socket', 'Mates with the tree board B J1 (PZ200-2-08-W)')):
    p = P.sym('Connector_Generic:Conn_02x08_Odd_Even', ref, x, 99.06, val, FP_SKT, in_bom=False, pos=False,
              fields=[('LCSC', 'C18722940 (candidate, BASE-04 TBC)'), ('Assembly', 'Hand-fit (baseplate has no JLC assembly)'),
                      ('Function', use)])
    header(P, p, NAMES, 7.62)
    P.text(use, x - 15.24, 124.46)
flags(P, 101.6, 152.4, ['ANC_5V', 'ANC_3V3', 'GND'])
P.save(os.path.join(ROOT, 'plate', 'plate.kicad_sch'))

# ------------------------------------------------------------------ library tables
for d in ('tree', 'plate'):
    io.open(os.path.join(ROOT, d, 'sym-lib-table'), 'w', encoding='utf-8', newline='\n').write(
        '(sym_lib_table\n  (version 7)\n  (lib (name "controller")(type "KiCad")(uri "${KIPRJMOD}/../controller/controller.kicad_sym")'
        '(options "")(descr "S100 project symbols (ANC power symbols)"))\n)\n')
print('ok', len(A.items), len(B.items), len(P.items))

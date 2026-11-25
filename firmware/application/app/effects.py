# Tree lighting functions (TREE-04). Each renders full-brightness RGB into a bytearray;
# brightness and the current limit are applied afterwards (power.finish).
# Function numbers shown on the display are 1-based indexes into FUNCTIONS.
import math


class Rand:
    """Small deterministic LCG, identical on every port."""

    def __init__(self, seed=12345):
        self.s = seed

    def next(self, n):
        self.s = (self.s * 1103515245 + 12345) & 0x7FFFFFFF
        return (self.s >> 8) % n


def hsv(h, s=255, v=255):
    """h, s, v 0-255 -> (r, g, b)."""
    h &= 255
    region = h // 43
    rem = (h - region * 43) * 6
    p = v * (255 - s) // 255
    q = v * (255 - (s * rem) // 255) // 255
    t = v * (255 - (s * (255 - rem)) // 255) // 255
    if region == 0:
        return v, t, p
    if region == 1:
        return q, v, p
    if region == 2:
        return p, v, t
    if region == 3:
        return p, q, v
    if region == 4:
        return t, p, v
    return v, p, q


def tri(t, period):
    """Triangle wave 0..255..0 over period."""
    x = (t % period) * 510 // period
    return x if x <= 255 else 510 - x


def put(buf, i, r, g, b):
    j = 3 * i
    buf[j] = r
    buf[j + 1] = g
    buf[j + 2] = b


GOLD = (255, 170, 0)


def _star(buf, board, t, level=255):
    r, g, b = GOLD
    for i in board['star']:
        put(buf, i, r * level // 255, g * level // 255, b * level // 255)


def warm_white(buf, board, t, st):
    for i in range(board['count']):
        put(buf, i, 255, 140, 40)
    _star(buf, board, t, 180 + tri(t, 3000) * 75 // 255)


PALETTE = ((255, 0, 0), (0, 200, 0), (0, 60, 255), (255, 110, 0), (180, 0, 255))


def multicolour(buf, board, t, st):
    for i in range(board['count']):
        r, g, b = PALETTE[i % len(PALETTE)]
        put(buf, i, r, g, b)
    _star(buf, board, t)


def twinkle(buf, board, t, st):
    n = board['count']
    lv = st.get('lv')
    if lv is None:
        lv = st['lv'] = bytearray(n)
        st['rnd'] = Rand()
    rnd = st['rnd']
    if rnd.next(4) == 0:
        lv[rnd.next(n)] = 255
    for i in range(n):
        x = lv[i]
        put(buf, i, 40 + x * 215 // 255, 25 + x * 230 // 255, 8 + x * 247 // 255)
        lv[i] = x * 7 // 8
    _star(buf, board, t)


def rainbow_rise(buf, board, t, st):
    for i, (x, h, face) in enumerate(board['geometry']):
        r, g, b = hsv(h * 2 - t // 8)
        put(buf, i, r, g, b)


def chase(buf, board, t, st):
    n = board['count']
    head = (t // 40) % n
    hue = t // 30
    for i in range(n):
        d = (head - i) % n
        v = 255 >> d if d < 8 else 0
        r, g, b = hsv(hue + i * 4, 255, v)
        put(buf, i, r, g, b)


def candy_cane(buf, board, t, st):
    for i, (x, h, face) in enumerate(board['geometry']):
        phase = (h + face * 10 + x // 4 + t // 25) % 30
        if phase < 15:
            put(buf, i, 255, 0, 0)
        else:
            put(buf, i, 255, 255, 255)
    _star(buf, board, t)


def snowfall(buf, board, t, st):
    top = board['height']
    for i, (x, h, face) in enumerate(board['geometry']):
        lane = (face * 2 + (1 if x > 0 else 0)) * 37
        y = top - ((t // 12 + lane) % (top + 30))          # flake height in this lane
        d = abs(h - y)
        v = 255 - d * 12 if d < 21 else 0
        base = 10
        put(buf, i, base + v * 245 // 255, base + v * 245 // 255, base + 20 + v * 225 // 255)
    _star(buf, board, t, 120)


def breathe(buf, board, t, st):
    v = 30 + tri(t, 4000) * 225 // 255
    for i in range(board['count']):
        put(buf, i, 0, v, v // 6)
    _star(buf, board, t)


def star_only(buf, board, t, st):
    for i in range(board['count']):
        put(buf, i, 0, 0, 0)
    _star(buf, board, t, 140 + tri(t, 1200) * 115 // 255)


def red_green(buf, board, t, st):
    flip = (t // 1000) & 1
    for i in range(board['count']):
        if (i + flip) & 1:
            put(buf, i, 255, 0, 0)
        else:
            put(buf, i, 0, 220, 0)
    _star(buf, board, t)


RUNG_GAP = 6          # mm; a height jump bigger than this starts a new rung
FACE_OFFSET = 3       # mm; nominal distance of a face's LEDs from its board's plane
# Which way board B's front faces: +1 = towards your left as you look at A front,
# -1 = towards your right. Flip it if the spiral jumps across the tree instead of
# walking round it.
B_FRONT_SIDE = 1


def _plan_angle(x, face):
    """Plan-view angle of a pixel around the trunk. Board A runs along the X axis with
    its front facing +Y; board B runs along Y with its front facing +X (B_FRONT_SIDE).
    x is as seen looking at the face, so it flips sign between a board's front and back."""
    if face == 0:                       # A front
        px, py = -x, FACE_OFFSET
    elif face == 2:                     # A back
        px, py = x, -FACE_OFFSET
    elif face == 1:                     # B front
        px, py = FACE_OFFSET, x
    else:                               # B back
        px, py = -FACE_OFFSET, -x
    if face in (1, 3) and B_FRONT_SIDE < 0:
        px, py = -px, -py               # B turned round: its front faces -X
    return math.atan2(py, px)


def spiral_steps(board):
    """Pixel groups in spiral order: bottom rung first, round the tree, then up.
    Each rung is a band of similar heights; the star pixels light together as the last step."""
    star = board['star']
    rest = [i for i in range(board['count']) if i not in star]
    rest.sort(key=lambda i: board['geometry'][i][1])
    rungs = []
    last_h = None
    for i in rest:
        h = board['geometry'][i][1]
        if last_h is None or h - last_h > RUNG_GAP:
            rungs.append([])
        rungs[-1].append(i)
        last_h = h
    steps = []
    for rung in rungs:
        rung.sort(key=lambda i: _plan_angle(board['geometry'][i][0], board['geometry'][i][2]))
        steps.extend((i,) for i in rung)
    if star:
        steps.append(tuple(star))
    return steps


SPIRAL_DIM = 64       # background white level, before global brightness (25 read as off at 50 %)
SPIRAL_RISE = 80      # ms to brighten
SPIRAL_HOLD = 150     # ms at full
SPIRAL_FALL = 80      # ms back to dim; the next pixel starts straight after


def spiral(buf, board, t, st):
    steps = st.get('steps')
    if steps is None:
        steps = st['steps'] = spiral_steps(board)
    for i in range(board['count']):
        put(buf, i, SPIRAL_DIM, SPIRAL_DIM, SPIRAL_DIM)
    period = SPIRAL_RISE + SPIRAL_HOLD + SPIRAL_FALL
    k = (t // period) % len(steps)
    ph = t % period
    if ph < SPIRAL_RISE:
        v = SPIRAL_DIM + (255 - SPIRAL_DIM) * ph // SPIRAL_RISE
    elif ph < SPIRAL_RISE + SPIRAL_HOLD:
        v = 255
    else:
        v = 255 - (255 - SPIRAL_DIM) * (ph - SPIRAL_RISE - SPIRAL_HOLD) // SPIRAL_FALL
    for i in steps[k]:
        put(buf, i, v, v, v)


SPIRAL_FULL_HOLD = 3000   # ms with every pixel lit before the spiral fill reverses


def spiral_fill(buf, board, t, st):
    """Spiral that leaves each pixel lit: fills bottom to top, holds, then runs the same
    timeline backwards so pixels drop back to dim from the star down."""
    steps = st.get('steps')
    if steps is None:
        steps = st['steps'] = spiral_steps(board)
    period = SPIRAL_RISE + SPIRAL_HOLD + SPIRAL_FALL
    fill = len(steps) * period
    c = t % (2 * fill + SPIRAL_FULL_HOLD)
    if c < fill:
        tau = c
    elif c < fill + SPIRAL_FULL_HOLD:
        tau = fill
    else:
        tau = 2 * fill + SPIRAL_FULL_HOLD - c       # reverse: time-mirror of the fill
    for k, grp in enumerate(steps):
        e = tau - k * period
        if e <= 0:
            v = SPIRAL_DIM
        elif e >= SPIRAL_RISE:
            v = 255
        else:
            v = SPIRAL_DIM + (255 - SPIRAL_DIM) * e // SPIRAL_RISE
        for i in grp:
            put(buf, i, v, v, v)


FUNCTIONS = (
    ('Warm white', warm_white),
    ('Multicolour', multicolour),
    ('Twinkle', twinkle),
    ('Rainbow rise', rainbow_rise),
    ('Chase', chase),
    ('Candy cane', candy_cane),
    ('Snowfall', snowfall),
    ('Breathe', breathe),
    ('Star only', star_only),
    ('Red and green', red_green),
    ('Spiral', spiral),
    ('Spiral fill', spiral_fill),
)

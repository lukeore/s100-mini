# Unit tests: ID decode, button decode/events, segment encoding, power limiter, effects.
import board_constants as K
from app import anc_id, buttons, display, effects, power, boards


def test_id_decode_codes():
    for code, nominal in anc_id.CODES:
        assert anc_id.decode(nominal) == code, code
        assert anc_id.decode(nominal + 0.039) == code
        assert anc_id.decode(nominal - 0.039) == code


def test_id_decode_none_invalid():
    assert anc_id.decode(1.0) == anc_id.NONE
    assert anc_id.decode(0.97) == anc_id.NONE
    assert anc_id.decode(0.0) == anc_id.INVALID
    assert anc_id.decode(0.049) == anc_id.INVALID
    assert anc_id.decode(0.15) == anc_id.INVALID        # between ID1 and ID2
    assert anc_id.decode(0.95) == anc_id.INVALID        # between DEV and NONE


def test_id_tree_resistor():
    ratio = 1100 / (1100 + K.R_ID_PULLUP)
    assert anc_id.decode(ratio) == 'ID1'


def _raw(v):
    return int(v / K.VREF * K.ADC_FULL)


def test_button_decode_windows():
    assert buttons.decode(_raw(3.3)) == buttons.NONE
    assert buttons.decode(_raw(1.65)) == buttons.BTN1
    assert buttons.decode(_raw(1.06)) == buttons.BTN2
    assert buttons.decode(_raw(0.80)) == buttons.BOTH


def _feed(b, raw, t0, ms):
    ev = []
    for t in range(t0, t0 + ms, 10):
        ev += b.poll(raw, t, lambda a, c: a - c)
    return ev, t0 + ms


def test_button_short_and_debounce():
    b = buttons.Buttons()
    ev, t = _feed(b, _raw(3.3), 0, 100)
    ev2, t = _feed(b, _raw(1.65), t, 20)                  # 2 samples: below debounce
    ev3, t = _feed(b, _raw(3.3), t, 100)
    assert ev + ev2 + ev3 == []
    ev, t = _feed(b, _raw(1.65), t, 200)
    ev2, t = _feed(b, _raw(3.3), t, 100)
    assert ev == [] and ev2 == [('short', buttons.BTN1)]


def test_button_long_fires_once_while_held():
    b = buttons.Buttons()
    ev, t = _feed(b, _raw(1.06), 0, 1500)
    assert ev == [('long', buttons.BTN2)]
    ev, t = _feed(b, _raw(3.3), t, 100)
    assert ev == []                                       # no short after a long


def test_button_staggered_both_is_both():
    b = buttons.Buttons()
    ev, t = _feed(b, _raw(1.65), 0, 80)                   # BTN1 first
    ev2, t = _feed(b, _raw(0.80), t, 1200)                # then both
    assert ('long', buttons.BOTH) in ev + ev2


def test_button_stuck_both_ignored():
    b = buttons.Buttons()
    ev, t = _feed(b, _raw(0.80), 0, 31000)
    assert ev == [('long', buttons.BOTH)]
    assert b.stuck
    ev, t = _feed(b, _raw(0.80), t, 2000)
    assert ev == []
    ev, t = _feed(b, _raw(3.3), t, 100)
    assert not b.stuck and ev == []


def test_segment_digits():
    assert display.encode('88') == (0x7F, 0x7F)
    assert display.encode('88.') == (0x7F, 0xFF)
    assert display.encode('0.1') == (0x77 | 0x80, 0x60)
    assert display.encode('F1') == (display.A | display.E | display.F | display.G, 0x60)
    assert display.encode('5') == (0, 0x5D)


def test_segment_limit_drops_dp():
    d1, d2 = display.limit_segments(0x7F, 0xFF, 14)
    assert (d1, d2) == (0x7F, 0x7F)
    assert display.count_bits(d1) + display.count_bits(d2) == 14


def test_power_limit_full_white():
    n = 38
    rgb = bytearray(b'\xff' * (3 * n))
    out = bytearray(3 * n)
    ma = power.finish(rgb, out, 100, K.LED_MA_PER_CH, K.LED_IDLE_MA, K.ANC_LIMIT_MA)
    assert ma <= K.ANC_LIMIT_MA
    assert ma > K.ANC_LIMIT_MA - 20                       # uses most of the budget


def test_power_no_scaling_when_under_limit():
    rgb = bytearray(3 * 38)
    rgb[0], rgb[1], rgb[2] = 100, 50, 25
    out = bytearray(3 * 38)
    power.finish(rgb, out, 100, K.LED_MA_PER_CH, K.LED_IDLE_MA, K.ANC_LIMIT_MA)
    assert (out[0], out[1], out[2]) == (50, 100, 25)     # GRB order, unscaled


def test_effects_render_every_function():
    board = boards.get('ID1')
    buf = bytearray(3 * board['count'])
    for name, fn in effects.FUNCTIONS:
        st = {}
        for t in (0, 20, 1000, 12345):
            fn(buf, board, t, st)
        assert len(buf) == 3 * board['count'], name


def test_spiral_order():
    board = boards.get('ID1')
    steps = effects.spiral_steps(board)
    flat = [i for s in steps for i in s]
    assert sorted(flat) == list(range(board['count']))          # every pixel exactly once
    assert steps[-1] == board['star']                            # star last, together
    bands = ((20, 30), (35, 50), (55, 70), (85, 95))             # rungs of tree v1
    band = [next(r for r, (lo, hi) in enumerate(bands) if lo <= board['geometry'][s[0]][1] <= hi)
            for s in steps[:-1]]
    assert band == sorted(band)                                  # climbs, never drops a rung
    assert [band.count(r) for r in range(4)] == [10, 10, 8, 8]


def test_spiral_one_pixel_lit():
    board = boards.get('ID1')
    buf = bytearray(3 * board['count'])
    st = {}
    effects.spiral(buf, board, effects.SPIRAL_RISE + 10, st)     # first step, holding
    lit = [i for i in range(board['count']) if buf[3 * i] == 255]
    assert lit == [st['steps'][0][0]]
    assert all(buf[3 * i] == effects.SPIRAL_DIM for i in range(board['count']) if i not in lit)


def test_spiral_fill_cycle():
    board = boards.get('ID1')
    n = board['count']
    buf = bytearray(3 * n)
    st = {}
    period = effects.SPIRAL_RISE + effects.SPIRAL_HOLD + effects.SPIRAL_FALL
    fill = len(effects.spiral_steps(board)) * period

    def levels(t):
        effects.spiral_fill(buf, board, t, st)
        return [buf[3 * i] for i in range(n)]

    assert levels(0) == [effects.SPIRAL_DIM] * n                       # starts all dim
    half = levels(fill // 2)
    first, last = st['steps'][0][0], st['steps'][-1][0]
    assert half[first] == 255 and half[last] == effects.SPIRAL_DIM     # filling from the bottom
    assert levels(fill + 1500) == [255] * n                            # full hold
    back = levels(fill + effects.SPIRAL_FULL_HOLD + fill // 2)
    assert back == half                                                # reverse mirrors the fill
    assert max(levels(2 * fill + effects.SPIRAL_FULL_HOLD - 1)) <= effects.SPIRAL_DIM + 5  # back to dim


def test_tree_geometry_matches_count():
    board = boards.get('ID1')
    assert len(board['geometry']) == board['count'] == 38
    for i in board['star']:
        assert board['geometry'][i][1] == 126

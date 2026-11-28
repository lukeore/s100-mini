"""Browser bridge (firmware_spec SW-08). Runs on the MicroPython webassembly port.

Reuses the hardware models in hal.hal_sim unchanged; only the clock source and the
I/O to the page are different. The page calls these functions through runPython().
"""
import json

import board_constants as K
from hal.hal_sim import Sim, USB_BUDGET_MA
from app import effects

_sim = None
_board = 'tree'
_last = None
_speed = 1.0
_paused = False
_log = []
PLC_FILE = '/app/plcapp.iplc'          # written by sim.js when application/plcapp.iplc exists


def _plc_program():
    try:
        with open(PLC_FILE, 'rb') as f:
            return f.read()
    except OSError:
        return None


def init(board='tree'):
    global _sim, _board, _last
    _board = board
    settings = _sim.hw.settings if _sim else None
    _sim = Sim(board, settings=settings, plc_program=_plc_program())
    _last = None


def power_cycle():
    keep = (_sim.hw.btn1, _sim.hw.btn2, _sim.hw.extra_load_ma, _sim.hw.display_i2c_fail,
            _sim.hw.board_i2c_stuck, _sim.hw.dev_p2_responds, _sim.hw.trip_ma)
    init(_board)
    h = _sim.hw
    h.btn1, h.btn2, h.extra_load_ma, h.display_i2c_fail, h.board_i2c_stuck, h.dev_p2_responds, h.trip_ma = keep
    _log.append('-- power cycle --')


def advance(now_ms):
    """Run the simulation up to real time now_ms (scaled by speed), at most 50 ticks per call."""
    global _last
    if _last is None or _paused:
        _last = now_ms
        return
    budget = (now_ms - _last) * _speed
    steps = int(budget // K.TICK_MS)
    if steps <= 0:
        return
    _last += steps * K.TICK_MS / _speed
    resets = _sim.resets
    for _ in range(min(steps, 50)):
        _sim.step()
    if _sim.resets != resets:
        _log.append('-- watchdog reset --')
    if steps > 50:
        _last = now_ms


def set_input(key, value):
    global _speed, _paused, _board
    h = _sim.hw
    if key == 'btn1':
        h.btn1 = bool(value)
    elif key == 'btn2':
        h.btn2 = bool(value)
    elif key == 'board':
        h.plug(value)                    # hot-plug (IF-E61: the firmware must survive it)
        _board = value
    elif key == 'extra_load_ma':
        h.extra_load_ma = float(value)
    elif key == 'trip_ma':
        h.trip_ma = float(value)
    elif key == 'display_i2c_fail':
        h.display_i2c_fail = bool(value)
    elif key == 'board_i2c_stuck':
        h.board_i2c_stuck = bool(value)
    elif key == 'dev_p2_responds':
        h.dev_p2_responds = bool(value)
    elif key == 'speed':
        _speed = float(value)
    elif key == 'paused':
        _paused = bool(value)


def command(line):
    _sim.send(line)


def state():
    s = _sim
    h = s.hw
    a = s.app
    anc = a.anc
    out = s.output()
    lines = _log + out
    del _log[:]
    lit = h.xl.lit()
    usb, xiao, disp, host, ancm = h.usb_breakdown()
    return json.dumps({
        'usb': {'total': round(usb, 1), 'xiao': xiao, 'disp': round(disp, 1), 'segs': h.segments_lit(),
                'host': host, 'anc': round(ancm, 1), 'budget': USB_BUDGET_MA},
        'seg': [lit[0], lit[1]],
        'text': h.display_text(),
        'pixels': list(h.pixels),
        'board': _board,
        'anc_en': h.anc_en,
        'anc_5v': h.anc_5v,
        'fault_n': h.fault_n,
        'data': h.data_mode,
        'aux': h.aux_modes[1:],
        'hw_ma': round(h.current_ma, 1),
        'fw_ma': round(a.ma, 1),
        'trip_ma': h.trip_ma,
        'state': anc.state,
        'code': anc.code,
        'profile': anc.profile,
        'user_on': anc.user_on,
        'faults': a.faults.codes(),
        'fn': a.fn,
        'fn_name': effects.FUNCTIONS[a.fn - 1][0],
        'live': a.live,
        'plc': a.plc.active,
        'plc_saved': a.plc_saved,
        'bri': a.brightness,
        'boot': a.boot,
        'stuck': a.buttons.stuck,
        'uptime_ms': s.clock[0],
        'resets': s.resets,
        'max_lit_on': h.max_lit_while_on,
        'settings': h.settings,
        'cdc': lines,
        'speed': _speed,
        'paused': _paused,
    })

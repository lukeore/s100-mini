# PLC mode scenarios (firmware_spec §7), run against the simulated hardware.
# Programs are built with the VM's own container builder (lib/mp_ironplc_vm/module/tests),
# plus one real IronPLC-compiled example from lib/mp_ironplc_vm/.examples.
import sys

import board_constants as K
from hal import api
from hal.hal_sim import Sim
from app import plc as P

LIB = None
for _p in sys.path:
    if _p.replace('\\', '/').endswith('mp_ironplc_vm/module'):
        LIB = _p
        break
sys.path.append(LIB + '/tests')
import builder as B  # noqa: E402


def prog(ops, in_n=P.IN_SLOTS, out_n=P.OUT_SLOTS, trap=False):
    """A program over S100-sized images. ops, run in order each scan:
    ('k', value, dst)   proc_out[dst] := value
    ('in', src, dst)    proc_out[dst] := proc_in[src]
    ('acc', src, dst)   proc_out[dst] := proc_out[dst] + proc_in[src]"""
    consts = [0, in_n * 8]

    def c(v):
        if v not in consts:
            consts.append(v)
        return consts.index(v)

    init = B.load_const(0) + B.store_var(0) + B.load_const(1) + B.store_var(1) + B.RET_VOID
    scan = B.load_const(c(0)) + B.load_array(0, 0) + B.POP          # touch both images so their
    scan += B.load_const(c(0)) + B.load_array(1, 1) + B.POP         # sizes are inferred
    for op, a, dst in ops:
        if op == 'k':
            scan += B.load_const(c(a))
        elif op == 'in':
            scan += B.load_const(c(a)) + B.load_array(0, 0)
        elif op == 'acc':
            scan += B.load_const(c(dst)) + B.load_array(1, 1)
            scan += B.load_const(c(a)) + B.load_array(0, 0) + B.ADD_I32
        scan += B.load_const(c(dst)) + B.store_array(1, 1)
    if trap:
        scan += B.load_const(c(1)) + B.load_const(c(0)) + B.DIV_I32 + B.POP
    scan += B.RET_VOID
    return B.build(
        [(0, init, 0, 0), (1, scan, 0, 0)],
        constants=consts,
        num_variables=2,
        data_region_bytes=(in_n + out_n) * 8,
        debug_vars=[(0, 26, 'proc_in'), (1, 26, 'proc_out')],
        arrays=[(10, in_n, 0, 8), (10, out_n, 0, 8)],
    )


STAR = (('k', 1, P.O_ANC_REQ), ('k', 0xFFC000, P.O_PIX + 15), ('k', 1, P.O_DSP_MODE), ('k', 42, P.O_DSP_NUM))


def out_values(s):
    line = [l for l in s.cmd('PLC OUT?') if l.startswith('PLC OUT')][0]
    return [int(v) for v in line.split()[2:]]


def test_image_sizes():
    s = Sim('tree', boot=False, plc_program=prog(STAR))
    assert s.cmd('PLC ON')[0] == 'PLC RUN %d' % len(prog(STAR))
    assert s.app.plc.in_bytes == 256 and s.app.plc.out_bytes == 512


def test_enter_with_btn1_long_runs_program_and_saves():
    s = Sim('tree', boot=False, plc_program=prog(STAR))
    s.output()
    s.press(1, 1100)
    assert s.app.plc.active
    assert any(l.startswith('PLC RUN') for l in s.output())
    assert s.hw.settings['plc'] is True                  # PLC-07: saved straight away
    assert s.hw.display_text() == 'PL'                   # entry message
    s.run(1600)
    assert s.hw.display_text() == '42'                   # DSP_MODE 1
    assert s.hw.anc_en == 1
    px = s.hw.pixels
    r, g, b = px[45], px[46], px[47]                     # pixel 16, the front star
    assert r > g > 0 and b == 0
    assert sum(px) == r + g + b                          # every other pixel dark
    assert s.app.fn == 1                                 # function untouched


def test_btn1_long_leaves_and_clears_saved_mode():
    s = Sim('tree', boot=False, plc_program=prog(STAR))
    s.cmd('PLC ON')
    s.run(100)
    s.output()
    s.press(1, 1100)
    assert not s.app.plc.active
    assert 'PLC OFF button' in s.output()
    assert s.hw.settings['plc'] is False
    assert s.hw.display_text() == 'Ld'
    s.run(1600)
    assert s.hw.display_text() == '0.1'                  # function 01 running again


def test_short_presses_reach_program_long_presses_do_not():
    ops = (('acc', P.I_BTN1_SHORT, P.O_USB_OUT), ('acc', P.I_BTN2_SHORT, P.O_USB_OUT + 1),
           ('acc', P.I_BOTH_SHORT, P.O_USB_OUT + 2))
    s = Sim('tree', boot=False, plc_program=prog(ops))
    s.cmd('PLC ON')
    s.press(1, 100)
    s.press(1, 100)
    s.press(2, 100)
    s.press(3, 100)
    bri = s.app.brightness
    s.press(2, 1100)                                     # long: brightness step, not the program
    assert out_values(s)[:3] == [2, 1, 1]
    assert s.app.brightness != bri
    assert s.app.plc.active


def test_anc_request_gates_the_port():
    s = Sim('tree', boot=False, plc_program=prog((('in', P.I_USB_IN, P.O_ANC_REQ),)))
    s.cmd('PLC ON')
    s.run(200)
    assert s.hw.anc_en == 0                              # ANC_REQ = USB_IN[0] = 0
    assert s.cmd('PLC IN 0 1')[0] == 'OK PLC IN 0 1'
    s.run(200)
    assert s.hw.anc_en == 1
    s.cmd('PLC IN 0 0')
    s.run(100)
    assert s.hw.anc_en == 0
    s.cmd('PLC OFF')
    s.run(200)
    assert s.hw.anc_en == 1                              # user switch alone decides again


def test_runs_without_board_and_reports_board_codes():
    s = Sim('none', boot=False, plc_program=prog((('in', P.I_BOARD, P.O_USB_OUT),)))
    assert s.cmd('PLC ON')[0].startswith('PLC RUN')
    assert out_values(s)[0] == -1                        # no board
    s.run(1600)
    assert s.hw.display_text() == '--'
    s.hw.plug('reserved')                                # ID2: no definition -> F3
    s.run(1200)
    assert s.app.plc.active                              # F3 does not stop PLC mode
    assert out_values(s)[0] == -2
    s.hw.plug('tree')
    s.run(3500)                                          # ID poll, then 2 s stable: F3 clears
    assert out_values(s)[0] == 1


def test_missing_program():
    s = Sim('tree', boot=False)
    assert s.cmd('PLC ON')[0] == 'PLC NONE'
    assert s.hw.display_text() == 'nP'
    assert not s.app.plc.active
    s.output()
    s.press(1, 1100)
    assert 'PLC NONE' in s.output()


def test_load_error_raises_f7_cleared_by_press():
    s = Sim('tree', boot=False, plc_program=b'not a container')
    assert s.cmd('PLC ON')[0] == 'ERR PLC load failed'
    s.run(50)
    assert s.app.faults.active('F7')
    assert s.hw.display_text() == 'F7'
    s.press(1, 100)
    assert not s.app.faults.active('F7')
    assert s.app.fn == 1                                 # the clearing press did nothing else


def test_trap_leaves_mode_with_f7():
    s = Sim('tree', boot=False, plc_program=prog((), trap=True))
    r = s.cmd('PLC ON')
    assert 'PLC TRAP V4001' in r
    assert not s.app.plc.active and s.app.faults.active('F7')
    assert s.hw.settings['plc'] is False


def test_resumes_after_power_cycle():
    s = Sim('tree', settings={'fn': 3, 'bri': 50, 'plc': True}, plc_program=prog(STAR))
    s.run(2100)
    assert s.app.plc.active
    assert any(l.startswith('PLC RUN') for l in s.output())


def test_no_resume_after_watchdog_reset():
    s = Sim('tree', settings={'fn': 3, 'bri': 50, 'plc': True}, plc_program=prog(STAR),
            reset_cause=api.RESET_WDT)
    s.run(2100)
    assert not s.app.plc.active
    assert s.app.faults.active('F7')
    assert 'PLC OFF watchdog' in s.output()
    assert s.hw.settings['plc'] is False


def test_resumes_after_user_interrupt_reset():
    # PLC-07c: an mpremote upload stops main.py; the watchdog reset that follows is marked as a
    # user interrupt, so PLC mode resumes, with the newly copied program.
    s = Sim('tree', settings={'fn': 3, 'bri': 50, 'plc': True}, plc_program=prog(STAR),
            reset_cause=api.RESET_USER)
    s.run(2100)
    assert s.app.plc.active
    assert not s.app.faults.active('F7')
    assert s.hw.settings['plc'] is True
    s.app.hal.user_stop()                                # a no-op off target


def test_pix_refused_fn_bri_accepted():
    s = Sim('tree', boot=False, plc_program=prog(STAR))
    s.cmd('PLC ON')
    assert s.cmd('PIX ALL 1 2 3')[0] == 'ERR PLC mode'
    assert s.cmd('FN 5')[0] == 'OK FN 05'
    s.cmd('PLC OFF')
    s.run(1600)
    assert s.hw.display_text() == '0.5'


def test_raw_segments():
    seg = 0x6077                                         # digit 1 '0' (0x77), digit 2 '1' (0x60)
    s = Sim('tree', boot=False, plc_program=prog((('k', 2, P.O_DSP_MODE), ('k', seg, P.O_DSP_SEG))))
    s.cmd('PLC ON')
    s.run(1600)
    assert s.hw.xl.lit() == (0x77, 0x60)


def test_p3_aux_and_pwm():
    ops = (('k', 1, P.O_ANC_REQ), ('k', 2, P.O_AUX1), ('k', 1, P.O_AUX1 + 1),
           ('k', 250, P.O_DATA), ('k', 1000, P.O_DATA_HZ))
    s = Sim('dev', boot=False, plc_program=prog(ops))
    s.cmd('ANC PROFILE 3')
    s.cmd('PLC ON')
    s.run(200)
    assert s.app.anc.state == 'RUN'
    assert s.hw.aux_modes[1] == api.AUX_OUT and s.hw.aux_out[1] == 1
    assert s.hw.aux_modes[2] == api.AUX_OUT and s.hw.aux_out[2] == 0
    assert s.hw.aux_modes[3] == api.AUX_IN_PD
    assert s.hw.data_pwm == (1000, 250)
    s.cmd('PLC OFF')
    assert s.hw.aux_modes[1] == api.AUX_IN_PD and s.hw.data_pwm is None


def test_inputs_reach_program():
    ops = (('k', 1, P.O_ANC_REQ), ('in', P.I_ANC_ON, P.O_USB_OUT), ('in', P.I_PROFILE, P.O_USB_OUT + 1),
           ('in', P.I_FN, P.O_USB_OUT + 2), ('in', P.I_BRI, P.O_USB_OUT + 3),
           ('in', P.I_SCAN, P.O_USB_OUT + 4), ('in', P.I_USB_IN + 7, P.O_USB_OUT + 5),
           ('in', P.I_AUX4_MV, P.O_USB_OUT + 6), ('in', P.I_ANC_MA, P.O_USB_OUT + 7))
    s = Sim('tree', boot=False, plc_program=prog(ops))
    s.cmd('FN 7')
    s.cmd('PLC ON')
    s.cmd('PLC IN 7 -123456')
    s.run(500)
    v = out_values(s)
    assert v[0] == 1 and v[1] == 1 and v[2] == 7 and v[3] == s.app.brightness
    assert v[4] > 10 and v[5] == -123456 and v[6] == 0 and v[7] > 0


def test_ironplc_compiled_example():
    # Compiled by IronPLC: proc_in ARRAY[0..9] OF BYTE, proc_out ARRAY[0..4] OF UINT,
    # proc_out[0] := count (so ANC_REQ is set), proc_out[1] := proc_in[0]*255 + proc_in[1].
    with open(LIB + '/../.examples/program.iplc', 'rb') as f:
        data = f.read()
    s = Sim('tree', boot=False, plc_program=data)
    assert s.cmd('PLC ON')[0] == 'PLC RUN %d' % len(data)
    s.run(200)
    assert s.app.plc.in_bytes == 80 and s.app.plc.out_bytes == 40
    assert s.app.plc.scans > 5 and s.hw.anc_en == 1
    assert s.cmd('PLC PEEK count')[0].startswith('PLC PEEK count ')
    assert s.cmd('PLC POKE count 1000')[0] == 'OK PLC POKE count 1000'
    assert s.cmd('PLC?')[0].startswith('PLC STATE=RUN')

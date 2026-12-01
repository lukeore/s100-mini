# Scenario tests against the simulated hardware (plc_sim.md Phase 2).
import board_constants as K
from hal.hal_sim import Sim
from app import effects


def test_power_up_sequence():
    s = Sim('tree')
    assert s.hw.anc_en == 0
    s.run(100)
    assert s.hw.display_text() == '88.'                  # lamp test, all 16 with ANC off
    assert s.hw.anc_en == 0
    s.run(1000)
    assert s.hw.display_text() == '0.2'                  # version
    assert s.hw.anc_en == 0
    s.run(1000)
    assert s.hw.anc_en == 1
    assert s.hw.data_mode == 'ws2812'
    assert s.hw.display_text() == '0.1'                  # function 01, Hz DP = running
    assert s.hw.frames > 0
    assert s.hw.wdt_ms == K.WDT_MS


def test_data_held_low_before_stream():
    s = Sim('tree')
    seen = []
    while s.hw.anc_en == 0:
        s.step()
    seen.append(s.hw.data_mode)
    assert seen == ['low']
    s.run(20)
    assert s.hw.data_mode == 'ws2812'


def test_no_board_shows_dashes():
    s = Sim('none', boot=False)
    s.run(100)
    assert s.hw.anc_en == 0
    assert s.hw.display_text() == '--'


def test_invalid_id_f3_stays_off():
    for board in ('short', 'reserved'):
        s = Sim(board, boot=False)
        s.run(3000)
        assert s.hw.anc_en == 0, board
        assert s.hw.display_text() == 'F3', board
        assert any('FAULT F3' in l for l in s.output()), board


def test_id_change_while_running_f3():
    s = Sim('tree', boot=False)
    s.run(200)
    assert s.hw.anc_en == 1
    s.output()
    s.hw.plug('none')
    s.run(1100)
    assert s.hw.anc_en == 0
    assert s.hw.display_text() == 'F3'
    s.run(2500)                                          # stable for 2 s: F3 clears
    assert s.hw.display_text() == '--'
    s.hw.plug('tree')
    s.run(1200)
    assert s.hw.anc_en == 1


def test_power_limit_on_hardware():
    s = Sim('tree', boot=False)
    s.cmd('BRI 100')
    s.cmd('PIX ALL 255 255 255')
    s.run(100)
    assert s.hw.current_ma <= K.ANC_LIMIT_MA + 1
    assert s.hw.fault_n == 1
    assert s.app.ma <= K.ANC_LIMIT_MA


def test_f1_retry_then_latch_then_recover():
    s = Sim('tree', boot=False)
    s.run(100)
    s.output()
    s.hw.extra_load_ma = 500                             # short on the ancillary board
    s.run(100)
    assert s.hw.anc_en == 0
    assert s.hw.display_text() == 'F1'
    for _ in range(K.F1_RETRIES):
        s.run(K.F1_RETRY_MS + 100)                       # each retry trips again
    s.run(K.F1_RETRY_MS * 2)
    assert s.app.anc.state == 'LATCHED'
    assert s.hw.anc_en == 0
    s.hw.extra_load_ma = 0                               # fault removed
    s.press(1, 100)                                      # any button press recovers
    s.run(100)
    assert s.hw.anc_en == 1
    assert s.app.fn == 1                                 # the press did not change function
    s.run(K.F1_CLEAR_MS + 100)
    assert s.hw.display_text() == '0.1'


def test_f1_anc_on_recovers():
    s = Sim('tree', boot=False)
    s.hw.extra_load_ma = 500
    s.run(12000)
    assert s.app.anc.state == 'LATCHED'
    s.hw.extra_load_ma = 0
    s.output()
    assert s.cmd('ANC ON') == ['OK ANC ON', 'FAULT CLEAR F1']
    s.run(50)
    assert s.hw.anc_en == 1


def test_display_failure_f4_tree_keeps_running():
    s = Sim('tree', boot=False)
    s.run(100)
    s.output()
    s.hw.display_i2c_fail = True
    s.cmd('FN 2')                                        # forces a display write
    s.run(200)
    assert s.app.faults.active('F4')
    assert s.hw.anc_en == 1
    f = s.hw.frames
    s.run(200)
    assert s.hw.frames > f
    s.hw.display_i2c_fail = False
    s.run(1500)
    assert not s.app.faults.active('F4')
    assert s.hw.display_text() == '0.2'


def test_segment_budget_with_anc_on():
    s = Sim('tree', boot=False)
    s.hw.max_lit_while_on = 0
    for n in range(1, len(effects.FUNCTIONS) + 1):
        s.cmd('FN %d' % n)
    s.run(100)
    assert s.hw.max_lit_while_on <= K.DISPLAY_MAX_SEGMENTS


def test_buttons_change_function_and_brightness():
    s = Sim('tree', boot=False)
    s.press(1, 100)
    assert s.app.fn == 2
    s.press(2, 100)
    s.press(2, 100)
    assert s.app.fn == len(effects.FUNCTIONS)
    b = s.app.brightness
    s.press(2, 1200)
    assert s.app.brightness > b
    s.press(3, 1200)                                     # both long: ANC off
    assert s.hw.anc_en == 0
    s.press(3, 1200)
    s.run(50)
    assert s.hw.anc_en == 1


def test_commands_and_errors():
    s = Sim('tree', boot=False)
    assert s.cmd('VER?') == ['VER ' + K.VERSION]
    assert s.cmd('FN 3') == ['OK FN 03']
    assert s.cmd('FN 99') == ['ERR FN range 1-%d' % len(effects.FUNCTIONS)]
    assert s.app.fn == 3
    assert s.cmd('BRI 101') == ['ERR BRI range 0-100']
    assert s.cmd('BRI x') == ['ERR bad number']
    assert s.cmd('BOGUS')[0].startswith('ERR')
    assert s.cmd('ANC PROFILE 2') == ['ERR PROFILE needs a DEV board']
    assert s.cmd('ANC OFF') == ['OK ANC OFF']
    assert s.hw.anc_en == 0


def test_stat_fields():
    s = Sim('tree', boot=False)
    s.run(100)
    line = s.cmd('STAT?')[0]
    for field in ('FN=01', 'BRI=', 'ANC=ON', 'EN=1', 'BOARD=ID1', 'PROFILE=P1', 'MA=', 'FAULTS=-', 'UPTIME='):
        assert field in line, field


def test_pix_live_mode():
    s = Sim('tree', boot=False)
    s.cmd('BRI 100')
    assert s.cmd('PIX 16 255 0 0') == ['OK PIX']
    s.run(K.MESSAGE_MS)                                  # brightness message first
    assert s.hw.pixels[15 * 3] == 255 and s.hw.pixels[0] == 0
    assert s.hw.display_text() == 'PC'
    assert s.cmd('PIX 39 1 1 1')[0].startswith('ERR')
    s.cmd('PIX OFF')
    s.run(50)
    assert s.hw.display_text() == '0.1'


def test_settings_persist_rate_limited():
    s = Sim('tree', boot=False)
    s.cmd('FN 4')
    s.cmd('BRI 75')
    s.run(5000)
    assert s.hw.settings is None
    s.run(6000)
    assert s.hw.settings == {'fn': 4, 'bri': 75, 'plc': False}
    s2 = Sim('tree', settings=s.hw.settings, boot=False)
    assert s2.app.fn == 4 and s2.app.brightness == 75


def test_watchdog_resets_and_anc_off():
    s = Sim('tree', boot=False)
    s.run(100)
    assert s.hw.anc_en == 1
    s.app.tick = lambda: None                            # main loop stalls
    s.run(K.WDT_MS + 100)
    assert s.resets == 1
    assert s.hw.anc_en == 0                              # ANC off after reset


def test_dev_board_p2_handshake_and_passthrough():
    s = Sim('dev', boot=False)
    s.run(100)
    assert s.hw.anc_en == 0                              # DEV waits for a profile
    assert s.cmd('ANC PROFILE 2') == ['OK ANC PROFILE 2']
    s.run(1000)
    assert s.app.anc.p2_ok == 'DEV-SIM 1.0'
    assert s.cmd('ANC TX hello', 50) == ['OK ANC TX', 'ANC RX ECHO hello']


def test_dev_board_p2_no_pong_f5():
    s = Sim('dev', boot=False)
    s.hw.dev_p2_responds = False
    s.cmd('ANC PROFILE 2')
    s.run(2000)
    assert s.app.faults.active('F5')
    s.output()
    assert s.cmd('ANC TX hi')[0].startswith('ERR')


def test_board_i2c_stuck_f6_drops_anc():
    s = Sim('dev', boot=False)
    s.cmd('ANC PROFILE 3')
    s.run(100)
    assert s.cmd('ANC I2C SCAN') == ['OK I2C 0x48']
    s.hw.board_i2c_stuck = True
    out = s.cmd('ANC I2C SCAN')
    assert out[0].startswith('ERR')
    assert s.app.faults.active('F6')
    assert s.hw.anc_en == 0                              # held bus released by switching off
    s.hw.board_i2c_stuck = False
    s.run(1500)
    assert s.hw.display_text() == 'F6'                   # host display bus works again


def test_usb_current_includes_display_leds():
    from hal import hal_sim
    s = Sim('tree')
    s.run(100)                                           # lamp test "88.": 15 LEDs, ANC off
    total, xiao, disp, host, ancm = s.hw.usb_breakdown()
    assert s.hw.segments_lit() == 15
    assert abs(disp - (hal_sim.XL9555_MA + 15 * hal_sim.SEG_MA)) < 0.01
    assert ancm == 0 and abs(total - (xiao + disp + host)) < 0.01
    s.cmd('BRI 100')
    s.cmd('PIX ALL 255 255 255')
    s.run(2000)                                          # worst normal case: ANC at its limit
    total = s.hw.usb_breakdown()[0]
    assert total <= hal_sim.USB_BUDGET_MA, total

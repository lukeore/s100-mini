# Application: ties the modules together. Tick-driven and non-blocking (SW-06):
# the platform calls tick() every K.TICK_MS; all timing comes from hal.ticks_ms().
import board_constants as K
from app import anc as anc_mod
from app import anc_id, buttons, effects, power
from app import plc as plc_mod
from app.display import Display
from app.faults import Faults
from hal import api

BRIGHT_STEPS = (10, 25, 50, 75, 100)

# BOARD input codes (§7.4)
BOARD_CODES = {'ID1': 1, 'ID2': 2, 'ID3': 3, 'ID4': 4, anc_id.DEV: 9}
BOARD_NONE = -1
BOARD_INVALID = -2


class App:
    def __init__(self, hal):
        self.hal = hal
        self.faults = Faults()
        self.anc = anc_mod.Anc(hal, self.faults)
        self.display = Display(hal)
        self.buttons = buttons.Buttons()
        self.plc = plc_mod.Plc()
        self.fn = 1
        self.brightness = 50
        self.plc_saved = False
        self.live = False
        self.ma = 0.0
        self.boot = 'lamp'
        self._t0 = 0
        self._t_frame = None
        self._t_msg = None
        self._msg = ''
        self._t_dirty = None
        self._cdc_rx = b''
        self._fx_state = {}
        self._rgb = bytearray(0)
        self._grb = bytearray(0)
        self._dark = False            # send one dark frame (leaving PLC mode)
        # PLC scan timing and the P3 pin state it has applied
        self._t_scan = None
        self._t_plc_last = None
        self._plc_us = 0
        self._plc_run = None
        self._plc_aux = [None] * 5
        self._plc_data = None

    # ---------------- start-up (firmware_spec §3) ----------------
    def start(self):
        h = self.hal
        now = h.ticks_ms()
        self._t0 = now
        h.onboard_leds_off()
        self.anc._isolate()                           # step 1
        s = h.settings_load() or {}
        fn = s.get('fn', 1)
        if 1 <= fn <= len(effects.FUNCTIONS):
            self.fn = fn
        bri = s.get('bri', 50)
        if 0 <= bri <= 100:
            self.brightness = bri
        self.plc_saved = bool(s.get('plc', False))
        self.boot = 'lamp'                            # step 2
        self.display.show('88.')

    def _boot_tick(self, now):
        d = self.hal.ticks_diff(now, self._t0)
        if self.boot == 'lamp' and d >= K.BOOT_LAMP_MS:
            self.boot = 'version'
            major, minor = K.VERSION.split('.')[:2]
            self.display.show(major[-1] + '.' + minor[-1])
        elif self.boot == 'version' and d >= K.BOOT_LAMP_MS + K.BOOT_VERSION_MS:
            self.boot = None
            self.anc.power_up(now)                    # steps 3-4
            self.hal.wdt_start(K.WDT_MS)              # step 5
            if self.plc_saved:
                self._plc_resume(now)                 # PLC-07a / PLC-07b

    # ---------------- main tick ----------------
    def tick(self):
        h = self.hal
        now = h.ticks_ms()
        if self.boot:
            self._boot_tick(now)
        else:
            h.wdt_feed()
            self._buttons(now)
            self.anc.tick(now)
            if self.plc.active:
                self._plc_tick(now)
            self._frame(now)
            self._settings(now)
        self._cdc(now)
        self._update_display(now)
        for line in self.anc.rx_lines:
            self.send('ANC RX ' + line)
        self.anc.rx_lines = []
        for ev in self.faults.events:
            self.send(ev)
        self.faults.events = []

    # ---------------- buttons (UI-03, UI-04, §4.5) ----------------
    def _buttons(self, now):
        for kind, key in self.buttons.poll(self.hal.adc_buttons(), now, self.hal.ticks_diff):
            if self.faults.active('F1') and self.anc.state in (anc_mod.RETRY, anc_mod.LATCHED):
                self.anc.recover(now)                 # any press clears a latched F1
                continue
            if self.faults.active('F7'):
                self.faults.clear('F7')               # any press clears F7, and does nothing else
                continue
            if self.plc.active:
                # PLC mode: short presses go to the program, long presses stay with the firmware
                if kind == 'short':
                    self.plc.press(key)
                elif key == buttons.BTN1:
                    self.plc_exit('button', now)
                elif key == buttons.BTN2:
                    self._brightness_step(now)
                elif key == buttons.BOTH:
                    self._toggle_anc(now)
                continue
            if kind == 'short' and key == buttons.BTN1:
                self.set_fn(self.fn % len(effects.FUNCTIONS) + 1, now)
            elif kind == 'short' and key == buttons.BTN2:
                self.set_fn((self.fn - 2) % len(effects.FUNCTIONS) + 1, now)
            elif kind == 'long' and key == buttons.BTN1:
                self.send(self.plc_enter(now))
            elif kind == 'long' and key == buttons.BTN2:
                self._brightness_step(now)
            elif kind == 'long' and key == buttons.BOTH:
                self._toggle_anc(now)

    def _brightness_step(self, now):
        nxt = BRIGHT_STEPS[0]
        for b in BRIGHT_STEPS:
            if b > self.brightness:
                nxt = b
                break
        self.set_brightness(nxt, now)

    def _toggle_anc(self, now):
        self.anc.set_user_on(not self.anc.user_on, now)
        self.message('on' if self.anc.user_on else 'oF', now)

    def set_fn(self, n, now):
        self.fn = n
        self.live = False
        self._fx_state = {}
        self._dirty(now)

    def set_brightness(self, b, now):
        self.brightness = b
        self._dirty(now)
        self.message('b' + ('F' if b >= 100 else str(b // 10)), now)

    def message(self, text, now):
        self._msg, self._t_msg = text, now

    # ---------------- PLC mode (§7) ----------------
    def plc_enter(self, now):
        """Enter PLC mode (PLC-04/05). Returns the CDC#2 report line. Re-entering reloads the file."""
        if self.plc.active:
            self._plc_stop(now)
        self.faults.clear('F7')
        prog = self.hal.plc_program()
        if prog is None:
            self.message('nP', now)
            if self.plc_saved:
                self._save_plc(False)
            return 'PLC NONE'
        self.hal.wdt_feed()                           # loading the VM can take a while
        try:
            self.plc.load(prog)
        except Exception as e:                        # ContainerError, UnsupportedError, ImportError, MemoryError
            self._plc_fail('load failed: %s' % e, now)
            return 'ERR PLC load failed'
        self.hal.wdt_feed()
        self._t_plc_last = None
        self._plc_us = 0
        self._plc_run = None
        self._plc_aux = [None] * 5
        self._plc_data = None
        self.live = False
        self.message('PL', now)
        self._t_scan = now
        self._plc_scan(now)                           # first scan straight away
        if not self.plc.active:
            return 'ERR PLC first scan failed'
        self._save_plc(True)                          # PLC-07: set once the first scan ran
        return 'PLC RUN %d' % self.plc.size

    def plc_exit(self, reason, now, report=True):
        """Leave PLC mode by user action (PLC-06): clears the saved mode."""
        if not self.plc.active:
            return
        self._plc_stop(now)
        self._save_plc(False)
        self.message('Ld', now)
        if report:
            self.send('PLC OFF ' + reason)

    def _plc_resume(self, now):
        if self.hal.reset_cause() == api.RESET_WDT:  # PLC-07b: don't resume into a hang (RESET_USER is fine, 07c)
            self._save_plc(False)
            self.faults.set('F7', 'PLC stopped by a watchdog reset')
            self.send('PLC OFF watchdog')
            return
        self.send(self.plc_enter(now))

    def _plc_stop(self, now):
        """Unload the program and hand the outputs back to the firmware."""
        a, h = self.anc, self.hal
        if a.state == anc_mod.RUN and a.profile == 3 and a.run_id == self._plc_run:
            for n in (1, 2, 3, 4):
                if self._plc_aux[n]:
                    h.aux_mode(n, api.AUX_IN_PD)      # back to the profile default (§4.8)
            if self._plc_data is not None:
                h.data_mode(api.DATA_GPIO)
        self.plc.unload()
        a.set_plc_req(None, now)
        self._plc_aux = [None] * 5
        self._plc_data = None
        self._fx_state = {}
        self._dark = True

    def _plc_fail(self, msg, now):
        """F7 (PLC-12/13): leave PLC mode, or stay out of it, and clear the saved mode."""
        was = self.plc.active
        if was:
            self._plc_stop(now)
        else:
            self.plc.unload()
        self.plc.error = msg
        self._save_plc(False)
        self.faults.set('F7', 'PLC ' + msg)
        if was:
            self.send('PLC OFF F7')

    def _save_plc(self, on):
        self.plc_saved = on
        self.hal.settings_save(self._settings_dict())  # immediate, not rate-limited (§4.10)
        self._t_dirty = None

    def _plc_tick(self, now):
        if self.hal.ticks_diff(now, self._t_scan) >= K.PLC_SCAN_MS:
            self._t_scan = now                        # late scans are not caught up (PLC-09)
            self._plc_scan(now)

    def _plc_scan(self, now):
        p, h = self.plc, self.hal
        if self._t_plc_last is not None:
            self._plc_us += h.ticks_diff(now, self._t_plc_last) * 1000
        self._t_plc_last = now
        self._plc_inputs(now)
        t0 = h.ticks_us()
        try:
            p.scan(self._plc_us)
        except Exception as e:                        # ironplc.Trap or another VM error
            code = getattr(e, 'v_code', None)
            self.send('PLC TRAP %s' % (code or e))
            self._plc_fail('trap %s' % (code or e), now)
            return
        p.scan_us = h.ticks_diff(h.ticks_us(), t0)
        if p.scan_us > K.PLC_SCAN_MS * K.PLC_SLOW_FACTOR * 1000:
            p.slow += 1
            self.send('PLC SLOW %d' % p.scan_us)
            if p.slow >= K.PLC_SLOW_LIMIT:
                self._plc_fail('scans too slow', now)
                return
        else:
            p.slow = 0
        self._plc_outputs(now)

    def _board_code(self):
        a = self.anc
        if self.faults.active('F3'):
            return BOARD_INVALID
        if a.code == anc_id.NONE:
            return BOARD_NONE
        if a.code == anc_id.DEV or a.board is not None:
            return BOARD_CODES.get(a.code, BOARD_INVALID)
        return BOARD_INVALID

    def _plc_inputs(self, now):
        p, a, h = self.plc, self.anc, self.hal
        key = p.presses.pop(0) if p.presses else 0
        for k, slot in plc_mod.PRESS_SLOT.items():
            p.set_in(slot, 1 if key == k else 0)
        p.set_in(plc_mod.I_ANC_ON, 1 if a.en else 0)
        p.set_in(plc_mod.I_BOARD, self._board_code())
        p.set_in(plc_mod.I_PROFILE, (a.profile or 0) if a.valid() else 0)
        bits = 0
        for c in self.faults.codes():
            bits |= 1 << (int(c[1:]) - 1)
        p.set_in(plc_mod.I_FAULTS, bits)
        p.set_in(plc_mod.I_ANC_MA, int(self.ma + 0.5))
        if p.wants(plc_mod.I_AUX1):
            for n in (1, 2, 3, 4):
                p.set_in(plc_mod.I_AUX1 + n - 1, 1 if h.aux_value(n) else 0)
        if p.wants(plc_mod.I_AUX4_MV):
            p.set_in(plc_mod.I_AUX4_MV, self._aux4_mv())
        p.set_in(plc_mod.I_UPTIME_S, h.ticks_diff(now, self._t0) // 1000)
        p.set_in(plc_mod.I_SCAN, p.scans)
        p.set_in(plc_mod.I_FN, self.fn)
        p.set_in(plc_mod.I_BRI, self.brightness)
        for i in range(plc_mod.USB_N):
            p.set_in(plc_mod.I_USB_IN + i, p.usb_in[i])

    def _aux4_mv(self):
        # Not while AUX4 is driven: P4 uses it as CS_n, and a P3 program may drive it.
        if self.anc.profile == 4 or self._plc_aux[4]:
            return 0
        total = 0
        for _ in range(8):
            total += self.hal.adc_aux4()
        return total * 3300 // (8 * K.ADC_FULL)

    def _plc_outputs(self, now):
        p, a, h = self.plc, self.anc, self.hal
        a.set_plc_req(p.u(plc_mod.O_ANC_REQ, 32) != 0, now)
        if a.state != anc_mod.RUN or a.profile != 3:
            return
        if a.run_id != self._plc_run:                 # the port (re)started: re-apply everything
            self._plc_run = a.run_id
            self._plc_aux = [None] * 5
            self._plc_data = None
        for n in (1, 2, 3, 4):                        # AUX1-4, P3 only (§7.5)
            m = p.u(plc_mod.O_AUX1 + n - 1, 8)
            if m > 2 or m == self._plc_aux[n]:
                continue
            self._plc_aux[n] = m
            if m == 0:
                h.aux_mode(n, api.AUX_IN_PD)
            else:
                h.aux_mode(n, api.AUX_OUT)
                h.aux_value(n, 1 if m == 2 else 0)
        duty = min(p.u(plc_mod.O_DATA, 16), 1000)     # DATA, P3 only
        hz = p.u(plc_mod.O_DATA_HZ, 16)
        if hz:
            hz = max(100, min(hz, 20000))
        d = (duty, hz)
        if d != self._plc_data:
            self._plc_data = d
            if hz:
                h.data_pwm(hz, duty)
            else:
                h.data_level(duty > 0)

    # ---------------- LED frames (P1) ----------------
    def _frame(self, now):
        a = self.anc
        board = a.board
        if a.state != anc_mod.RUN or a.profile != 1 or board is None:
            self.ma = 0.0
            return
        if self._t_frame is not None and self.hal.ticks_diff(now, self._t_frame) < K.FRAME_MS:
            return
        self._t_frame = now
        n = board['count']
        n3 = n * 3
        if len(self._rgb) != n3:
            self._rgb = bytearray(n3)
            self._grb = bytearray(n3)
        bri = self.brightness
        if self._dark:
            self._dark = False
            for i in range(n3):
                self._rgb[i] = 0
        elif self.plc.active:
            self.plc.pixels(self._rgb, n)
            b = self.plc.u(plc_mod.O_BRI, 8)
            if b:
                bri = min(b, 100)
        elif not self.live:
            effects.FUNCTIONS[self.fn - 1][1](self._rgb, board, self.hal.ticks_diff(now, self._t0), self._fx_state)
        self.ma = power.finish(self._rgb, self._grb, bri, board['ma_per_ch'], board['idle_ma'],
                               K.ANC_LIMIT_MA)
        self.hal.data_write(self._grb)

    # ---------------- display (DSP-05) ----------------
    def _display_text(self, now):
        if self.boot:
            return self.display.text
        top = self.faults.top()
        if top:
            return top
        if self._t_msg is not None:
            if self.hal.ticks_diff(now, self._t_msg) < K.MESSAGE_MS:
                return self._msg
            self._t_msg = None
        if self.anc.code == anc_id.NONE:
            return '--'
        if self.plc.active:
            return self._plc_display_text()
        if self.live:
            return 'PC'
        s = '%02d' % self.fn
        return s[0] + '.' + s[1] if self.anc.state == anc_mod.RUN else s   # Hz DP = output running

    def _plc_display_text(self):
        p = self.plc
        mode = p.u(plc_mod.O_DSP_MODE, 8)
        if mode == 1:
            v = p.u(plc_mod.O_DSP_NUM, 8)
            return '%02d' % v if v <= 99 else '--'
        if mode == 2:
            seg = p.u(plc_mod.O_DSP_SEG, 16)
            return (seg & 0xFF, seg >> 8)
        return 'P.L' if self.anc.state == anc_mod.RUN else 'PL'

    def _update_display(self, now):
        self.display.show(self._display_text(now))
        r = self.display.update(now, self.anc.en)
        if r == 'fault':
            self.faults.set('F4', 'display I2C failure')
        elif r == 'clear':
            self.faults.clear('F4')

    # ---------------- settings (FW-02, §4.10) ----------------
    def _settings_dict(self):
        return {'fn': self.fn, 'bri': self.brightness, 'plc': self.plc_saved}

    def _dirty(self, now):
        self._t_dirty = now

    def _settings(self, now):
        if self._t_dirty is not None and self.hal.ticks_diff(now, self._t_dirty) >= K.SETTINGS_DELAY_MS:
            self._t_dirty = None
            self.hal.settings_save(self._settings_dict())

    # ---------------- CDC#2 (COM-01..07) ----------------
    def send(self, line):
        self.hal.cdc_write(line.encode() + b'\n')

    def _cdc(self, now):
        data = self.hal.cdc_read()
        if not data:
            return
        self._cdc_rx += data
        while True:
            i = -1
            for sep in (b'\n', b'\r'):
                j = self._cdc_rx.find(sep)
                if j >= 0 and (i < 0 or j < i):
                    i = j
            if i < 0:
                break
            line = self._cdc_rx[:i].decode().strip()
            self._cdc_rx = self._cdc_rx[i + 1:]
            if line:
                self.send(self.command(line, now))
        if len(self._cdc_rx) > 256:
            self._cdc_rx = b''

    def status(self):
        a = self.anc
        p = a.profile
        return 'STAT FN=%02d BRI=%d ANC=%s EN=%d STATE=%s BOARD=%s NAME=%s PROFILE=%s MA=%d FAULTS=%s UPTIME=%d' % (
            self.fn, self.brightness, 'ON' if a.user_on else 'OFF', 1 if a.en else 0, a.state, a.code,
            a.board['name'].replace(' ', '_') if a.board else '-', ('P%d' % p) if p else '-',
            int(self.ma + 0.5), ','.join(self.faults.codes()) or '-',
            self.hal.ticks_diff(self.hal.ticks_ms(), self._t0) // 1000)

    def command(self, line, now):
        """Execute one CDC#2 command line; return the response line (COM-05: errors change nothing)."""
        parts = line.split()
        cmd = parts[0].upper()
        args = parts[1:]
        try:
            if cmd == 'VER?':
                return 'VER ' + K.VERSION
            if cmd == 'STAT?':
                return self.status()
            if cmd == 'HELP?':
                return 'HELP FN n | BRI n | ANC ON|OFF | ANC PROFILE n | ANC TX text | ANC I2C SCAN | ' \
                       'PIX i r g b | PIX ALL r g b | PIX CLR | PIX OFF | PLC ON|OFF | PLC IN i v | PLC OUT? | ' \
                       'PLC PEEK name | PLC POKE name v | PLC? | FNS? | STAT? | VER?'
            if cmd == 'FNS?':
                return 'FNS ' + '; '.join('%d=%s' % (i + 1, f[0]) for i, f in enumerate(effects.FUNCTIONS))
            if cmd == 'FN' and len(args) == 1:
                n = int(args[0])
                if not 1 <= n <= len(effects.FUNCTIONS):
                    return 'ERR FN range 1-%d' % len(effects.FUNCTIONS)
                self.set_fn(n, now)
                return 'OK FN %02d' % n
            if cmd == 'BRI' and len(args) == 1:
                b = int(args[0])
                if not 0 <= b <= 100:
                    return 'ERR BRI range 0-100'
                self.set_brightness(b, now)
                return 'OK BRI %d' % b
            if cmd == 'ANC' and args:
                sub = args[0].upper()
                if sub in ('ON', 'OFF') and len(args) == 1:
                    self.anc.set_user_on(sub == 'ON', now)
                    return 'OK ANC ' + sub
                if sub == 'PROFILE' and len(args) == 2:
                    p = int(args[1])
                    if not 1 <= p <= 4:
                        return 'ERR PROFILE range 1-4'
                    if not self.anc.set_dev_profile(p, now):
                        return 'ERR PROFILE needs a DEV board'
                    return 'OK ANC PROFILE %d' % p
                if sub == 'TX' and len(args) > 1:
                    text = line.split(None, 2)[2]
                    if len(text) > 63:
                        return 'ERR TX longer than 63 characters'
                    return 'OK ANC TX' if self.anc.p2_send(text) else 'ERR TX needs a running P2 board'
                if sub == 'I2C' and len(args) == 2 and args[1].upper() == 'SCAN':
                    found = self.anc.i2c_scan(now)
                    if found is None:
                        return 'ERR I2C SCAN failed or ANC not running'
                    return 'OK I2C ' + (' '.join('0x%02X' % a for a in found) or 'none')
            if cmd == 'PIX' and args:
                if self.plc.active:
                    return 'ERR PLC mode'
                return self._pix(args)
            if cmd == 'PLC?':
                return self._plc_status()
            if cmd == 'PLC' and args:
                r = self._plc_command(args, now)
                if r:
                    return r
        except ValueError:
            return 'ERR bad number'
        return 'ERR unknown command: ' + line

    def _plc_status(self):
        p = self.plc
        return 'PLC STATE=%s SIZE=%d SCANS=%d SCAN_US=%d ERR=%s' % (
            'RUN' if p.active else 'OFF', p.size if p.active else 0, p.scans, p.scan_us,
            p.error.replace(' ', '_') or '-')

    def _plc_command(self, args, now):
        p = self.plc
        sub = args[0].upper()
        if sub == 'ON' and len(args) == 1:
            if self.boot:
                return 'ERR PLC not available during boot'
            return self.plc_enter(now)
        if sub == 'OFF' and len(args) == 1:
            if p.active:
                self.plc_exit('user', now, report=False)
                return 'PLC OFF user'
            return 'PLC OFF'
        if sub in ('IN', 'OUT?', 'PEEK', 'POKE') and not p.active:
            return 'ERR PLC not running'
        if sub == 'IN' and len(args) == 3:
            i, v = int(args[1]), int(args[2])
            if not 0 <= i < plc_mod.USB_N:
                return 'ERR PLC IN index range 0-7'
            if not -0x80000000 <= v <= 0x7FFFFFFF:
                return 'ERR PLC IN value range is DINT'
            p.usb_in[i] = v
            return 'OK PLC IN %d %d' % (i, v)
        if sub == 'OUT?' and len(args) == 1:
            return 'PLC OUT ' + ' '.join(str(p.s32(plc_mod.O_USB_OUT + i)) for i in range(plc_mod.USB_N))
        if sub == 'PEEK' and len(args) == 2:
            try:
                v = p.rt.peek(args[1])
            except Exception as e:
                return 'ERR PLC %s' % e
            if v is True or v is False:
                v = 1 if v else 0
            return 'PLC PEEK %s %d' % (args[1], v)
        if sub == 'POKE' and len(args) == 3:
            word = args[2].upper()
            v = 1 if word == 'TRUE' else (0 if word == 'FALSE' else int(args[2]))
            try:
                p.rt.poke(args[1], v)
            except Exception as e:
                return 'ERR PLC %s' % e
            return 'OK PLC POKE %s %d' % (args[1], v)
        return None

    def _pix(self, args):
        board = self.anc.board
        if board is None or board['profile'] != 1:
            return 'ERR PIX needs a P1 board'
        n = board['count']
        if len(self._rgb) != n * 3:
            self._rgb = bytearray(n * 3)
            self._grb = bytearray(n * 3)
        sub = args[0].upper()
        if sub == 'OFF' and len(args) == 1:
            self.live = False
            return 'OK PIX OFF'
        if sub == 'CLR' and len(args) == 1:
            for i in range(n * 3):
                self._rgb[i] = 0
            self.live = True
            return 'OK PIX CLR'
        if len(args) != 4:
            return 'ERR PIX i r g b'
        r, g, b = int(args[1]), int(args[2]), int(args[3])
        if not (0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255):
            return 'ERR PIX colour range 0-255'
        if sub == 'ALL':
            idx = range(n)
        else:
            i = int(args[0])
            if not 1 <= i <= n:
                return 'ERR PIX index range 1-%d' % n
            idx = (i - 1,)
        if not self.live:
            for k in range(n * 3):
                self._rgb[k] = 0
            self.live = True
        for i in idx:
            self._rgb[3 * i], self._rgb[3 * i + 1], self._rgb[3 * i + 2] = r, g, b
        return 'OK PIX'

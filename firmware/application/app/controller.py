# Application: ties the modules together. Tick-driven and non-blocking (SW-06):
# the platform calls tick() every K.TICK_MS; all timing comes from hal.ticks_ms().
import board_constants as K
from app import anc as anc_mod
from app import anc_id, buttons, effects, power
from app.display import Display
from app.faults import Faults

BRIGHT_STEPS = (10, 25, 50, 75, 100)


class App:
    def __init__(self, hal):
        self.hal = hal
        self.faults = Faults()
        self.anc = anc_mod.Anc(hal, self.faults)
        self.display = Display(hal)
        self.buttons = buttons.Buttons()
        self.fn = 1
        self.brightness = 50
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

    # ---------------- buttons (UI-03, UI-04) ----------------
    def _buttons(self, now):
        for kind, key in self.buttons.poll(self.hal.adc_buttons(), now, self.hal.ticks_diff):
            if self.faults.active('F1') and self.anc.state in (anc_mod.RETRY, anc_mod.LATCHED):
                self.anc.recover(now)                 # any press clears a latched F1
                continue
            if kind == 'short' and key == buttons.BTN1:
                self.set_fn(self.fn % len(effects.FUNCTIONS) + 1, now)
            elif kind == 'short' and key == buttons.BTN2:
                self.set_fn((self.fn - 2) % len(effects.FUNCTIONS) + 1, now)
            elif kind == 'long' and key == buttons.BTN2:
                nxt = BRIGHT_STEPS[0]
                for b in BRIGHT_STEPS:
                    if b > self.brightness:
                        nxt = b
                        break
                self.set_brightness(nxt, now)
            elif kind == 'long' and key == buttons.BOTH:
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
        n3 = board['count'] * 3
        if len(self._rgb) != n3:
            self._rgb = bytearray(n3)
            self._grb = bytearray(n3)
        if not self.live:
            effects.FUNCTIONS[self.fn - 1][1](self._rgb, board, self.hal.ticks_diff(now, self._t0), self._fx_state)
        self.ma = power.finish(self._rgb, self._grb, self.brightness, board['ma_per_ch'], board['idle_ma'],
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
        if self.live:
            return 'PC'
        s = '%02d' % self.fn
        return s[0] + '.' + s[1] if self.anc.state == anc_mod.RUN else s   # Hz DP = output running

    def _update_display(self, now):
        self.display.show(self._display_text(now))
        r = self.display.update(now, self.anc.en)
        if r == 'fault':
            self.faults.set('F4', 'display I2C failure')
        elif r == 'clear':
            self.faults.clear('F4')

    # ---------------- settings (FW-02) ----------------
    def _dirty(self, now):
        self._t_dirty = now

    def _settings(self, now):
        if self._t_dirty is not None and self.hal.ticks_diff(now, self._t_dirty) >= K.SETTINGS_DELAY_MS:
            self._t_dirty = None
            self.hal.settings_save({'fn': self.fn, 'bri': self.brightness})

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
                       'PIX i r g b | PIX ALL r g b | PIX CLR | PIX OFF | FNS? | STAT? | VER?'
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
                return self._pix(args)
        except ValueError:
            return 'ERR bad number'
        return 'ERR unknown command: ' + line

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

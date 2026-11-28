# Ancillary interface host control (ANC-IF §5, §7, §8; firmware_spec §3, §4.1-4.8).
import board_constants as K
from app import anc_id, boards
from hal import api

OFF, HOLD, RUN, RETRY, LATCHED = 'OFF', 'HOLD', 'RUN', 'RETRY', 'LATCHED'


class Anc:
    def __init__(self, hal, faults):
        self.hal = hal
        self.faults = faults          # app.faults.Faults
        self.state = OFF
        self.user_on = True
        self.plc_req = None           # PLC mode: the program's ANC_REQ; None outside PLC mode (§7.5)
        self.run_id = 0               # counts entries to RUN, so callers can re-apply pin set-up
        self.code = anc_id.NONE
        self.board = None
        self.dev_profile = None
        self._t_state = 0
        self._t_id = None
        self._t_code = 0              # when the ID last changed
        self._fault_low = 0
        self._retries = 0
        self._t_run = 0
        # P2
        self.p2_ok = None
        self._p2_rx = b''
        self._t_ping = None
        self.rx_lines = []

    # ---- state helpers ----
    @property
    def en(self):
        return self.state in (HOLD, RUN)

    @property
    def profile(self):
        if self.code == anc_id.DEV:
            return self.dev_profile
        return self.board['profile'] if self.board else None

    def wanted(self):
        """The user switch is on and, in PLC mode, the program requests the port."""
        return self.user_on and self.plc_req is not False

    def valid(self):
        return self.board is not None or (self.code == anc_id.DEV and self.dev_profile)

    def _set_state(self, s, now):
        self.state, self._t_state = s, now

    def _isolate(self):
        h = self.hal
        h.anc_en(0)
        h.data_mode(api.DATA_OFF)
        for n in (1, 2, 3, 4):
            h.aux_mode(n, api.AUX_IN_PD)
        self.p2_ok = None
        self._t_ping = None
        self._p2_rx = b''

    def power_up(self, now):
        self._isolate()
        self._set_state(OFF, now)
        self._apply_id(anc_id.read(self.hal), now, boot=True)
        self._t_id = now

    # ---- ID ----
    def _apply_id(self, code, now, boot=False):
        if code == self.code and not boot:
            return
        changed_running = self.en
        self.code = code
        self._t_code = now
        self.board = boards.get(code)
        if code != anc_id.DEV:
            self.dev_profile = None
        if changed_running:
            self._isolate()
            self._set_state(OFF, now)
            self.faults.set('F3', 'board ID changed to %s' % code)
        elif code not in (anc_id.NONE, anc_id.DEV) and self.board is None:
            self.faults.set('F3', 'unknown or invalid board ID %s' % code)

    def _check_f3_clear(self, now):
        if self.faults.active('F3') and self.hal.ticks_diff(now, self._t_code) >= K.ID_SETTLE_MS:
            if self.code in (anc_id.NONE, anc_id.DEV) or self.board is not None:
                self.faults.clear('F3')

    # ---- enable / disable ----
    def _blocked(self):
        return (self.faults.active('F1') and self.state in (RETRY, LATCHED)) or self.faults.active('F3') \
            or self.faults.active('F5') or self.faults.active('F6')

    def _enable(self, now):
        code = anc_id.read(self.hal)                     # IF-I03: read before every enable
        if code != self.code:
            self._apply_id(code, now)
        if not self.valid() or self._blocked():
            return
        self.hal.data_mode(api.DATA_LOW)
        self.hal.anc_en(1)
        self._fault_low = 0
        self._set_state(HOLD, now)

    def _start_profile(self, now):
        h = self.hal
        p = self.profile
        if p == 1:
            h.data_mode(api.DATA_WS2812)
        elif p == 2:
            h.data_mode(api.DATA_UART)
            h.aux_mode(1, api.AUX_UART_RX)
            self.p2_ok = None
            self._t_ping = None
        elif p == 3:
            h.data_mode(api.DATA_GPIO)
        elif p == 4:
            for n in (1, 2, 3, 4):
                h.aux_mode(n, api.AUX_SPI)
        self._t_run = now
        self.run_id += 1
        self._set_state(RUN, now)

    def set_plc_req(self, req, now):
        """PLC mode: True/False from ANC_REQ; None when leaving PLC mode."""
        self.plc_req = req
        if req is False and self.en:
            self._isolate()
            self._set_state(OFF, now)

    def set_user_on(self, on, now):
        self.user_on = on
        if on:
            self.recover(now)
        else:
            self._isolate()
            self._set_state(OFF, now)

    def recover(self, now):
        """Button press or ANC ON: clear latched/blocking faults and retry (FLT-02)."""
        self._retries = 0
        for code in ('F1', 'F5', 'F6'):
            self.faults.clear(code)
        if self.state in (RETRY, LATCHED):
            self._set_state(OFF, now)

    def set_dev_profile(self, p, now):
        if self.code != anc_id.DEV:
            return False
        if self.en:
            self._isolate()
            self._set_state(OFF, now)
        self.dev_profile = p
        return True

    # ---- overcurrent ----
    def _overcurrent(self, now):
        self._isolate()
        self._retries += 1
        self.faults.set('F1', 'ANC overcurrent (attempt %d)' % self._retries)
        if self._retries <= K.F1_RETRIES:
            self._set_state(RETRY, now)
        else:
            self._set_state(LATCHED, now)

    # ---- tick ----
    def tick(self, now):
        h = self.hal
        if self.en:
            if h.fault_n() == 0:
                self._fault_low += 1
                if self._fault_low >= 2:
                    self._overcurrent(now)
                    return
            else:
                self._fault_low = 0
        if self._t_id is None or h.ticks_diff(now, self._t_id) >= K.ID_POLL_MS:
            self._t_id = now
            self._apply_id(anc_id.read(h), now)
        self._check_f3_clear(now)

        s = self.state
        if s == HOLD:
            if h.ticks_diff(now, self._t_state) >= K.DATA_HOLD_MS:
                self._start_profile(now)
        elif s == RUN:
            if self.faults.active('F1') and h.ticks_diff(now, self._t_run) >= K.F1_CLEAR_MS:
                self.faults.clear('F1')
                self._retries = 0
            if self.profile == 2:
                self._p2_tick(now)
        elif s == RETRY:
            if h.ticks_diff(now, self._t_state) >= K.F1_RETRY_MS:
                self._set_state(OFF, now)
                if self.wanted() and self.valid():
                    self.hal.data_mode(api.DATA_LOW)
                    self.hal.anc_en(1)
                    self._fault_low = 0
                    self._set_state(HOLD, now)
        elif s == OFF:
            if self.wanted() and self.valid() and not self._blocked():
                self._enable(now)

    # ---- P2 serial ----
    def _p2_tick(self, now):
        h = self.hal
        if self.p2_ok is None and self._t_ping is None and h.ticks_diff(now, self._t_run) >= K.P2_PING_DELAY_MS:
            h.p2_write(b'PING\n')
            self._t_ping = now
        data = h.p2_read()
        if data:
            self._p2_rx += data
            while b'\n' in self._p2_rx:
                line, self._p2_rx = self._p2_rx.split(b'\n', 1)
                text = line.decode().strip()
                if self.p2_ok is None and text.startswith('PONG'):
                    self.p2_ok = text[5:]
                elif self.p2_ok:
                    self.rx_lines.append(text)
            if len(self._p2_rx) > 64:
                self._p2_rx = b''
        if self.p2_ok is None and self._t_ping is not None and \
                h.ticks_diff(now, self._t_ping) >= K.P2_PONG_TIMEOUT_MS:
            self.p2_ok = False
            self.faults.set('F5', 'P2 handshake: no PONG')

    def p2_send(self, text):
        if self.state != RUN or self.profile != 2 or not self.p2_ok:
            return False
        self.hal.p2_write(text.encode() + b'\n')
        return True

    # ---- board-side I2C (F6) ----
    def i2c_scan(self, now):
        """Scan the board-side bus. Returns a list of addresses, or None on failure (F6)."""
        if self.state != RUN:
            return None
        h = self.hal
        for attempt in (0, 1):
            try:
                found = h.i2c.scan()
                return [a for a in found if a not in K.HOST_RESERVED]
            except OSError:
                try:
                    h.i2c_recover()
                except OSError:
                    pass
        self.faults.set('F6', 'board-side I2C failure')
        if not h.i2c_lines_high():
            # The buffer's EN is ANC_EN, so a held board bus can only be released by switching off.
            self._isolate()
            self._set_state(OFF, now)
        return None

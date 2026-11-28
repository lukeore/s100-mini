"""Simulated hardware (firmware_spec SW-05, plc_sim.md §1).

Models the circuit, not the application: ADC counts come from the real resistor
dividers, the XL9555 is a register model, the TPS2553 trips on the modelled current,
and the DATA/I2C buffers pass nothing while ANC_EN is low. Runs on the MicroPython
unix and webassembly ports, and on CPython.
"""
import board_constants as K
from hal import api

# USB current model (system spec §3.2 budget, DSP-03). Budget figures, not measurements.
USB_BUDGET_MA = 480
XIAO_MA = 35.0               # RP2040 module, on-board LEDs off
SEG_MA = 1.75                # per lit display LED: 820 ohm, 0402 red (16 lit ~ 28 mA)
XL9555_MA = 0.5              # expander quiescent
HOST_BASE_MA = 2.0           # pull-ups and the ANC_EN pull-down
HOST_ANC_MA = 6.5            # TCA9517 (~5 mA) + U5 74AHCT1G126 (~1.5 mA) while ANC_EN is high

ETIMEDOUT = 110
EIO = 5
ENODEV = 19

# Ancillary boards the simulator can plug in: R_ID, pixel count, board-side I2C devices
BOARD_TYPES = {
    'none': (None, 0, ()),
    'tree': (1100, 38, ()),
    'dev': (90900, 0, (0x48,)),
    'short': (0, 0, ()),
    'reserved': (2490, 0, ()),     # ID2: valid window, but no board definition
}


class Noise:
    def __init__(self, seed=1):
        self.s = seed

    def __call__(self, amp):
        self.s = (self.s * 1103515245 + 12345) & 0x7FFFFFFF
        return (self.s >> 8) % (2 * amp + 1) - amp if amp else 0


class Xl9555Model:
    def __init__(self):
        self.reset()

    def reset(self):
        self.regs = bytearray(b'\x00\x00\xff\xff\x00\x00\xff\xff')   # power-up: all inputs

    def write(self, reg, data):
        for b in data:
            self.regs[reg & 7] = b
            reg = (reg & 6) | ((reg + 1) & 1)          # auto-increment within the register pair

    def read(self, reg, n):
        out = bytearray()
        for _ in range(n):
            out.append(self.regs[reg & 7])
            reg = (reg & 6) | ((reg + 1) & 1)
        return bytes(out)

    def lit(self):
        """Lit segments per port as active-high masks (output low AND configured as output)."""
        return tuple((~self.regs[2 + p] & ~self.regs[6 + p]) & 0xFF for p in (0, 1))


class SimHardware:
    """The physical controller + ancillary board."""

    def __init__(self, board='tree'):
        self.noise = Noise()
        self.adc_noise = 40                    # counts
        self.btn1 = False
        self.btn2 = False
        self.trip_ma = K.TRIP_MA_NOM
        self.extra_load_ma = 0.0               # forced overcurrent (fault injection)
        self.led_ma_per_ch = K.LED_MA_PER_CH   # "real" LED current (may differ from the firmware model)
        self.led_idle_ma = K.LED_IDLE_MA
        self.display_i2c_fail = False          # display expander stops responding
        self.board_i2c_stuck = False           # ancillary board holds SDA low
        self.dev_p2_responds = True            # DEV board in P2 answers PING
        self.xl = Xl9555Model()
        self.anc_en = 0
        self.anc_5v = False
        self.fault_n = 1
        self._oc_ms = 0
        self.current_ma = 0.0
        self.data_mode = api.DATA_OFF
        self.aux_modes = [api.AUX_IN_PD] * 5
        self.p2_to_host = b''
        self.max_lit_while_on = 0
        self.frames = 0
        self.wdt_ms = None
        self.wdt_left = None
        self.wdt_fired = False
        self.settings = None
        self.plc_program = None                # bytes of /plcapp.iplc, or None (PLC-01)
        self.reset_cause = api.RESET_POWER     # cause of the last (re)boot (PLC-07b)
        self.aux_in = [0] * 5                  # level driven onto AUX1-4 by the board
        self.aux_out = [0] * 5                 # level the host drives in AUX_OUT mode
        self.aux4_mv = 0                       # analogue level on AUX4
        self.data_gpio = 0                     # DATA level in GPIO mode
        self.data_pwm = None                   # (hz, permille) while DATA is PWM
        self.plug(board)

    def plug(self, board):
        self.board = board
        self.r_id, n, self.board_i2c = BOARD_TYPES[board]
        self.pixels = bytearray(3 * n)         # RGB as emitted by the LEDs

    # ---- analogue ----
    def _adc(self, ratio):
        v = int(ratio * K.ADC_FULL) + self.noise(self.adc_noise)
        return 0 if v < 0 else (K.ADC_FULL if v > K.ADC_FULL else v)

    def adc_id(self):
        if self.r_id is None:
            return self._adc(1.0)
        return self._adc(self.r_id / (self.r_id + K.R_ID_PULLUP))

    def adc_buttons(self):
        if self.btn1 and self.btn2:
            r = K.R_BTN1 * K.R_BTN2 / (K.R_BTN1 + K.R_BTN2)
        elif self.btn1:
            r = K.R_BTN1
        elif self.btn2:
            r = K.R_BTN2
        else:
            return self._adc(1.0)
        return self._adc(r / (r + K.R_BTN_PULLUP))

    # ---- power switch (U2 TPS2553) ----
    def set_anc_en(self, on):
        self.anc_en = 1 if on else 0
        if not on:
            self.anc_5v = False
            self.fault_n = 1
            self._oc_ms = 0
            for i in range(len(self.pixels)):
                self.pixels[i] = 0            # LEDs lose power and their latched colour
        else:
            self.anc_5v = True

    def step(self, dt):
        lit = sum(self.pixels) * self.led_ma_per_ch / 255
        self.current_ma = (len(self.pixels) // 3 * self.led_idle_ma + lit + self.extra_load_ma) if self.anc_5v else 0.0
        if self.anc_5v and self.current_ma > self.trip_ma:
            self._oc_ms += dt
            if self._oc_ms >= 8:              # FAULT deglitch
                self.fault_n = 0
        else:
            self._oc_ms = 0
            self.fault_n = 1
        if self.anc_en:
            n = sum(self._bits(m) for m in self.xl.lit())
            if n > self.max_lit_while_on:
                self.max_lit_while_on = n
        if self.wdt_left is not None:
            self.wdt_left -= dt
            if self.wdt_left <= 0:
                self.wdt_fired = True

    def segments_lit(self):
        return sum(self._bits(m) for m in self.xl.lit())

    def usb_breakdown(self):
        """Modelled current from the USB port, in mA: (total, xiao, display, host, anc)."""
        disp = XL9555_MA + self.segments_lit() * SEG_MA
        host = HOST_BASE_MA + (HOST_ANC_MA if self.anc_en else 0.0)
        return XIAO_MA + disp + host + self.current_ma, XIAO_MA, disp, host, self.current_ma

    @staticmethod
    def _bits(v):
        n = 0
        while v:
            n += v & 1
            v >>= 1
        return n

    # ---- I2C bus ----
    def _bus_stuck(self):
        return self.anc_en and self.board_i2c_stuck   # buffer joins the held board bus to the host bus

    def i2c_access(self, addr):
        if self._bus_stuck():
            raise OSError(ETIMEDOUT)
        if addr == K.XL9555_ADDR:
            if self.display_i2c_fail:
                raise OSError(EIO)
            return
        if self.anc_en and addr in self.board_i2c:
            return
        raise OSError(ENODEV)

    # ---- DATA ----
    def ws2812(self, grb):
        if self.data_mode != api.DATA_WS2812 or not self.anc_5v:
            return
        n = min(len(grb), len(self.pixels)) // 3
        for i in range(n):
            j = 3 * i
            self.pixels[j], self.pixels[j + 1], self.pixels[j + 2] = grb[j + 1], grb[j], grb[j + 2]
        self.frames += 1

    def p2_from_host(self, data):
        if self.board != 'dev' or not self.anc_5v or self.data_mode != api.DATA_UART:
            return
        for line in data.split(b'\n'):
            if line == b'PING' and self.dev_p2_responds:
                self.p2_to_host += b'PONG DEV-SIM 1.0\n'
            elif line:
                self.p2_to_host += b'ECHO ' + line + b'\n'

    def display_text(self):
        """Decode the lit segments back to characters (for tests and the terminal view)."""
        from app import display
        rev = {}
        for ch, m in display.GLYPHS.items():
            rev.setdefault(m, ch)
        out = ''
        for m in self.xl.lit():
            out += rev.get(m & 0x7F, '?')
            if m & 0x80:
                out += '.'
        return out


class SimI2C:
    def __init__(self, hw):
        self.hw = hw

    def writeto_mem(self, addr, reg, buf):
        self.hw.i2c_access(addr)
        if addr == K.XL9555_ADDR:
            self.hw.xl.write(reg, buf)

    def readfrom_mem(self, addr, reg, n):
        self.hw.i2c_access(addr)
        if addr == K.XL9555_ADDR:
            return self.hw.xl.read(reg, n)
        return bytes(n)

    def scan(self):
        if self.hw._bus_stuck():
            raise OSError(ETIMEDOUT)
        found = [] if self.hw.display_i2c_fail else [K.XL9555_ADDR]
        if self.hw.anc_en:
            found += list(self.hw.board_i2c)
        return found


class SimHal(api.Hal):
    def __init__(self, hw, clock):
        self.hw = hw
        self.clock = clock
        self.i2c = SimI2C(hw)
        self.cdc_in = b''
        self.cdc_out = []
        self._cdc_part = b''

    def ticks_ms(self):
        return self.clock[0]

    def ticks_diff(self, a, b):
        return a - b

    def ticks_us(self):
        return self.clock[0] * 1000

    def anc_en(self, on):
        self.hw.set_anc_en(on)

    def fault_n(self):
        return self.hw.fault_n

    def adc_id(self):
        return self.hw.adc_id()

    def adc_buttons(self):
        return self.hw.adc_buttons()

    def adc_aux4(self):
        mv = self.hw.aux4_mv
        return max(0, min(K.ADC_FULL, int(mv * K.ADC_FULL / 3300)))

    def i2c_recover(self):
        if self.hw._bus_stuck():
            raise OSError(ETIMEDOUT)

    def i2c_lines_high(self):
        return not self.hw._bus_stuck()

    def data_mode(self, mode):
        self.hw.data_mode = mode
        self.hw.data_pwm = None
        self.hw.data_gpio = 0

    def data_write(self, grb):
        self.hw.ws2812(grb)

    def data_level(self, v):
        self.hw.data_pwm = None
        self.hw.data_gpio = 1 if v else 0

    def data_pwm(self, hz, permille):
        self.hw.data_pwm = (hz, permille)

    def aux_mode(self, n, mode):
        self.hw.aux_modes[n] = mode

    def aux_value(self, n, v=None):
        hw = self.hw
        if v is not None:
            hw.aux_out[n] = 1 if v else 0
            return None
        if hw.aux_modes[n] == api.AUX_OUT:
            return hw.aux_out[n]
        return hw.aux_in[n] if hw.anc_5v else 0

    def p2_write(self, data):
        self.hw.p2_from_host(data)

    def p2_read(self):
        if self.hw.aux_modes[1] != api.AUX_UART_RX or not self.hw.p2_to_host:
            return None
        d, self.hw.p2_to_host = self.hw.p2_to_host, b''
        return d

    def cdc_read(self):
        d, self.cdc_in = self.cdc_in, b''
        return d or None

    def cdc_write(self, data):
        self._cdc_part += data
        while b'\n' in self._cdc_part:
            line, self._cdc_part = self._cdc_part.split(b'\n', 1)
            self.cdc_out.append(line.decode())

    def wdt_start(self, ms):
        self.hw.wdt_ms = ms
        self.hw.wdt_left = ms

    def wdt_feed(self):
        if self.hw.wdt_ms:
            self.hw.wdt_left = self.hw.wdt_ms

    def settings_load(self):
        return dict(self.hw.settings) if self.hw.settings else None

    def settings_save(self, d):
        self.hw.settings = dict(d)

    def reset_cause(self):
        return self.hw.reset_cause

    def user_stop(self):
        pass

    def plc_program(self):
        return self.hw.plc_program

    def onboard_leds_off(self):
        pass

    def reset(self):
        self.hw.wdt_fired = True


class Sim:
    """Runs the application against the simulated hardware on a virtual clock."""

    def __init__(self, board='tree', settings=None, boot=True, plc_program=None, reset_cause=api.RESET_POWER):
        from app.controller import App
        self._App = App
        self.clock = [0]
        self.hw = SimHardware(board)
        self.hw.settings = settings
        self.hw.plc_program = plc_program
        self.hw.reset_cause = reset_cause
        self.resets = 0
        self._boot()
        if not boot:
            self.run(K.BOOT_LAMP_MS + K.BOOT_VERSION_MS + 50)

    def _boot(self):
        self.hw.set_anc_en(0)
        self.hw.data_mode = api.DATA_OFF
        self.hw.xl.reset()
        self.hw.wdt_ms = self.hw.wdt_left = None
        self.hw.wdt_fired = False
        self.hal = SimHal(self.hw, self.clock)
        self.app = self._App(self.hal)
        self.app.start()

    def step(self):
        self.clock[0] += K.TICK_MS
        self.hw.step(K.TICK_MS)
        if self.hw.wdt_fired:                   # watchdog reset: reboot the app (FLT-06)
            self.resets += 1
            self.hw.reset_cause = api.RESET_WDT
            self._boot()
            return
        self.app.tick()

    def run(self, ms):
        end = self.clock[0] + ms
        while self.clock[0] < end:
            self.step()

    def send(self, line):
        self.hal.cdc_in += line.encode() + b'\n'

    def output(self):
        out, self.hal.cdc_out = self.hal.cdc_out, []
        return out

    def cmd(self, line, ms=30):
        """Send a command, run, and return the output lines."""
        self.send(line)
        self.run(ms)
        return self.output()

    def press(self, which, ms):
        """Hold BTN1 (1), BTN2 (2) or both (3) for ms, then release and settle."""
        self.hw.btn1 = which in (1, 3)
        self.hw.btn2 = which in (2, 3)
        self.run(ms)
        self.hw.btn1 = self.hw.btn2 = False
        self.run(60)

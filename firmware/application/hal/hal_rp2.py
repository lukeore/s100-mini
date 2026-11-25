"""Target HAL: Seeed XIAO RP2040 on the LO-002 carrier (firmware_spec §2).

Untested on hardware until the boards arrive - see plc_sim.md Phase 4/5.
Requires MicroPython v1.29.0 (rp2) and, for CDC#2, micropython-lib usb-device-cdc.
"""
import json
import time

import machine
import rp2
from machine import Pin

from hal import api

PIN_DATA = 0        # GP0  ANC_DATA_MCU
PIN_EN = 1          # GP1  ANC_EN (10 k pull-down on the PCB)
PIN_SDA = 6         # GP6  I2C1 SDA
PIN_SCL = 7         # GP7  I2C1 SCL
PIN_FAULT = 26      # GP26 ANC_FAULT_n (10 k pull-up on the PCB)
PIN_ID = 27         # GP27 ADC1
PIN_BTN = 28        # GP28 ADC2
AUX_PINS = (None, 3, 2, 4, 29)   # AUX1..AUX4 -> GP3, GP2, GP4, GP29

SIO_GPIO_IN = 0xD0000004         # read pin levels without changing pin functions
SETTINGS_FILE = '/settings.json'

# PIO state machines: 0 WS2812, 1 UART TX (P2), 2 UART RX (P2)
# P2 uses PIO for both directions: the hardware UART0 default RX pin is GP1 (ANC_EN).


@rp2.asm_pio(sideset_init=rp2.PIO.OUT_LOW, out_shiftdir=rp2.PIO.SHIFT_LEFT, autopull=True, pull_thresh=24)
def _ws2812():
    wrap_target()
    label('bitloop')
    out(x, 1).side(0)[2]
    jmp(not_x, 'do_zero').side(1)[1]
    jmp('bitloop').side(1)[4]
    label('do_zero')
    nop().side(0)[4]
    wrap()


@rp2.asm_pio(sideset_init=rp2.PIO.OUT_HIGH, out_init=rp2.PIO.OUT_HIGH, out_shiftdir=rp2.PIO.SHIFT_RIGHT)
def _uart_tx():
    pull()
    set(x, 7).side(0)[7]
    label('bitloop')
    out(pins, 1)[6]
    jmp(x_dec, 'bitloop')
    nop().side(1)[6]


@rp2.asm_pio(in_shiftdir=rp2.PIO.SHIFT_RIGHT, fifo_join=rp2.PIO.JOIN_RX)
def _uart_rx():
    label('start')
    wait(0, pin, 0)
    set(x, 7)[10]
    label('bitloop')
    in_(pins, 1)
    jmp(x_dec, 'bitloop')[6]
    jmp(pin, 'good_stop')
    wait(1, pin, 0)
    jmp('start')
    label('good_stop')
    push(block)
    irq(rel(0))


class Rp2Hal(api.Hal):
    def __init__(self, cdc=None, baud=115200):
        self._en = Pin(PIN_EN, Pin.OUT, value=0)
        self._fault = Pin(PIN_FAULT, Pin.IN)
        self._adc_id = machine.ADC(PIN_ID)
        self._adc_btn = machine.ADC(PIN_BTN)
        self._adc_aux4 = None
        self._baud = baud
        self._sm_ws = None
        self._sm_tx = None
        self._sm_rx = None
        self._rx = bytearray()
        self._wdt = None
        self._cdc = cdc
        self._ar = None
        self._make_i2c()
        self.data_mode(api.DATA_OFF)
        for n in (1, 2, 3, 4):
            self.aux_mode(n, api.AUX_IN_PD)

    # ---- clock ----
    def ticks_ms(self):
        return time.ticks_ms()

    def ticks_diff(self, a, b):
        return time.ticks_diff(a, b)

    # ---- ANC power ----
    def anc_en(self, on):
        self._en.value(1 if on else 0)

    def fault_n(self):
        return self._fault.value()

    # ---- analogue ----
    def adc_id(self):
        return self._adc_id.read_u16()

    def adc_buttons(self):
        return self._adc_btn.read_u16()

    def adc_aux4(self):
        if self._adc_aux4 is None:
            self._adc_aux4 = machine.ADC(AUX_PINS[4])
        return self._adc_aux4.read_u16()

    # ---- I2C ----
    def _make_i2c(self):
        try:
            self.i2c = machine.I2C(1, sda=Pin(PIN_SDA), scl=Pin(PIN_SCL), freq=400000, timeout=20000)
        except TypeError:
            self.i2c = machine.I2C(1, sda=Pin(PIN_SDA), scl=Pin(PIN_SCL), freq=400000)

    def i2c_recover(self):
        scl = Pin(PIN_SCL, Pin.OPEN_DRAIN, value=1)
        sda = Pin(PIN_SDA, Pin.OPEN_DRAIN, value=1)
        for _ in range(9):
            scl.value(0)
            time.sleep_us(5)
            scl.value(1)
            time.sleep_us(5)
        sda.value(0)               # STOP: SDA low -> high while SCL high
        time.sleep_us(5)
        sda.value(1)
        time.sleep_us(5)
        self._make_i2c()

    def i2c_lines_high(self):
        v = machine.mem32[SIO_GPIO_IN]
        return bool(v & (1 << PIN_SDA)) and bool(v & (1 << PIN_SCL))

    # ---- DATA ----
    def _stop_data_sms(self):
        for sm in (self._sm_ws, self._sm_tx):
            if sm:
                sm.active(0)
        self._sm_ws = self._sm_tx = None

    def data_mode(self, mode):
        self._stop_data_sms()
        if mode == api.DATA_OFF:
            Pin(PIN_DATA, Pin.IN, Pin.PULL_DOWN)
        elif mode in (api.DATA_LOW, api.DATA_GPIO):
            Pin(PIN_DATA, Pin.OUT, value=0)
        elif mode == api.DATA_WS2812:
            Pin(PIN_DATA, Pin.OUT, value=0)
            self._sm_ws = rp2.StateMachine(0, _ws2812, freq=8_000_000, sideset_base=Pin(PIN_DATA))
            self._sm_ws.active(1)
        elif mode == api.DATA_UART:
            Pin(PIN_DATA, Pin.OUT, value=1)
            self._sm_tx = rp2.StateMachine(1, _uart_tx, freq=8 * self._baud,
                                           sideset_base=Pin(PIN_DATA), out_base=Pin(PIN_DATA))
            self._sm_tx.active(1)

    def data_write(self, grb):
        if not self._sm_ws:
            return
        n = len(grb) // 3
        if self._ar is None or len(self._ar) != n:
            import array
            self._ar = array.array('I', [0] * n)
        ar = self._ar
        for i in range(n):
            j = 3 * i
            ar[i] = (grb[j] << 16) | (grb[j + 1] << 8) | grb[j + 2]
        self._sm_ws.put(ar, 8)

    def data_level(self, v):
        Pin(PIN_DATA, Pin.OUT, value=1 if v else 0)

    # ---- AUX ----
    def aux_mode(self, n, mode):
        pin = AUX_PINS[n]
        if n == 1 and self._sm_rx:
            self._sm_rx.active(0)
            self._sm_rx = None
        if mode == api.AUX_IN_PD:
            Pin(pin, Pin.IN, Pin.PULL_DOWN)
        elif mode == api.AUX_IN:
            Pin(pin, Pin.IN)
        elif mode == api.AUX_OUT:
            Pin(pin, Pin.OUT, value=0)
        elif mode == api.AUX_UART_RX and n == 1:
            Pin(pin, Pin.IN, Pin.PULL_UP)
            self._rx = bytearray()
            self._sm_rx = rp2.StateMachine(2, _uart_rx, freq=8 * self._baud, in_base=Pin(pin), jmp_pin=Pin(pin))
            self._sm_rx.irq(self._rx_irq)
            self._sm_rx.active(1)
        elif mode == api.AUX_SPI:
            pass   # P4: machine.SPI(0, sck=GP2, mosi=GP3, miso=GP4) is created by the board driver

    def aux_value(self, n, v=None):
        p = Pin(AUX_PINS[n])
        if v is None:
            return p.value()
        p.value(v)

    # ---- P2 serial ----
    def _rx_irq(self, sm):
        while sm.rx_fifo():
            if len(self._rx) < 256:
                self._rx.append(sm.get() >> 24)
            else:
                sm.get()

    def p2_write(self, data):
        if self._sm_tx:
            for b in data:
                self._sm_tx.put(b)

    def p2_read(self):
        if self._sm_rx:
            self._rx_irq(self._sm_rx)
        if not self._rx:
            return None
        d = bytes(self._rx)
        self._rx = bytearray()
        return d

    # ---- USB CDC#2 ----
    def cdc_read(self):
        c = self._cdc
        if c is None:
            return None
        try:
            buf = bytearray(64)
            n = c.readinto(buf)
            return bytes(buf[:n]) if n else None
        except OSError:
            return None

    def cdc_write(self, data):
        c = self._cdc
        if c is None:
            return
        try:
            if c.is_open():
                c.write(data)
        except OSError:
            pass

    # ---- system ----
    def wdt_start(self, ms):
        self._wdt = machine.WDT(timeout=ms)

    def wdt_feed(self):
        if self._wdt:
            self._wdt.feed()

    def settings_load(self):
        try:
            with open(SETTINGS_FILE) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def settings_save(self, d):
        try:
            with open(SETTINGS_FILE, 'w') as f:
                json.dump(d, f)
        except OSError:
            pass

    def onboard_leds_off(self):
        for p in (16, 17, 25):          # user RGB LED, active low
            Pin(p, Pin.OUT, value=1)
        Pin(11, Pin.OUT, value=0)       # NeoPixel power off
        Pin(12, Pin.OUT, value=0)

    def reset(self):
        machine.reset()

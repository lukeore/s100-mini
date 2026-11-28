"""Hardware abstraction layer interface (firmware_spec.md SW-03/SW-04).

Only hal_* modules may import machine, rp2, neopixel, usb.device or js.
Application code receives a Hal instance and uses only the methods below.
Implementations: hal.hal_rp2 (target), hal.hal_sim (PC), simulator/hal_web.py (browser).
"""

# DATA (GP0) modes
DATA_OFF = 'off'          # input, pull-down
DATA_LOW = 'low'          # output low (hold after enable)
DATA_WS2812 = 'ws2812'    # PIO WS2812 stream (P1)
DATA_UART = 'uart'        # UART TX (P2)
DATA_GPIO = 'gpio'        # digital output (P3)

# AUX modes
AUX_IN_PD = 'in_pd'       # input, pull-down (default, IF-E31)
AUX_IN = 'in'
AUX_OUT = 'out'
AUX_UART_RX = 'uart_rx'   # AUX1 in P2
AUX_SPI = 'spi'           # P4

# reset causes (PLC-07b)
RESET_POWER = 'power'
RESET_WDT = 'wdt'
RESET_SOFT = 'soft'
RESET_USER = 'user'      # watchdog reset after a user interrupt (mpremote, Ctrl-C): PLC-07c


class Hal:
    # --- clock ---
    def ticks_ms(self):
        raise NotImplementedError

    def ticks_us(self):
        """Microsecond ticks, for measuring the PLC scan time. Compare with ticks_diff."""
        raise NotImplementedError

    def ticks_diff(self, a, b):
        """a - b, wrap-safe."""
        raise NotImplementedError

    # --- ANC power ---
    def anc_en(self, on):
        """Drive ANC_EN (GP1): switch EN, DATA buffer OE, I2C buffer EN."""
        raise NotImplementedError

    def fault_n(self):
        """Read ANC_FAULT_n (GP26): 0 = overcurrent."""
        raise NotImplementedError

    # --- analogue (raw read_u16 counts, 0..65535) ---
    def adc_id(self):
        raise NotImplementedError

    def adc_buttons(self):
        raise NotImplementedError

    def adc_aux4(self):
        raise NotImplementedError

    # --- I2C1 (host bus; board side through the buffer while ANC_EN is high) ---
    # self.i2c provides writeto_mem(addr, reg, buf), readfrom_mem(addr, reg, n), scan();
    # each raises OSError on NACK, timeout or bus error.
    i2c = None

    def i2c_recover(self):
        """9 SCL pulses + STOP, then re-create the bus."""
        raise NotImplementedError

    def i2c_lines_high(self):
        """True if SDA and SCL both read high (bus idle, not held)."""
        raise NotImplementedError

    # --- DATA (GP0) ---
    def data_mode(self, mode):
        raise NotImplementedError

    def data_write(self, grb):
        """WS2812 mode: send a GRB byte buffer."""
        raise NotImplementedError

    def data_level(self, v):
        """GPIO mode: set DATA level."""
        raise NotImplementedError

    def data_pwm(self, hz, permille):
        """P3: PWM on DATA at hz (100..20000) with duty permille (0..1000).
        data_mode() stops it."""
        raise NotImplementedError

    # --- AUX1-4 (index 1..4) ---
    def aux_mode(self, n, mode):
        raise NotImplementedError

    def aux_value(self, n, v=None):
        raise NotImplementedError

    # --- P2 serial (DATA = TX, AUX1 = RX) ---
    def p2_write(self, data):
        raise NotImplementedError

    def p2_read(self):
        """Return received bytes, or None. Never blocks."""
        raise NotImplementedError

    # --- USB CDC#2 command port ---
    def cdc_read(self):
        """Return received bytes, or None. Never blocks."""
        raise NotImplementedError

    def cdc_write(self, data):
        """Write bytes; drop them if the port is not open. Never blocks."""
        raise NotImplementedError

    # --- system ---
    def wdt_start(self, ms):
        raise NotImplementedError

    def wdt_feed(self):
        raise NotImplementedError

    def settings_load(self):
        """Return the saved settings dict, or None."""
        raise NotImplementedError

    def settings_save(self, d):
        raise NotImplementedError

    def reset_cause(self):
        """Why the controller last reset: RESET_POWER, RESET_WDT, RESET_SOFT or RESET_USER."""
        raise NotImplementedError

    def user_stop(self):
        """The application was interrupted by the user (KeyboardInterrupt): give the REPL time and
        mark the coming watchdog reset as a user interrupt (PLC-07c). Target only; a no-op elsewhere."""

    def plc_program(self):
        """Return the PLC program (/plcapp.iplc) as bytes, or None if there is none."""
        raise NotImplementedError

    def onboard_leds_off(self):
        raise NotImplementedError

    def reset(self):
        raise NotImplementedError

# 2-digit, 16-LED static display on an XL9555 (DSP-01..DSP-B5, spec §5.4 S5).
import board_constants as K

# XL9555 / PCA9555 registers (pairs: port 0, port 1)
REG_INPUT = 0
REG_OUTPUT = 2
REG_POLARITY = 4
REG_CONFIG = 6

# Port bit order (both digits): 0 f, 1 e, 2 a, 3 g, 4 d, 5 b, 6 c, 7 DP
F, E, A, G, D, B, C, DP = 1, 2, 4, 8, 16, 32, 64, 128

GLYPHS = {
    '0': 0x77, '1': 0x60, '2': 0x3E, '3': 0x7C, '4': 0x69,
    '5': 0x5D, '6': 0x5F, '7': 0x64, '8': 0x7F, '9': 0x7D,
    ' ': 0, '-': G,
    'A': A | B | C | E | F | G, 'b': C | D | E | F | G, 'C': A | D | E | F,
    'd': B | C | D | E | G, 'E': A | D | E | F | G, 'F': A | E | F | G,
    'H': B | C | E | F | G, 'L': D | E | F, 'n': C | E | G, 'o': C | D | E | G,
    'P': A | B | E | F | G, 'r': E | G, 'U': B | C | D | E | F,
}


def encode(text):
    """Text -> (digit1, digit2) active-high masks. '.' sets DP on the previous digit.
    A (d1, d2) tuple is taken as raw masks (PLC DSP_SEG, §7.5)."""
    if isinstance(text, tuple):
        return text[0] & 0xFF, text[1] & 0xFF
    digits = []
    for ch in text:
        if ch == '.' and digits:
            digits[-1] |= DP
        else:
            digits.append(GLYPHS.get(ch, GLYPHS.get(ch.upper(), 0)))
    while len(digits) < 2:
        digits.insert(0, 0)
    return digits[0], digits[1]


def count_bits(v):
    n = 0
    while v:
        n += v & 1
        v >>= 1
    return n


def limit_segments(d1, d2, max_segments):
    """Drop decimal points first so no more than max_segments are lit."""
    if count_bits(d1) + count_bits(d2) > max_segments:
        d2 &= ~DP & 0xFF
    if count_bits(d1) + count_bits(d2) > max_segments:
        d1 &= ~DP & 0xFF
    return d1, d2


class Display:
    """Writes only on change; recovers the bus on error; F4 after repeated failure."""

    def __init__(self, hal, addr=K.XL9555_ADDR):
        self.hal = hal
        self.addr = addr
        self.text = None
        self.written = None
        self.ready = False
        self.failures = 0
        self.fault = False
        self._t_fail = None

    def _init_chip(self):
        i2c = self.hal.i2c
        i2c.writeto_mem(self.addr, REG_OUTPUT, b'\xff\xff')     # all off (active low)
        i2c.writeto_mem(self.addr, REG_POLARITY, b'\x00\x00')
        i2c.writeto_mem(self.addr, REG_CONFIG, b'\x00\x00')     # all outputs
        self.ready = True
        self.written = None

    def show(self, text):
        self.text = text

    def update(self, now, anc_on):
        """Call every tick. Returns 'fault' / 'clear' on an F4 change, else None."""
        if self.text is None:
            return None
        if self._t_fail is not None and self.hal.ticks_diff(now, self._t_fail) < K.DISPLAY_RETRY_MS:
            return None
        d1, d2 = encode(self.text)
        if anc_on:
            d1, d2 = limit_segments(d1, d2, K.DISPLAY_MAX_SEGMENTS)
        out = bytes(((~d1) & 0xFF, (~d2) & 0xFF))
        if self.ready and out == self.written:
            return None
        try:
            if not self.ready:
                self._init_chip()
            self.hal.i2c.writeto_mem(self.addr, REG_OUTPUT, out)
            self.written = out
        except OSError:
            self.ready = False
            self.failures += 1
            try:
                self.hal.i2c_recover()
            except OSError:
                pass
            if self.failures >= K.DISPLAY_FAIL_LIMIT:
                self._t_fail = now
                if not self.fault:
                    self.fault = True
                    return 'fault'
            return None
        self.failures = 0
        self._t_fail = None
        if self.fault:
            self.fault = False
            return 'clear'
        return None

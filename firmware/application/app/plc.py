# PLC mode runtime wrapper (firmware_spec §7): the ironplc VM plus the S100 process images.
#
# The controller (app/controller.py) owns the mode, the scan timing and the mapping to the
# hardware. This module only loads the program, packs proc_in, runs one scan and unpacks
# proc_out. Slot numbers follow firmware_spec §7.4/§7.5 and firmware/plc/s100_io.st.
import struct

IN_SLOTS = 32
OUT_SLOTS = 64
USB_N = 8
PIX_MAX = 38
PRESS_QUEUE = 8

# proc_in (S100_IN)
I_BTN1_SHORT = 0
I_BTN2_SHORT = 1
I_BOTH_SHORT = 2
I_ANC_ON = 3
I_BOARD = 4
I_PROFILE = 5
I_FAULTS = 6
I_ANC_MA = 7
I_AUX1 = 8                   # AUX1..AUX4 = 8..11
I_AUX4_MV = 12
I_UPTIME_S = 16
I_SCAN = 17
I_FN = 18
I_BRI = 19
I_USB_IN = 24                # USB_IN[0..7] = 24..31

# proc_out (S100_OUT)
O_ANC_REQ = 0
O_DSP_MODE = 1
O_DSP_NUM = 2
O_BRI = 3
O_AUX1 = 4                   # AUX1..AUX4 = 4..7
O_DATA = 8
O_DATA_HZ = 9
O_DSP_SEG = 10
O_PIX = 16                   # PIX[1..38] = 16..53
O_USB_OUT = 56               # USB_OUT[0..7] = 56..63

# press queue entries -> pulse slot
PRESS_SLOT = {1: I_BTN1_SHORT, 2: I_BTN2_SHORT, 3: I_BOTH_SHORT}


class Plc:
    def __init__(self):
        self.rt = None
        self.size = 0
        self.inp = bytearray(IN_SLOTS * 8)
        self.out = bytes(OUT_SLOTS * 8)
        self.in_bytes = 0            # bytes of proc_in the program declares (0 = none)
        self.out_bytes = 0
        self.usb_in = [0] * USB_N
        self.presses = []
        self.scans = 0
        self.scan_us = 0
        self.slow = 0
        self.error = ''

    @property
    def active(self):
        return self.rt is not None

    # ---- load / unload ----
    def load(self, program):
        """Load a container. Raises ImportError, MemoryError or an ironplc error on failure."""
        self.unload()
        import gc
        gc.collect()
        import ironplc
        rt = ironplc.Runtime(program)
        self.in_bytes = min(rt.image_size('proc_in') or 0, IN_SLOTS * 8)
        self.out_bytes = min(rt.image_size('proc_out') or 0, OUT_SLOTS * 8)
        self.size = len(program)
        self.usb_in = [0] * USB_N
        self.presses = []
        self.scans = 0
        self.scan_us = 0
        self.slow = 0
        self.error = ''
        for i in range(len(self.inp)):
            self.inp[i] = 0
        self.rt = rt

    def unload(self):
        if self.rt is not None:
            self.rt = None
            import gc
            gc.collect()
        self.out = bytes(OUT_SLOTS * 8)
        self.presses = []

    # ---- inputs ----
    def press(self, key):
        """Queue a short press (1 BTN1, 2 BTN2, 3 both); delivered one per scan."""
        if len(self.presses) < PRESS_QUEUE:
            self.presses.append(key)

    def wants(self, slot):
        """True if the program's proc_in reaches this slot."""
        return slot * 8 < self.in_bytes

    def set_in(self, slot, v):
        v = int(v)
        struct.pack_into('<Ii', self.inp, slot * 8, v & 0xFFFFFFFF, -1 if v < 0 else 0)

    # ---- scan ----
    def scan(self, now_us):
        """One scan: write proc_in, step, read proc_out. VM errors propagate."""
        rt = self.rt
        if self.in_bytes:
            rt.image_write('proc_in', bytes(self.inp[:self.in_bytes]))
        rt.step(now_us)
        self.scans = (self.scans + 1) & 0xFFFFFFFF
        if self.out_bytes:
            o = rt.image_read('proc_out', 0, self.out_bytes)
            if len(o) < OUT_SLOTS * 8:
                o = o + bytes(OUT_SLOTS * 8 - len(o))
            self.out = o

    # ---- outputs ----
    def u(self, slot, bits):
        """Output slot as an unsigned value of `bits` width."""
        v = struct.unpack_from('<I', self.out, slot * 8)[0]
        return v & ((1 << bits) - 1) if bits < 32 else v

    def s32(self, slot):
        v = struct.unpack_from('<I', self.out, slot * 8)[0]
        return v - 0x100000000 if v & 0x80000000 else v

    def pixels(self, rgb, n):
        """Fill an RGB buffer of n pixels from PIX[1..n] (16#00RRGGBB)."""
        o = self.out
        for i in range(n):
            if i < PIX_MAX:
                v = struct.unpack_from('<I', o, (O_PIX + i) * 8)[0]
            else:
                v = 0
            j = 3 * i
            rgb[j] = (v >> 16) & 0xFF
            rgb[j + 1] = (v >> 8) & 0xFF
            rgb[j + 2] = v & 0xFF

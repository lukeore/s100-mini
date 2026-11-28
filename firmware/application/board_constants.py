# Electrical and timing constants shared by the application and the simulator.
# Sources: doc/s100-tree-system-spec.md v0.20, doc/anc-interface-spec.md rev 1.8.
# Values marked TBC are to be measured at bring-up (plc_sim.md Phase 5).

VERSION = '0.1.0'

# ADC (read_u16 full scale) and reference
ADC_FULL = 65535
VREF = 3.3

# ANC_ID divider: R29 10 k 1 % pull-up to 3V3, R_ID on the board to GND
R_ID_PULLUP = 10000
ID_SAMPLES = 8
ID_POLL_MS = 1000
ID_SETTLE_MS = 2000          # F3 clears once the ID is stable this long

# Button ladder (S6): R26 pull-up, R27 BTN1, R28 BTN2
R_BTN_PULLUP = 10000
R_BTN1 = 10000
R_BTN2 = 4700
BTN_DEBOUNCE = 3             # consecutive equal samples
BTN_LONG_MS = 1000
BTN_STUCK_MS = 30000         # FLT-04

# I2C
I2C_FREQ = 400000
XL9555_ADDR = 0x20
HOST_RESERVED = (0x20, 0x21)

# ANC power
ANC_LIMIT_MA = 300           # firmware limit (PWR-04)
TRIP_MA_MIN = 330            # TPS2553 trip window
TRIP_MA_NOM = 370
TRIP_MA_MAX = 420
F1_RETRIES = 3
F1_RETRY_MS = 2000
F1_CLEAR_MS = 5000           # F1 indication clears after this long running cleanly
DATA_HOLD_MS = 10            # DATA low after enable (IF-E13)

# WS2812B-MINI-V3J current model (TBC from datasheet / Phase 5 measurement)
LED_MA_PER_CH = 12.0         # mA per colour channel at 255
LED_IDLE_MA = 0.7            # mA per LED, all channels off

# Display
DISPLAY_MAX_SEGMENTS = 14    # while ANC_EN is high (DSP-03)
DISPLAY_FAIL_LIMIT = 3       # consecutive failures before F4
DISPLAY_RETRY_MS = 1000

# P2 serial profile
P2_BAUD = 115200
P2_PING_DELAY_MS = 500
P2_PONG_TIMEOUT_MS = 1000

# Scheduling
TICK_MS = 10                 # main tick; buttons sampled every tick (100 Hz)
FRAME_MS = 20                # LED frame period (50 fps)
WDT_MS = 2000
SETTINGS_DELAY_MS = 10000    # flash write rate limit
BOOT_LAMP_MS = 1000
BOOT_VERSION_MS = 1000
MESSAGE_MS = 1500            # temporary display messages

# PLC mode (firmware_spec §7)
PLC_SCAN_MS = 20             # one scan per frame period (PLC-08)
PLC_SLOW_FACTOR = 5          # a scan longer than 5 x PLC_SCAN_MS is slow (PLC-13)
PLC_SLOW_LIMIT = 3           # slow scans in a row before F7

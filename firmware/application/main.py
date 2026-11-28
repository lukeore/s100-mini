# Target entry point: build the RP2040 HAL and run the application tick under asyncio.
import asyncio
import time

import board_constants as K
import usbcdc
from app.controller import App
from hal.hal_rp2 import Rp2Hal


_hal = None


async def run():
    global _hal
    hal = _hal = Rp2Hal(cdc=usbcdc.cdc, baud=K.P2_BAUD)
    app = App(hal)
    app.start()
    due = time.ticks_ms()
    while True:
        app.tick()
        due = time.ticks_add(due, K.TICK_MS)
        wait = time.ticks_diff(due, time.ticks_ms())
        if wait < 0:                                   # overran: resynchronise
            due = time.ticks_ms()
            wait = 0
        await asyncio.sleep_ms(wait)


try:
    asyncio.run(run())
except KeyboardInterrupt:                              # Ctrl-C, or mpremote entering the raw REPL
    if _hal:
        _hal.user_stop()                               # PLC-07c: 8.3 s watchdog, marker file
    raise
finally:
    from machine import Pin
    Pin(1, Pin.OUT, value=0)                           # ANC off if the app exits (e.g. Ctrl-C)

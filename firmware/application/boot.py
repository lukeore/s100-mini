# Target only. Drive ANC_EN low as early as possible, then add CDC#2.
from machine import Pin

Pin(1, Pin.OUT, value=0)       # ANC_EN off (PWR-05); the PCB pull-down holds it until here
import usbcdc                  # noqa: E402,F401

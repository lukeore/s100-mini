# Second USB CDC port (COM-01): CDC#1 stays the MicroPython REPL, CDC#2 is command/status.
# Imported by boot.py so the USB descriptor includes it; main.py imports the same object.
# Needs micropython-lib usb-device-cdc:  mpremote mip install usb-device-cdc
cdc = None
try:
    import usb.device
    from usb.device.cdc import CDCInterface

    cdc = CDCInterface()
    cdc.init(timeout=0)                                   # never block the main loop (COM-07)
    usb.device.get().init(cdc, builtin_driver=True)
except ImportError:
    pass

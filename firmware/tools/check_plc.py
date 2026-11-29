"""Run compiled PLC programs (.iplc) in the firmware simulator and check they keep running.

    python firmware/tools/check_plc.py prog.iplc [...]
    micropython firmware/tools/check_plc.py prog.iplc [...]

For each file: PLC ON must answer "PLC RUN", then 3 s of scans with two BTN1 short
presses must leave PLC mode running with no F7. CI compiles firmware/plc/examples/*.st
with ironplcc and passes the results here (.github/workflows/firmware.yml).
"""
import sys

HERE = __file__.replace('\\', '/').rsplit('/', 1)[0] if '/' in __file__.replace('\\', '/') else '.'
APP = HERE + '/../application'
sys.path.insert(0, APP + '/../lib/mp_ironplc_vm/module')
sys.path.insert(0, APP)

from hal.hal_sim import Sim  # noqa: E402


def check(path):
    with open(path, 'rb') as f:
        prog = f.read()
    s = Sim('tree', boot=False, plc_program=prog)
    r = s.cmd('PLC ON')
    if not any(line.startswith('PLC RUN') for line in r):
        return 'PLC ON gave %s' % r
    s.run(1000)
    s.press(1, 100)
    s.run(1000)
    s.press(1, 100)
    s.run(1000)
    if not s.app.plc.active or s.app.faults.active('F7'):
        return 'stopped: %s' % (s.app.plc.error or s.output())
    return None


def main(paths):
    failed = 0
    for p in paths:
        err = check(p)
        print('%s %s%s' % ('FAIL' if err else 'ok  ', p, ': ' + err if err else ''))
        failed += bool(err)
    print('%s: %d run, %d failed' % (sys.implementation.name, len(paths), failed))
    sys.exit(1 if failed or not paths else 0)


main(sys.argv[1:])

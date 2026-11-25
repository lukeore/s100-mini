# plc_sim.md §4: application code imports only the HAL interface, never hardware modules.
import os

HERE = __file__.replace('\\', '/').rsplit('/', 1)[0]
APP = HERE + '/../app'
FORBIDDEN = ('machine', 'rp2', 'neopixel', 'usb', 'js', 'time', 'utime')


def test_app_has_no_hardware_imports():
    for name in os.listdir(APP):
        if not name.endswith('.py'):
            continue
        with open(APP + '/' + name) as f:
            for n, line in enumerate(f):
                s = line.strip()
                for mod in FORBIDDEN:
                    bad = s.startswith('import ' + mod) or s.startswith('from ' + mod + ' ') or \
                        s.startswith('from ' + mod + '.')
                    if bad and (len(s) == len('import ' + mod) or s[len('import ' + mod)] in ' .,'
                                or s.startswith('from ')):
                        raise AssertionError('%s:%d imports %s' % (name, n + 1, mod))

"""Minimal test runner for the MicroPython unix port (and CPython).

    micropython tests/run.py          # from firmware/application
    python tests/run.py

Runs every test_* function in tests/test_*.py. No dependencies.
"""
import os
import sys

HERE = __file__.replace('\\', '/').rsplit('/', 1)[0] if '/' in __file__.replace('\\', '/') else '.'
ROOT = HERE + '/..'
sys.path.insert(0, ROOT)
sys.path.insert(0, ROOT + '/../lib/mp_ironplc_vm/module')    # ironplc VM (SW-09)
sys.path.insert(0, HERE)


def main():
    names = sorted(f[:-3] for f in os.listdir(HERE) if f.startswith('test_') and f.endswith('.py'))
    only = sys.argv[1:]
    passed = failed = 0
    for name in names:
        if only and name not in only:
            continue
        mod = __import__(name)
        for attr in sorted(dir(mod)):
            if not attr.startswith('test_'):
                continue
            fn = getattr(mod, attr)
            try:
                fn()
                passed += 1
            except Exception as e:
                failed += 1
                print('FAIL %s.%s: %s %s' % (name, attr, type(e).__name__, e))
                if hasattr(sys, 'print_exception'):
                    sys.print_exception(e)
                else:
                    import traceback
                    traceback.print_exc()
    impl = sys.implementation.name
    print('%s: %d passed, %d failed' % (impl, passed, failed))
    sys.exit(1 if failed else 0)


main()

"""Write simulator/manifest.json: the application files the web page loads into MicroPython.

Everything under firmware/application except target-only files and tests, plus the
library packages in firmware/lib that the application imports (SW-09) and, if present,
the PLC program application/plcapp.iplc (PLC-01).
"""
import json
import os

SIM = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
APP = os.path.abspath(os.path.join(SIM, '..', 'application'))
TARGET_ONLY = {'boot.py', 'main.py', 'usbcdc.py', 'hal/hal_rp2.py'}
# (package folder under firmware/, name it is imported as)
LIB_PACKAGES = (('lib/mp_ironplc_vm/module/ironplc', 'ironplc'),)
PLC_FILE = 'plcapp.iplc'


def build():
    files = []
    for root, dirs, names in os.walk(APP):
        dirs[:] = sorted(d for d in dirs if d not in ('tests', '__pycache__'))
        for n in sorted(names):
            if n.endswith('.py'):
                rel = os.path.relpath(os.path.join(root, n), APP).replace(os.sep, '/')
                if rel not in TARGET_ONLY:
                    files.append(rel)
    lib = []                                   # [url relative to simulator/, path under /app]
    for src, name in LIB_PACKAGES:
        root = os.path.join(SIM, '..', src)
        if not os.path.isdir(root):
            continue                           # submodule not checked out
        for n in sorted(os.listdir(root)):
            if n.endswith('.py'):
                lib.append(['../' + src + '/' + n, name + '/' + n])
    manifest = {'files': files, 'lib': lib}
    if os.path.isfile(os.path.join(APP, PLC_FILE)):
        manifest['plc'] = PLC_FILE
    path = os.path.join(SIM, 'manifest.json')
    with open(path, 'w') as f:
        json.dump(manifest, f, indent=1)
        f.write('\n')
    return files


if __name__ == '__main__':
    print('\n'.join(build()))

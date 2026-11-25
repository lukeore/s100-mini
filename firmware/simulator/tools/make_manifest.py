"""Write simulator/manifest.json: the application files the web page loads into MicroPython.

Everything under firmware/application except target-only files and tests.
"""
import json
import os

SIM = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
APP = os.path.abspath(os.path.join(SIM, '..', 'application'))
TARGET_ONLY = {'boot.py', 'main.py', 'usbcdc.py', 'hal/hal_rp2.py'}


def build():
    files = []
    for root, dirs, names in os.walk(APP):
        dirs[:] = sorted(d for d in dirs if d not in ('tests', '__pycache__'))
        for n in sorted(names):
            if n.endswith('.py'):
                rel = os.path.relpath(os.path.join(root, n), APP).replace(os.sep, '/')
                if rel not in TARGET_ONLY:
                    files.append(rel)
    path = os.path.join(SIM, 'manifest.json')
    with open(path, 'w') as f:
        json.dump({'files': files}, f, indent=1)
        f.write('\n')
    return files


if __name__ == '__main__':
    print('\n'.join(build()))

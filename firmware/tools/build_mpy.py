"""Compile the target files to .mpy with mpy-cross, ready to copy to the board with mpremote.

    python -m pip install -r firmware/requirements.txt
    python firmware/tools/build_mpy.py [--out DIR] [--clean]

Writes firmware/build/mpy/ (gitignored), laid out as it goes on the board:

    app/*.mpy, hal/*.mpy          application and HAL (hal_sim is PC-only, left out)
    board_constants.mpy, usbcdc.mpy
    lib/ironplc/*.mpy             IronPLC VM from the lib/mp_ironplc_vm submodule
    boot.py, main.py              copied as source: MicroPython only runs these as .py

The .mpy format is tied to the MicroPython version, so mpy-cross must match the firmware
(v1.29.0, mpy v6.3). The script stops if it does not.
"""
import argparse
import os
import shutil
import subprocess
import sys

FW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(FW, 'application')
VM = os.path.join(FW, 'lib', 'mp_ironplc_vm', 'module')
MICROPYTHON = 'v1.29.0'

# (source root, package folder or file, destination folder on the board)
SOURCES = [
    (APP, 'app', ''),
    (APP, 'hal', ''),
    (APP, 'board_constants.py', ''),
    (APP, 'usbcdc.py', ''),
    (VM, 'ironplc', 'lib'),
]
SKIP = {'hal_sim.py'}                      # PC simulator only
AS_SOURCE = ['boot.py', 'main.py']        # never compiled


def mpy_cross(*args):
    return subprocess.run([sys.executable, '-m', 'mpy_cross'] + list(args),
                          capture_output=True, text=True)


def check_version():
    try:
        r = mpy_cross('--version')
    except OSError:
        r = None
    if r is None or r.returncode != 0:
        sys.exit('mpy-cross not found: python -m pip install -r firmware/requirements.txt')
    ver = r.stdout.strip()
    if MICROPYTHON not in ver:
        sys.exit('mpy-cross is "%s"; the firmware is MicroPython %s.\n'
                 'Install the matching one: python -m pip install -r firmware/requirements.txt' % (ver, MICROPYTHON))
    return ver


def sources():
    """Yield (source path, path on the board without extension)."""
    for root, item, dest in SOURCES:
        path = os.path.join(root, item)
        if os.path.isdir(path):
            for name in sorted(os.listdir(path)):
                if name.endswith('.py') and name not in SKIP:
                    yield os.path.join(path, name), '/'.join(p for p in (dest, item, name[:-3]) if p)
        elif os.path.isfile(path):
            yield path, '/'.join(p for p in (dest, item[:-3]) if p)
        else:
            sys.exit('missing %s (for lib/: git submodule update --init)' % path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=os.path.join(FW, 'build', 'mpy'), help='output folder')
    ap.add_argument('--clean', action='store_true', help='delete the output folder first')
    args = ap.parse_args()

    print(check_version())
    if args.clean and os.path.isdir(args.out):
        shutil.rmtree(args.out)

    errors = 0
    count = 0
    for src, board in sources():
        dst = os.path.join(args.out, *board.split('/')) + '.mpy'
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        # -s: the name shown in tracebacks on the board
        r = mpy_cross('-s', board + '.py', '-o', dst, src)
        if r.returncode != 0:
            errors += 1
            print('FAIL %s\n%s' % (board + '.py', (r.stderr or r.stdout).strip()))
        else:
            count += 1
            print('  %-28s %6d bytes' % (board + '.mpy', os.path.getsize(dst)))
    for name in AS_SOURCE:
        shutil.copyfile(os.path.join(APP, name), os.path.join(args.out, name))   # contents only
        print('  %-28s (source)' % name)

    print('%d compiled, %d failed -> %s' % (count, errors, args.out))
    if errors:
        sys.exit(1)


if __name__ == '__main__':
    main()

"""Terminal simulator (SW-05): type CDC#2 commands, or bench commands starting with '!'.

    micropython run_sim.py        (or: python run_sim.py)     from firmware/application

Bench commands:
    !run ms                 advance the virtual clock (each line also runs 50 ms)
    !press 1|2|3 ms         hold BTN1, BTN2 or both
    !board tree|none|dev|short|reserved
    !oc on|off              +500 mA overcurrent on ANC_5V
    !disp on|off            display I2C failure
    !stuck on|off           board holds I2C SDA low
    !show                   print the tree pixels
    !plc [file]             load a PLC program (default plcapp.iplc), then use PLC ON
    !quit

A plcapp.iplc next to this file is loaded at start, as /plcapp.iplc is on the board.
"""
import sys

HERE = __file__.replace('\\', '/').rsplit('/', 1)[0] if '/' in __file__.replace('\\', '/') else '.'
sys.path.insert(0, HERE)
sys.path.insert(0, HERE + '/../lib/mp_ironplc_vm/module')     # ironplc VM (SW-09)

from hal.hal_sim import Sim  # noqa: E402


def read_file(path):
    try:
        with open(path, 'rb') as f:
            return f.read()
    except OSError:
        return None


def status(s):
    h, a = s.hw, s.app
    print('[%7.2f s] display "%s"  ANC_EN=%d  %s  %s  %d mA  faults=%s' % (
        s.clock[0] / 1000, h.display_text(), h.anc_en, a.anc.state, a.anc.code, h.current_ma,
        ','.join(a.faults.codes()) or '-'))


def show(s):
    px = s.hw.pixels
    for i in range(len(px) // 3):
        r, g, b = px[3 * i], px[3 * i + 1], px[3 * i + 2]
        print('  D%-2d %3d %3d %3d' % (i + 1, r, g, b), end='\n' if i % 4 == 3 else '')
    print()


def bench(s, words):
    c = words[0]
    on = len(words) > 1 and words[1] == 'on'
    if c == '!run':
        s.run(int(words[1]))
    elif c == '!press':
        s.press(int(words[1]), int(words[2]) if len(words) > 2 else 150)
    elif c == '!board':
        s.hw.plug(words[1])
    elif c == '!oc':
        s.hw.extra_load_ma = 500 if on else 0
    elif c == '!disp':
        s.hw.display_i2c_fail = on
    elif c == '!stuck':
        s.hw.board_i2c_stuck = on
    elif c == '!show':
        show(s)
    elif c == '!plc':
        path = words[1] if len(words) > 1 else HERE + '/plcapp.iplc'
        s.hw.plc_program = read_file(path)
        print('loaded %d bytes' % len(s.hw.plc_program) if s.hw.plc_program else 'no file ' + path)
    else:
        print(__doc__)


def main():
    s = Sim('tree', plc_program=read_file(HERE + '/plcapp.iplc'))
    s.run(3000)
    print('S100 simulator - type HELP? for device commands, ! for bench commands')
    status(s)
    while True:
        try:
            line = input('> ').strip()
        except EOFError:
            break
        if line in ('!quit', '!q'):
            break
        if line.startswith('!'):
            bench(s, line.split())
        elif line:
            s.send(line)
        s.run(50)
        for out in s.output():
            print(out)
        status(s)


main()

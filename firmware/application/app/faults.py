# Active fault register (firmware_spec §6). Changes are queued for CDC#2 reporting.

PRIORITY = ('F1', 'F3', 'F5', 'F6', 'F7', 'F4')    # display order when several are active


class Faults:
    def __init__(self):
        self._active = {}
        self.events = []

    def set(self, code, msg=''):
        if code not in self._active:
            self.events.append('FAULT %s %s' % (code, msg))
        self._active[code] = msg

    def clear(self, code):
        if code in self._active:
            del self._active[code]
            self.events.append('FAULT CLEAR %s' % code)

    def active(self, code=None):
        if code is None:
            return bool(self._active)
        return code in self._active

    def codes(self):
        return [c for c in PRIORITY if c in self._active]

    def top(self):
        c = self.codes()
        return c[0] if c else None

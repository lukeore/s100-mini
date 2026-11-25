# Two buttons on one ADC ladder (UI-02, UI-05, FLT-04).
import board_constants as K

NONE, BTN1, BTN2, BOTH = 0, 1, 2, 3

# decode windows in volts (UI-02)
V_NONE = 2.48
V_BTN2 = 1.35
V_BOTH = 0.93


def decode(raw):
    v = raw * K.VREF / K.ADC_FULL
    if v > V_NONE:
        return NONE
    if v >= V_BTN2:
        return BTN1
    if v >= V_BOTH:
        return BTN2
    return BOTH


class Buttons:
    """Debounced button state and press events.

    poll() returns a list of events: ('short', key) on release, ('long', key) once when
    held for BTN_LONG_MS. key is BTN1, BTN2 or BOTH. A press becomes BOTH as soon as both
    buttons are seen together, whichever was pressed first.
    """

    def __init__(self):
        self.stable = NONE
        self._cand = NONE
        self._count = 0
        self._key = NONE
        self._t_press = 0
        self._long_sent = False
        self._t_both = None
        self.stuck = False

    def poll(self, raw, now, diff):
        s = decode(raw)
        if s == self._cand:
            self._count += 1
        else:
            self._cand, self._count = s, 1
        events = []
        if self._count >= K.BTN_DEBOUNCE and s != self.stable:
            prev, self.stable = self.stable, s
            self._t_both = now if s == BOTH else None
            if s == NONE:
                if self.stuck:
                    self.stuck = False
                elif self._key != NONE and not self._long_sent:
                    events.append(('short', self._key))
                self._key = NONE
            elif prev == NONE:
                self._key, self._t_press, self._long_sent = s, now, False
            elif s == BOTH:
                self._key = BOTH
        if self.stuck:
            return []
        if self.stable == BOTH and self._t_both is not None and diff(now, self._t_both) >= K.BTN_STUCK_MS:
            self.stuck = True
            self._key = NONE
            return []
        if self._key != NONE and not self._long_sent and diff(now, self._t_press) >= K.BTN_LONG_MS:
            self._long_sent = True
            events.append(('long', self._key))
        return events

from machine import Pin
import time


class Button:
    # encoder push-button: active LOW, internal pull-up, contacts bounce,
    # so the new level must stay the same for debounce_ms

    def __init__(self, pin, debounce_ms=30):
        self.pin = Pin(pin, Pin.IN, Pin.PULL_UP)
        self.debounce_ms = debounce_ms
        self.pressed = False
        self._last = False
        self._change_ms = 0

    def update(self):
        # called periodically, returns True once for every press
        now = time.ticks_ms()
        raw = self.pin.value() == 0
        if raw != self._last:
            self._last = raw
            self._change_ms = now
        elif raw != self.pressed and time.ticks_diff(now, self._change_ms) >= self.debounce_ms:
            self.pressed = raw
            return raw
        return False

"""Encoder push-button with software debouncing.

Author: Samuel Pažítka. License: MIT.
"""

from machine import Pin
import time


class Button:
    """Mechanical push-button, active LOW with the internal pull-up.

    The contacts bounce, so a new level is accepted only after it has
    stayed the same for ``debounce_ms``.

    :param pin: GPIO number.
    :param debounce_ms: required stable time in ms.
    """

    def __init__(self, pin, debounce_ms=30):
        self.pin = Pin(pin, Pin.IN, Pin.PULL_UP)
        self.debounce_ms = debounce_ms
        self.pressed = False
        self._last = False
        self._change_ms = 0

    def update(self):
        """Check the button; call periodically (every 20 ms).

        :return: ``True`` once for every press, otherwise ``False``.
        """
        now = time.ticks_ms()
        raw = self.pin.value() == 0
        if raw != self._last:
            self._last = raw
            self._change_ms = now
        elif raw != self.pressed and time.ticks_diff(now, self._change_ms) >= self.debounce_ms:
            self.pressed = raw
            return raw
        return False

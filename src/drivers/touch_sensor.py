"""Capacitive touch sensor HW-763 (TTP223).

Author: Samuel Pažítka. License: MIT.
"""

from machine import Pin
import time


class TouchSensor:
    """HW-763 touch sensor with short, long and very long touch.

    The sensor has no mechanical contacts, so no debouncing is needed.

    :param pin: GPIO connected to the module's I/O pin.
    :param long_ms: touch longer than this is a long touch.
    :param delete_ms: touch longer than this deletes a preset.
    """

    def __init__(self, pin, long_ms=800, delete_ms=5000):
        self.pin = Pin(pin, Pin.IN)
        self.long_ms = long_ms
        self.delete_ms = delete_ms
        self.touched = False
        self.start_ms = 0
        self.stage = 0          # 0 = short, 1 = hold reported, 2 = delete reported

    def update(self):
        """Check the sensor; call periodically (every 20 ms).

        :return: ``"short"`` (released before ``long_ms``, next preset),
            ``"hold"`` (touching longer than ``long_ms``, show a hint),
            ``"long"`` (released between ``long_ms`` and ``delete_ms``,
            save preset), ``"delete"`` (touching longer than
            ``delete_ms``, delete preset) or ``None``.
        """
        now = time.ticks_ms()
        touched = self.pin.value() == 1
        event = None

        if touched and not self.touched:          # finger placed
            self.start_ms = now
            self.stage = 0
        elif touched:                             # still touching
            held = time.ticks_diff(now, self.start_ms)
            if self.stage < 2 and held >= self.delete_ms:
                self.stage = 2
                event = "delete"
            elif self.stage < 1 and held >= self.long_ms:
                self.stage = 1
                event = "hold"
        elif self.touched:                        # finger released
            event = ("short", "long", None)[self.stage]

        self.touched = touched
        return event

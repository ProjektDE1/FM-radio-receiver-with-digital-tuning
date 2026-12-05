"""Rotary encoder KY-040 read with GPIO interrupts.

Author: Samuel Pažítka. License: MIT.
"""

from machine import Pin

# (old_state << 2) | new_state -> +1 clockwise, -1 anticlockwise, 0 bounce
# state = (CLK << 1) | DT
_TABLE = (0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0)


class RotaryEncoder:
    """Rotary encoder with interrupts on CLK and DT.

    One click is 4 transitions of the quadrature signal. Contact bounce
    gives invalid transitions, which count 0, so one click is always
    exactly one step.

    :param clk_pin: GPIO of the CLK (A) output.
    :param dt_pin: GPIO of the DT (B) output.
    :param steps_per_click: transitions per click (4 for KY-040).
    """

    def __init__(self, clk_pin, dt_pin, steps_per_click=4):
        self.clk = Pin(clk_pin, Pin.IN, Pin.PULL_UP)
        self.dt = Pin(dt_pin, Pin.IN, Pin.PULL_UP)
        self.steps_per_click = steps_per_click
        self._state = (self.clk.value() << 1) | self.dt.value()
        self._count = 0
        self._used = 0
        self.clk.irq(trigger=Pin.IRQ_RISING | Pin.IRQ_FALLING, handler=self.handler)
        self.dt.irq(trigger=Pin.IRQ_RISING | Pin.IRQ_FALLING, handler=self.handler)

    def handler(self, pin):
        """Interrupt handler: only updates the counter (no I2C, no print)."""
        new = (self.clk.value() << 1) | self.dt.value()
        self._count += _TABLE[(self._state << 2) | new]
        self._state = new

    def get_change(self):
        """Return the number of whole clicks since the last call.

        :return: positive = clockwise, negative = anticlockwise.
        """
        clicks = int((self._count - self._used) / self.steps_per_click)
        self._used += clicks * self.steps_per_click
        return clicks

    def deinit(self):
        """Disable the interrupts."""
        self.clk.irq(handler=None)
        self.dt.irq(handler=None)

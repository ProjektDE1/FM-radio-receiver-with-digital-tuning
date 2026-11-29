from machine import Pin

# (old_state << 2) | new_state -> +1 clockwise, -1 anticlockwise, 0 bounce
# state = (CLK << 1) | DT
_TABLE = (0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0)


class RotaryEncoder:
    # KY-040, interrupts on CLK and DT, one click = 4 transitions,
    # bounce gives invalid transitions (0), so one click = exactly one step

    def __init__(self, clk_pin, dt_pin, steps_per_click=4):
        self.clk = Pin(clk_pin, Pin.IN, Pin.PULL_UP)
        self.dt = Pin(dt_pin, Pin.IN, Pin.PULL_UP)
        self.steps_per_click = steps_per_click
        self._state = (self.clk.value() << 1) | self.dt.value()
        self._count = 0
        self._used = 0
        self.clk.irq(trigger=Pin.IRQ_RISING | Pin.IRQ_FALLING, handler=self.handler)
        self.dt.irq(trigger=Pin.IRQ_RISING | Pin.IRQ_FALLING, handler=self.handler)

    # short interrupt handler: only updates the counter
    def handler(self, pin):
        new = (self.clk.value() << 1) | self.dt.value()
        self._count += _TABLE[(self._state << 2) | new]
        self._state = new

    def get_change(self):
        # number of whole clicks since the last call (+ = clockwise)
        clicks = int((self._count - self._used) / self.steps_per_click)
        self._used += clicks * self.steps_per_click
        return clicks

    def deinit(self):
        self.clk.irq(handler=None)
        self.dt.irq(handler=None)

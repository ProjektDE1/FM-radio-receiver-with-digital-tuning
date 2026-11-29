from machine import Pin
import time


class TouchSensor:
    # HW-763 (TTP223) touch sensor, no debounce needed (no contacts)
    # update() returns:
    #   "short"  released before long_ms           -> next preset
    #   "hold"   touching longer than long_ms      -> show a hint
    #   "long"   released between long_ms and delete_ms -> save preset
    #   "delete" touching longer than delete_ms    -> delete preset

    def __init__(self, pin, long_ms=800, delete_ms=5000):
        self.pin = Pin(pin, Pin.IN)
        self.long_ms = long_ms
        self.delete_ms = delete_ms
        self.touched = False
        self.start_ms = 0
        self.stage = 0          # 0 = short, 1 = hold reported, 2 = delete reported

    def update(self):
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

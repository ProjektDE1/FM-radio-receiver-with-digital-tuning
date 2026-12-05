"""Status RGB LED (common cathode) on three PWM outputs."""

from machine import Pin, PWM


class RgbLed:
    """Common-cathode RGB LED on three PWM pins.

    :param r_pin: red channel GPIO.
    :param g_pin: green channel GPIO.
    :param b_pin: blue channel GPIO.
    :param brightness: 0..1.
    """

    def __init__(self, r_pin, g_pin, b_pin, brightness=0.3):
        self.pwm = []
        for p in (r_pin, g_pin, b_pin):
            pwm = PWM(Pin(p))
            pwm.freq(1000)
            self.pwm.append(pwm)
        self.duty = int(65535 * brightness)
        self.off()

    def set(self, r, g, b):
        """Switch each colour on (1) or off (0)."""
        for pwm, on in zip(self.pwm, (r, g, b)):
            pwm.duty_u16(self.duty if on else 0)

    def red(self):
        """Red: no signal."""
        self.set(1, 0, 0)

    def green(self):
        """Green: station received."""
        self.set(0, 1, 0)

    def blue(self):
        """Blue: saved preset station."""
        self.set(0, 0, 1)

    def off(self):
        """Switch the LED off."""
        self.set(0, 0, 0)

    def deinit(self):
        """Switch off and release the PWM outputs."""
        self.off()
        for pwm in self.pwm:
            pwm.deinit()

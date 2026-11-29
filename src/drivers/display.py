"""SH1106 128x64 OLED display (XPF1116-07A module) with the radio screens."""

import framebuf
from drivers.sh1106 import SH1106_I2C


class Display:
    """Radio screens on the OLED display.

    :param i2c: shared ``machine.I2C`` object.
    :param addr: I2C address.
    """

    def __init__(self, i2c, addr=0x3C):
        if addr not in i2c.scan():
            raise OSError("Display not found")
        self.oled = SH1106_I2C(i2c, addr=addr)

    def _big_text(self, text, x, y, scale=3):
        # draw text from the 8x8 font enlarged scale times
        width = 8 * len(text)
        buf = bytearray(width)
        small = framebuf.FrameBuffer(buf, width, 8, framebuf.MONO_VLSB)
        small.text(text, 0, 0, 1)
        for sx in range(width):
            for sy in range(8):
                if buf[sx] & (1 << sy):
                    self.oled.fill_rect(x + sx * scale, y + sy * scale, scale, scale, 1)

    def _bar(self, x, y, width, height, value, maximum):
        # frame filled in proportion to value / maximum
        self.oled.rect(x, y, width, height, 1)
        filled = (width - 2) * min(value, maximum) // maximum
        self.oled.fill_rect(x + 1, y + 1, filled, height - 2, 1)

    def show_radio(self, freq, rssi, stereo, preset, station, song, tuning):
        """Main screen: station name, preset, stereo, frequency, song, RSSI."""
        o = self.oled
        o.fill(0)
        o.text(station[:8] or "FM", 0, 0)
        if preset:
            o.text(f"P{preset}", 76, 0)
        o.text("ST" if stereo else "MO", 112, 0)
        o.hline(0, 10, 128, 1)
        text = f"{freq // 10}.{freq % 10}"
        self._big_text(text, 128 - 24 * len(text), 14)
        o.text("tuning" if tuning else song[:12], 0, 41)
        o.text("MHz", 104, 41)
        o.text("RSSI", 0, 55)
        self._bar(36, 55, 92, 8, rssi, 75)
        o.show()

    def show_volume(self, volume, maximum=15):
        """Volume screen (encoder in volume mode)."""
        o = self.oled
        o.fill(0)
        o.text("VOLUME", 0, 0)
        o.text("SW=back", 72, 0)
        o.hline(0, 10, 128, 1)
        text = str(volume)
        self._big_text(text, (128 - 24 * len(text)) // 2, 16)
        self._bar(0, 50, 128, 12, volume, maximum)
        o.show()

    def show_message(self, line1, line2=""):
        """Two lines of text, e.g. "Saved P1"."""
        o = self.oled
        o.fill(0)
        o.text(line1, 0, 16)
        o.text(line2, 0, 36)
        o.show()

    def show_error(self, message):
        """Error screen, e.g. when the tuner is missing."""
        self.show_message("ERROR", message)

    def off(self):
        """Clear and switch the display off."""
        self.oled.fill(0)
        self.oled.show()
        self.oled.poweroff()

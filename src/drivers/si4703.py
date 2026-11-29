"""Si4703 FM tuner (HW-322 module) with RDS station name and song.

A read always starts at register 0x0A and a write always starts at
register 0x02, so the driver keeps a copy of all 16 registers.
Frequencies are in units of 100 kHz (1025 = 102.5 MHz).

Source: Si4702/03-C19 data sheet, AN230 programming guide.
"""

from machine import Pin
import time

POWERCFG = 0x02
CHANNEL = 0x03
SYSCONFIG1 = 0x04
SYSCONFIG2 = 0x05
TEST1 = 0x07
STATUSRSSI = 0x0A
RDSB, RDSC, RDSD = 0x0D, 0x0E, 0x0F

BAND_BOTTOM = 875    # 87.5 MHz


def _char(code):
    # printable character, anything else becomes a space
    return chr(code) if 32 <= code <= 126 else " "


class Si4703:
    """Si4703 FM tuner on the I2C bus.

    :param i2c: ``machine.I2C`` object, created after :meth:`reset`.
    :param addr: I2C address.
    :param volume: start volume 0..15.
    """

    @staticmethod
    def reset(rst_pin, sda_pin):
        """Reset the chip into I2C mode: SDA must be LOW while RST rises.
        Call it before the ``machine.I2C`` object is created."""
        rst = Pin(rst_pin, Pin.OUT, value=0)
        Pin(sda_pin, Pin.OUT, value=0)
        time.sleep_ms(1)
        rst.value(1)
        time.sleep_ms(1)

    def __init__(self, i2c, addr=0x10, volume=8):
        if addr not in i2c.scan():
            raise OSError("Tuner not found")
        self.i2c = i2c
        self.addr = addr
        self.regs = [0] * 16
        self.clear_rds()

        self._read()
        self.regs[TEST1] = 0x8100             # start the crystal oscillator
        self._write()
        time.sleep_ms(500)
        self._read()
        self.regs[POWERCFG] = 0x4001          # unmute + enable
        self._write()
        time.sleep_ms(110)
        self._read()
        self.regs[SYSCONFIG1] |= 0x1800       # RDS on, 50 us de-emphasis (Europe)
        self.regs[SYSCONFIG2] = 0x0010 | volume   # 87.5-108 MHz, 100 kHz step
        self._write()
        time.sleep_ms(110)

    def _read(self):
        data = self.i2c.readfrom(self.addr, 32)
        for i in range(16):
            self.regs[(0x0A + i) % 16] = (data[2 * i] << 8) | data[2 * i + 1]

    def _write(self):
        data = bytearray()
        for reg in self.regs[POWERCFG:TEST1 + 1]:
            data += bytes([reg >> 8, reg & 0xFF])
        self.i2c.writeto(self.addr, data)

    # --- tuning (in steps, so main.py can await in between) ---------------
    def start_tune(self, freq):
        """Start tuning to ``freq``; returns immediately."""
        self.regs[CHANNEL] = 0x8000 | (freq - BAND_BOTTOM)   # TUNE bit + channel
        self._write()
        self.clear_rds()

    def tune_complete(self):
        """Return ``True`` when the tuner reports Seek/Tune Complete (STC)."""
        self._read()
        return bool(self.regs[STATUSRSSI] & 0x4000)

    def end_tune(self):
        """Clear the TUNE bit after :meth:`tune_complete` returned ``True``."""
        self.regs[CHANNEL] &= 0x7FFF
        self._write()

    # --- status and audio --------------------------------------------------
    def status(self):
        """Return ``(rssi, stereo)``; RSSI in dBuV (0..75)."""
        self._read()
        reg = self.regs[STATUSRSSI]
        return reg & 0xFF, bool(reg & 0x0100)

    def set_volume(self, volume):
        """Set the volume 0..15."""
        self.regs[SYSCONFIG2] = (self.regs[SYSCONFIG2] & 0xFFF0) | volume
        self._write()

    def power_off(self):
        """Switch the tuner off."""
        self.regs[POWERCFG] = 0x0041
        self._write()

    # --- RDS -----------------------------------------------------------------
    def clear_rds(self):
        """Forget the station name and song (after tuning)."""
        self.station = ""
        self.song = ""
        self._ps = [" "] * 8
        self._rt = [" "] * 64
        self._rt_ab = 0

    def read_rds(self):
        """Read a new RDS group, if one is ready (one comes every ~88 ms).

        Group 0A/0B: 2 characters of the station name (8 characters).
        Group 2A: 4 characters of the radio text (64 characters, ends with
        ``\\r``). The texts are updated when their last part arrives.

        :return: ``True`` if the station name or the song changed.
        """
        self._read()
        if not self.regs[STATUSRSSI] & 0x8000:      # RDSR: no new group
            return False
        b, c, d = self.regs[RDSB], self.regs[RDSC], self.regs[RDSD]
        old = (self.station, self.song)
        group = b >> 12
        version_b = b & 0x0800

        if group == 0:                              # station name
            seg = b & 0x03
            self._ps[2 * seg] = _char(d >> 8)
            self._ps[2 * seg + 1] = _char(d & 0xFF)
            if seg == 3:
                self.station = "".join(self._ps).strip()

        elif group == 2 and not version_b:          # radio text (song)
            if (b >> 4) & 1 != self._rt_ab:         # A/B flag: new text
                self._rt_ab ^= 1
                self._rt = [" "] * 64
            seg = b & 0x0F
            codes = (c >> 8, c & 0xFF, d >> 8, d & 0xFF)
            for i, code in enumerate(codes):
                self._rt[4 * seg + i] = "\r" if code == 0x0D else _char(code)
            if 0x0D in codes or seg == 15:          # last part of the text
                text = "".join(self._rt).split("\r")[0]
                self.song = " ".join(text.split())

        return (self.station, self.song) != old

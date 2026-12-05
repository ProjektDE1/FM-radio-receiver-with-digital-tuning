"""
Measurements for the README (evidence of testing).

For every station in ``STATIONS`` (or in presets.json, if it exists) it
measures:

* tuning time: from ``start_tune()`` until the tuner is ready again,
* RSSI (average of 5 readings) and stereo,
* time until the RDS station name and the song appear (max. 15 s),

and then the time of one display redraw (``show_radio``).
At the end it prints the results as a Markdown table for the README.

Copy ``src/`` to the Pico (config.py + drivers/), connect headphones
(they are the antenna) and run this file.
"""

from machine import I2C, Pin
import json
import time

import config as cfg
from drivers.si4703 import Si4703
from drivers.display import Display

# Edit: stations to measure (100 kHz units) + one empty frequency
STATIONS = [1025, 1030, 1063, 931, 875]
RDS_TIMEOUT_MS = 15000


def tune_time(tuner, freq):
    """Tune and return the time in ms until the tuner is ready."""
    start = time.ticks_us()
    tuner.start_tune(freq)
    while not tuner.tune_complete():
        if time.ticks_diff(time.ticks_us(), start) > 1_000_000:
            return None
    tuner.end_tune()
    while tuner.tune_complete():
        pass
    return time.ticks_diff(time.ticks_us(), start) / 1000


def rssi_avg(tuner, n=5):
    """Average RSSI of n readings and the stereo flag."""
    total, stereo = 0, False
    for _ in range(n):
        rssi, stereo = tuner.status()
        total += rssi
        time.sleep_ms(100)
    return total / n, stereo


def rds_times(tuner):
    """Return (ms until station name, ms until song) or None if not received."""
    start = time.ticks_ms()
    t_name = t_song = None
    while time.ticks_diff(time.ticks_ms(), start) < RDS_TIMEOUT_MS:
        tuner.read_rds()
        now = time.ticks_diff(time.ticks_ms(), start)
        if tuner.station and t_name is None:
            t_name = now
        if tuner.song and t_song is None:
            t_song = now
        if t_name is not None and t_song is not None:
            break
        time.sleep_ms(cfg.RDS_PERIOD_MS)
    return t_name, t_song


def redraw_time(display, n=20):
    """Average time of one radio screen redraw in ms."""
    start = time.ticks_us()
    for i in range(n):
        display.show_radio(1025 + i, 40, True, 1, "TEST FM", "Artist - Song", False)
    return time.ticks_diff(time.ticks_us(), start) / n / 1000


def main():
    Si4703.reset(cfg.TUNER_RST_PIN, cfg.SDA_PIN)
    i2c = I2C(cfg.I2C_ID, sda=Pin(cfg.SDA_PIN), scl=Pin(cfg.SCL_PIN), freq=cfg.I2C_FREQ)
    display = Display(i2c, cfg.DISPLAY_ADDR)
    tuner = Si4703(i2c, cfg.TUNER_ADDR, cfg.VOLUME)

    stations = STATIONS
    try:
        with open(cfg.PRESETS_FILE) as f:
            stations = json.load(f) + [STATIONS[-1]]
    except (OSError, ValueError):
        pass

    rows = []
    for freq in stations:
        display.show_message("Measuring", f"{freq // 10}.{freq % 10} MHz")
        t_tune = tune_time(tuner, freq)
        time.sleep_ms(300)
        rssi, stereo = rssi_avg(tuner)
        t_name, t_song = rds_times(tuner)
        rows.append((freq, t_tune, rssi, stereo, tuner.station, t_name, t_song))
        print(f"{freq / 10:5.1f} MHz  tune {t_tune} ms  RSSI {rssi:.0f} dBuV  "
              f"{'ST' if stereo else 'MO'}  RDS '{tuner.station}' {t_name} ms, song {t_song} ms")

    t_draw = redraw_time(display)
    display.show_message("Done", "see the REPL")

    def ms(v):
        return "–" if v is None else f"{v:.0f} ms"

    print("\n| Frequency | Tuning time | RSSI | Stereo | RDS name | Name after | Song after |")
    print("|---|---|---|---|---|---|---|")
    for freq, t_tune, rssi, stereo, name, t_name, t_song in rows:
        print(f"| {freq / 10:.1f} MHz | {ms(t_tune)} | {rssi:.0f} dBµV | "
              f"{'yes' if stereo else 'no'} | {name or '–'} | {ms(t_name)} | {ms(t_song)} |")
    print(f"\nDisplay redraw (show_radio, I2C {cfg.I2C_FREQ // 1000} kHz): {t_draw:.1f} ms")


if __name__ == "__main__":
    main()

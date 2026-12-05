"""FM radio receiver with digital tuning – main application.

Tasks (uasyncio):

* input_task   every 20 ms  encoder -> frequency or volume, encoder button
                            -> mode, touch sensor -> presets
* tuner_task   on request   tunes, waits for the tuner with ``await``
* radio_task   every 40 ms  RDS (station name, song); every 500 ms RSSI + LED
* display_task every 200 ms redraws the display when something changed

The encoder interrupt only counts. No task awaits in the middle of an
I2C transfer, so the tuner and the display can share the bus.
"""

import asyncio
import json
import time
from machine import I2C, Pin

import config as cfg
from drivers.si4703 import Si4703
from drivers.display import Display
from drivers.rotary_encoder import RotaryEncoder
from drivers.button import Button
from drivers.touch_sensor import TouchSensor
from drivers.rgb_led import RgbLed


class State:
    """Values shared by the tasks."""

    def __init__(self, freq, presets):
        self.freq = freq            # selected frequency
        self.tuned = None           # frequency the tuner is on
        self.rssi = 0
        self.stereo = False
        self.volume = cfg.VOLUME
        self.volume_mode = False
        self.presets = presets
        self.message = None
        self.message_end = 0
        self.redraw = True
        self.tune_request = asyncio.Event()

    def show(self, line1, line2="", ms=cfg.MESSAGE_MS):
        self.message = (line1, line2)
        self.message_end = time.ticks_add(time.ticks_ms(), ms)
        self.redraw = True


def mhz(freq):
    """Format a frequency in 100 kHz units, e.g. ``1025`` -> ``"102.5 MHz"``."""
    return f"{freq // 10}.{freq % 10} MHz"


# --- presets in the Pico flash ------------------------------------------
def load_presets():
    """Load the preset list from the Pico flash (empty list if missing)."""
    try:
        with open(cfg.PRESETS_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def save_presets(presets):
    """Save the preset list to the Pico flash; return ``False`` on error."""
    try:
        with open(cfg.PRESETS_FILE, "w") as f:
            json.dump(presets, f)
        return True
    except OSError:
        return False


def touch_action(st, event):
    """React to a touch event: next / save / delete preset."""
    if event == "short":                          # next preset
        if not st.presets:
            st.show("No presets", "hold to save")
            return
        i = st.presets.index(st.freq) + 1 if st.freq in st.presets else 0
        st.freq = st.presets[i % len(st.presets)]
        st.tune_request.set()
        st.redraw = True

    elif event == "hold":
        st.show("Release: save", "Hold 5s: delete", cfg.DELETE_TOUCH_MS - cfg.LONG_TOUCH_MS)

    elif event == "long":                         # save preset
        if st.freq in st.presets:
            st.show("Already saved", f"P{st.presets.index(st.freq) + 1}")
            return
        if len(st.presets) >= cfg.MAX_PRESETS:
            st.presets.pop(0)
        st.presets.append(st.freq)
        ok = save_presets(st.presets)
        st.show(f"Saved P{len(st.presets)}" if ok else "Save failed", mhz(st.freq))

    elif event == "delete":                       # delete preset
        if st.freq not in st.presets:
            st.show("Not a preset", mhz(st.freq))
            return
        st.presets.remove(st.freq)
        ok = save_presets(st.presets)
        st.show("Deleted" if ok else "Delete failed", mhz(st.freq))


# --- tasks ---------------------------------------------------------------
async def input_task(st, encoder, button, touch, tuner):
    """Every 20 ms: encoder, encoder button and touch sensor."""
    last_move = time.ticks_ms()
    pending = False
    while True:
        now = time.ticks_ms()

        if button.update():                       # frequency <-> volume
            st.volume_mode = not st.volume_mode
            st.redraw = True

        steps = encoder.get_change()
        if steps and st.volume_mode:
            st.volume = max(0, min(15, st.volume + steps))
            tuner.set_volume(st.volume)
            st.redraw = True
        elif steps:
            # 0.1 MHz per click, 108.0 -> 87.5 and back
            span = cfg.FREQ_MAX - cfg.FREQ_MIN + 1
            st.freq = cfg.FREQ_MIN + (st.freq + steps - cfg.FREQ_MIN) % span
            st.redraw = True
            last_move = now
            pending = True

        if pending and time.ticks_diff(now, last_move) >= cfg.TUNE_DELAY_MS:
            pending = False                       # knob stopped -> tune
            st.tune_request.set()

        touch_action(st, touch.update())
        await asyncio.sleep_ms(cfg.INPUT_PERIOD_MS)


async def wait_stc(tuner, value):
    """Wait until the tuner's STC bit equals ``value``; ``False`` on timeout."""
    start = time.ticks_ms()
    while tuner.tune_complete() != value:
        if time.ticks_diff(time.ticks_ms(), start) > cfg.TUNE_TIMEOUT_MS:
            return False
        await asyncio.sleep_ms(10)
    return True


async def tuner_task(st, tuner):
    """On a tune request: tune and wait for the tuner with ``await``."""
    while True:
        await st.tune_request.wait()
        st.tune_request.clear()
        if st.freq == st.tuned:
            continue
        freq = st.freq
        st.tuned = None
        tuner.start_tune(freq)
        ok = await wait_stc(tuner, True)          # tuning done
        tuner.end_tune()
        ok = await wait_stc(tuner, False) and ok  # ready for the next tune
        if ok:
            st.tuned = freq
        else:
            st.show("Tune timeout", mhz(freq))
        st.redraw = True


async def radio_task(st, tuner, led):
    """Every 40 ms RDS; every 500 ms RSSI, stereo and the RGB LED."""
    last_status = 0
    while True:
        now = time.ticks_ms()
        if st.tuned is not None:
            if tuner.read_rds():                  # station name / song changed
                st.redraw = True
            if time.ticks_diff(now, last_status) >= cfg.STATUS_PERIOD_MS:
                last_status = now
                rssi, stereo = tuner.status()
                if (rssi, stereo) != (st.rssi, st.stereo):
                    st.rssi, st.stereo = rssi, stereo
                    st.redraw = True
                # blue = preset, green = station, red = no signal
                if st.tuned in st.presets:
                    led.blue()
                elif rssi >= cfg.RSSI_STATION:
                    led.green()
                else:
                    led.red()
        await asyncio.sleep_ms(cfg.RDS_PERIOD_MS)


async def display_task(st, display, tuner):
    """Every 200 ms: redraw the display when something changed."""
    scroll = 0
    song = ""
    while True:
        if st.message and time.ticks_diff(time.ticks_ms(), st.message_end) >= 0:
            st.message = None
            st.redraw = True

        if tuner.song != song:                    # new song -> start from the beginning
            song, scroll = tuner.song, 0
        elif len(song) > 12:                      # long song scrolls
            scroll = (scroll + 1) % (2 * (len(song) + 3))
            st.redraw = st.redraw or scroll % 2 == 0   # moves every 400 ms
        loop = song + "   " + song
        visible = loop[scroll // 2:scroll // 2 + 12] if len(song) > 12 else song

        if st.redraw:
            st.redraw = False
            if st.message:
                display.show_message(*st.message)
            elif st.volume_mode:
                display.show_volume(st.volume)
            else:
                preset = st.presets.index(st.freq) + 1 if st.freq in st.presets else None
                display.show_radio(st.freq, st.rssi, st.stereo, preset,
                                   tuner.station, visible, st.tuned != st.freq)
        await asyncio.sleep_ms(cfg.DISPLAY_PERIOD_MS)


# --- start-up -------------------------------------------------------------
def setup():
    """Initialise the hardware; the tuner reset must come before the I2C object."""
    Si4703.reset(cfg.TUNER_RST_PIN, cfg.SDA_PIN)
    i2c = I2C(cfg.I2C_ID, sda=Pin(cfg.SDA_PIN), scl=Pin(cfg.SCL_PIN), freq=cfg.I2C_FREQ)
    led = RgbLed(cfg.LED_R_PIN, cfg.LED_G_PIN, cfg.LED_B_PIN)
    led.set(1, 1, 1)                              # white = starting
    display = None
    try:
        display = Display(i2c, cfg.DISPLAY_ADDR)
        display.show_message("FM radio", "starting...")
        tuner = Si4703(i2c, cfg.TUNER_ADDR, cfg.VOLUME)
    except OSError as e:
        print("ERROR:", e)
        led.red()
        if display:
            display.show_error(str(e))
        raise
    encoder = RotaryEncoder(cfg.ENC_CLK_PIN, cfg.ENC_DT_PIN, cfg.ENC_STEPS_PER_CLICK)
    button = Button(cfg.ENC_SW_PIN)
    touch = TouchSensor(cfg.TOUCH_PIN, cfg.LONG_TOUCH_MS, cfg.DELETE_TOUCH_MS)
    return tuner, display, encoder, button, touch, led


async def run(tuner, display, encoder, button, touch, led):
    """Load presets, tune the start frequency and run the four tasks."""
    presets = load_presets()
    st = State(presets[0] if presets else cfg.FREQ_DEFAULT, presets)
    st.tune_request.set()                         # tune the start frequency
    await asyncio.gather(
        input_task(st, encoder, button, touch, tuner),
        tuner_task(st, tuner),
        radio_task(st, tuner, led),
        display_task(st, display, tuner),
    )


def main():
    """Entry point: set up the hardware and run until Ctrl+C."""
    tuner, display, encoder, button, touch, led = setup()
    try:
        asyncio.run(run(tuner, display, encoder, button, touch, led))
    except KeyboardInterrupt:
        print("\nProgram stopped. Exiting...")
    finally:
        encoder.deinit()
        tuner.power_off()
        display.off()
        led.deinit()
        asyncio.new_event_loop()


if __name__ == "__main__":
    main()

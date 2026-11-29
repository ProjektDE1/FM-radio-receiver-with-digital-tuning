# FM-radio-receiver-with-digital-tuning

# Team Members:

- Pažítka Samuel - Rotary Encoder, Touch Sensor, Git Maintenance
- Pupík Milan - I2C Communication, Display Driver
- Řihák Petr - FM Tuner, RGB LED 

# Overview
Our project is an FM radio receiver with digital tuning realized on a Raspberry Pi Pico 2 W. The user changes the frequency with a rotary encoder in 0.1 MHz steps. The station is tuned automatically as soon as the knob stops, so fast turning does not flood the I2C bus. Pressing the encoder switches the knob between frequency and volume control. A touch sensor is used for presets stored in the Pico flash: a short touch jumps to the next saved station, releasing it after 0.8 s saves the current station and holding it for 5 s deletes it. The display shows the frequency, signal strength, stereo/mono, the preset number and, if the station broadcasts RDS, its name and the song. The audio is played on headphones connected directly to the tuner module; the headphone cable also serves as the FM antenna. The RGB LED is blue on a saved station, green when a station is received and red when there is no signal.

The software is comprised of a main application ([main.py](src/main.py)), a configuration file ([config.py](src/config.py)) and a reusable class for every hardware component in [drivers](src/drivers): [Si4703](src/drivers/si4703.py), [Display](src/drivers/display.py), [RotaryEncoder](src/drivers/rotary_encoder.py), [TouchSensor](src/drivers/touch_sensor.py), [Button](src/drivers/button.py) and [RgbLed](src/drivers/rgb_led.py).

# Component list

| Component | Function | Interface | Supply | Datasheet |
|---|---|---|---|---|
| Raspberry Pi Pico 2 W | microcontroller (RP2350), MicroPython | — | USB 5 V | [Pico 2 W datasheet](https://pip-assets.raspberrypi.com/categories/1088-raspberry-pi-pico-2-w/documents/RP-008304-DS-2-pico-2-w-datasheet.pdf) |
| Pico Gravity Board V3.0 | connector board for the Pico | — | from Pico | — |
| HW-322 FM tuner (Si4703), headphone jack | FM reception, audio output | I2C (0x10) + RST | 3.3 V | [Si4702/03-C19](https://html.alldatasheet.com/html-pdf/525875/SILABS/SI4702-C19/444/2/SI4702-C19.html), [AN230 programming guide](https://cdn.sparkfun.com/assets/learn_tutorials/2/7/4/AN230.pdf) |
| XPF1116-07A display (SH1106) | frequency and status | I2C (0x3C) | 3.3 V | [SH1106](https://ssd1306.readthedocs.io/en/1.5.0/_downloads/SH1106.pdf) |
| Rotary encoder (KY-040) with push-button | tuning, volume (push-button = mode) | 2× GPIO (IRQ) + GPIO | 3.3 V | [KY-040](https://www.joy-it.net/en/products/COM-KY040RE) |
| HW-763 touch sensor (TTP223) | next / save / delete preset | GPIO | 3.3 V | [TTP223](https://components101.com/ics/ttp223-single-channel-touch-detector-ic) |
| RGB LED | signal / preset indication | 3× PWM | — | — |
| Headphones | audio output and antenna | 3.5 mm jack | — | — |

# Block Diagram
The diagram shows the data and control flow of the whole system. The **start-up** (top) runs once in the numbered order. Then `asyncio.gather()` starts four **tasks that run concurrently** and take turns at every `await`; each task is a loop (green arrow). The **encoder interrupt** can interrupt any task at any time but only updates a counter. Dashed red arrows show how the tasks signal each other through the shared state, the **hardware** (bottom) is connected to the tasks that use it.

![Block diagram](images/block_diagram.svg)

# Pin/Bus Plan

## Buses

| Bus | Pins | Speed | Devices |
|---|---|---|---|
| `I2C0` | SDA `D/4`, SCL `C/5` | 400 kHz | Si4703 FM tuner (`0x10`), display (`0x3C`) |

## Pins

| Pico 2 W pin | Direction | Signal | Component | Note |
|---|---|---|---|---|
| `GP2` | input | `I/O` | HW-763 touch sensor | active HIGH; short touch = next preset, release after 0.8 s = save, hold 5 s = delete |
| `GP21` | input | `SW` | rotary encoder | internal pull-up, active LOW, debounced 30 ms; toggles frequency / volume mode |
| `GP19` | input | `CLK` | rotary encoder | internal pull-up, IRQ on both edges |
| `GP20` | input | `DT` | rotary encoder | internal pull-up, IRQ on both edges |
| `GP12` | output (PWM) | `R` | RGB LED | through R1 220 Ω; red = no signal (RSSI < 20 dBµV) |
| `GP13` | output (PWM) | `G` | RGB LED | through R2 220 Ω; green = station received |
| `GP14` | output (PWM) | `B` | RGB LED | through R3 220 Ω; blue = saved preset station |
| `GP15` | output | `RST` | Si4703 | reset and bus-mode selection |

## Power

| Pico 2 W pin | Connected to |
|---|---|
| `3V3(OUT)` | Si4703 `3V3` and `SEN`, display `VCC`, encoder `+`, touch sensor `VCC` |
| `GND` | all module grounds, RGB LED common cathode, headphone jack sleeve |

# Wiring Diagram

![Wiring diagram](images/wiring_diagram.svg)

# Timing

We are using `uasyncio` tasks so that input handling, tuning and display updates never block each other.

| Activity | Runs as | Interval | Responsibility |
|---|---|---|---|
| Encoder edge | GPIO interrupt | on every CLK/DT edge | decodes the quadrature signal, only updates a counter |
| `input_task` | `uasyncio` task | 20 ms | encoder clicks → frequency (0.1 MHz, wraps around) or volume; tune request when the knob has been still for 150 ms; encoder button toggles the mode; touch sensor → next / save / delete preset |
| `tuner_task` | `uasyncio` task | on tune request | tunes the frequency; waits for the tuner (STC bit) with `await`, so other tasks keep running |
| `radio_task` | `uasyncio` task | 40 ms / 500 ms | every 40 ms reads a new RDS group (station name, song); every 500 ms reads RSSI and stereo and sets the RGB LED |
| `display_task` | `uasyncio` task | 200 ms | redraws the display when something changed, scrolls a long song |

# Repository Structure

```
src/
├── main.py                # application 
├── config.py              # pins, band limits, timing constants
└── drivers/
    ├── rotary_encoder.py  # RotaryEncoder – quadrature decoding, 1 click = 1 step
    ├── button.py          # Button – encoder push-button, debounced
    ├── touch_sensor.py    # TouchSensor – HW-763 touch sensor
    ├── si4703.py          # Si4703 – FM tuner + RDS (station name, song) 
    ├── display.py         # Display – OLED output 
    ├── sh1106.py          # SH1106 low-level OLED driver (third-party)
    └── rgb_led.py         # RgbLed – status LED 
tests/                     # stand-alone test of each component
docs/                      # Sphinx documentation source
images/                    # diagrams, photos, screenshots
poster/                    # A3 poster

```

# Software Requirements

**Firmware:** MicroPython **v1.29.0** for Raspberry Pi Pico 2 W (`RPI_PICO2_W`).

**Built-in MicroPython modules:**

| Module | Used for |
|---|---|
| `machine` | `Pin` (GPIO, interrupts), `I2C` (tuner and display), `PWM` (RGB LED) |
| `asyncio` (`uasyncio`) | concurrent tasks in `main.py` |
| `time` / `utime` | delays, `ticks_ms()` and `ticks_diff()` timing |
| `framebuf` | drawing text into the display buffer |
| `json` | saving presets to the Pico flash (`presets.json`) |

**Third-party code:**

| File | Source | Note |
|---|---|---|
| [`sh1106.py`](src/drivers/sh1106.py) | [MicroPython course labs](<https://gitlab.fekt.vut.cz/fryza/micropython-course-labs>), T. Frýza, BUT; based on Shujen Chen et al., *Raspberry Pi Pico Interfacing and Programming with MicroPython* | SH1106 OLED driver over I2C, used unchanged |

# Media
- **A3 poster** – *Soon*
- **Video demonstration** – *Soon*

# References and Tools
## Tools
- **VS Code + MicroPico:** Development and upload of MicroPython code.
- **Sphinx:** Generation of the API documentation.
- **Git/GitHub:** Version control and documentation.
- **Claude:** Used for general tech-support and verification.

## References
- **[MicroPython course labs, T. Frýza, BUT](<https://gitlab.fekt.vut.cz/fryza/micropython-course-labs>)** – source of `sh1106.py`
- **[MicroPython documentation – RP2 quick reference](<https://docs.micropython.org/en/latest/rp2/quickref.html>)**
- **[Silicon Labs – Si4702/03-C19 data sheet](<https://html.alldatasheet.com/html-pdf/525875/SILABS/SI4702-C19/444/2/SI4702-C19.html>)**
- **[Silicon Labs – AN230 Si4700/01/02/03 Programming Guide](<https://cdn.sparkfun.com/assets/learn_tutorials/2/7/4/AN230.pdf>)**
- **IEC 62106 – Radio Data System (RDS) specification** – group types 0A/0B (station name) and 2A (radio text)

# FM-radio-receiver-with-digital-tuning

# Team Members:

- Pažítka Samuel - Rotary Encoder, Touch Sensor, Git Maintenance
- Pupík Milan - I2C Communication, Display Driver
- Řihák Petr - FM Tuner, RGB LED 

# Overview
Our project is an FM radio receiver with digital tuning realized on a Raspberry Pi Pico 2 W. The user changes the frequency with a rotary encoder in 0.1 MHz steps. The station is tuned automatically as soon as the knob stops, so fast turning does not flood the I2C bus. Pressing the encoder switches the knob between frequency and volume control. A touch sensor is used for presets stored in the Pico flash: a short touch jumps to the next saved station, releasing it after 0.8 s saves the current station and holding it for 5 s deletes it. The display shows the frequency, signal strength, stereo/mono, the preset number and, if the station broadcasts RDS, its name and the song. The audio is played on headphones connected directly to the tuner module; the headphone cable also serves as the FM antenna. The RGB LED is blue on a saved station, green when a station is received and red when there is no signal.

The software is comprised of a main application ([main.py](src/main.py)), a configuration file ([config.py](src/config.py)) and a reusable class for every hardware component in [drivers](src/drivers): [Si4703](src/drivers/si4703.py), [Display](src/drivers/display.py), [RotaryEncoder](src/drivers/rotary_encoder.py), [TouchSensor](src/drivers/touch_sensor.py), [Button](src/drivers/button.py) and [RgbLed](src/drivers/rgb_led.py).

# Component list

| Component | Qty | Function | Interface | Supply | Datasheet |
|---|---|---|---|---|---|
| Raspberry Pi Pico 2 W | 1 | microcontroller (RP2350), MicroPython | — | USB 5 V | [Pico 2 W datasheet](https://pip-assets.raspberrypi.com/categories/1088-raspberry-pi-pico-2-w/documents/RP-008304-DS-2-pico-2-w-datasheet.pdf) |
| Pico Gravity Board V3.0 | 1 | connector board for the Pico | — | from Pico | — |
| HW-322 FM tuner (Si4703), headphone jack | 1 | FM reception, audio output | I2C (0x10) + RST | 3.3 V | [Si4702/03-C19](https://html.alldatasheet.com/html-pdf/525875/SILABS/SI4702-C19/444/2/SI4702-C19.html), [AN230 programming guide](https://cdn.sparkfun.com/assets/learn_tutorials/2/7/4/AN230.pdf) |
| XPF1116-07A display (SH1106) | 1 | frequency and status | I2C (0x3C) | 3.3 V | [SH1106](https://ssd1306.readthedocs.io/en/1.5.0/_downloads/SH1106.pdf) |
| Rotary encoder (KY-040) with push-button | 1 | tuning, volume | 2× GPIO (IRQ) + GPIO | 3.3 V | [KY-040](https://www.joy-it.net/en/products/COM-KY040RE) |
| HW-763 touch sensor (TTP223) | 1 | next / save / delete preset | GPIO | 3.3 V | [TTP223](https://components101.com/ics/ttp223-single-channel-touch-detector-ic) |
| RGB LED (common cathode) | 1 | signal / preset indication | 3× PWM | — | — |
| Headphones | 1 | audio output and antenna | 3.5 mm jack | — | — |

# Block Diagram
The diagram shows the data and control flow of the whole system. The **start-up** (top) runs once in the order. Then `asyncio.gather()` starts four **tasks that run concurrently** and take turns at every `await`; each task is a loop (green arrow). The **encoder interrupt** can interrupt any task at any time but only updates a counter.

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
| `GP12` | output (PWM) | `R` | RGB LED | red = no signal (RSSI < 20 dBµV) |
| `GP13` | output (PWM) | `G` | RGB LED | green = station received |
| `GP14` | output (PWM) | `B` | RGB LED | blue = saved preset station |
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
| `display_task` | `uasyncio` task | 200 ms | redraws the display when something changed, scrolls a song name |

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
tests/
├── test_i2c_scan.py       # I2C bus: both devices answer
├── test_tuner.py          # Si4703 reset into I2C mode, chip ID, registers
├── test_display.py        # all screens + redraw time at 100 / 400 kHz
├── test_encoder.py        # clicks -> frequency, direction, count
├── test_toucher.py        # short / hold / long / delete touch events
├── test_measure.py        # tuning time, RSSI, RDS time, redraw time -> table
└── test_results/          # screenshots of the test outputs
docs/                      # Sphinx documentation source (conf.py, index.rst, api.rst)
images/                    # block diagram, wiring diagram, photos/
poster/                    # A3 poster
LICENSE                    # MIT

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

| File | Source |
|---|---|---|
| [`sh1106.py`](src/drivers/sh1106.py) | [MicroPython course labs](<https://gitlab.fekt.vut.cz/fryza/micropython-course-labs>), T. Frýza, BUT; based on Shujen Chen et al., *Raspberry Pi Pico Interfacing and Programming with MicroPython*

# Setup and Operation

## Installation

1. Flash **MicroPython v1.29.0 for Raspberry Pi Pico 2 W** (`RPI_PICO2_W`)
2. Wire the components as in the [wiring diagram](#wiring-diagram) and connect headphones to the tuner.
3. Clone the repository and open it in VS Code with the **MicroPico** extension or in Thonny.
4. Upload to **MicroPico**: `main.py`, `config.py` and `drivers/`.

## Operation

| Control | Action |
|---|---|
| Turn the encoder | frequency ±0.1 MHz per click; tuned automatically 150 ms after the knob stops; 108.0 MHz → 87.5 MHz and back |
| Press the encoder | switch the knob between frequency and volume (0–15); press again to return |
| Short touch | next saved station |
| Touch, release after 0.8 s | save the current station as a preset (max. 9) |
| Touch held for 5 s | delete the current station from the presets |

| Display / LED | Meaning |
|---|---|
| Header | RDS station name (or "FM"), preset number `P1`…, `ST` stereo / `MO` mono |
| Line under the frequency | `tuning` while tuning, otherwise the RDS song (scrolls when long) |
| RSSI bar | signal strength 0–75 dBµV |
| LED blue / green / red | saved preset / station received (RSSI ≥ 20 dBµV) / no signal |

# Testing

Every component was first tested on its own with a script in [tests](tests), then the complete system with `main.py`.

## Component tests

| Test | What it checks | Result |
|---|---|---|
| [test_i2c_scan.py](tests/test_i2c_scan.py) | both devices answer on the shared I2C0 bus (after the tuner reset) | ✓ `0x10` Si4703 and `0x3C` OLED found at 400 kHz – [output](tests/test_results/test_i2c.png) |
| [test_tuner.py](tests/test_tuner.py) | reset into I2C mode, chip identification, register read | ✓ DEVICEID `0x1242`, CHIPID `0x0800` (Si4703) – [output](tests/test_results/test_tuner.png) |
| [test_display.py](tests/test_display.py) | all screens, time of one screen redraw | ✓ 100 kHz: avg **117.2 ms**; 400 kHz: avg **38.9 ms** – [output](tests/test_results/test_display.png) |
| [test_encoder.py](tests/test_encoder.py) | one click = one 0.1 MHz step, direction, no lost clicks | ✓ frequency follows the clicks in both directions – [output](tests/test_results/test_encoder.png) |
| [test_toucher.py](tests/test_toucher.py) | one touch gives exactly one event, short / long touch | ✓ every touch produced one event, no double events – [output](tests/test_results/test_touch.png) |
| RGB LED | all colours on the PWM pins | ✓ red, green, blue and mixed colours – [output](tests/test_results/test_rgbled.png) |

## System test and measurements

[test_measure.py](tests/test_measure.py) tunes every saved station and one empty frequency and measures the tuning time, RSSI and the time until the RDS name and song appear.

| Frequency | Tuning time | RSSI | Stereo | RDS name | Name after | Song after |
|---|---|---|---|---|---|---|
| 102.0 MHz | 55 ms | 37 dBµV | yes | R-DVOJKA | 168 ms | 3618 ms |
| 103.0 MHz | 54 ms | 12 dBµV | no | KROKODYL | 10805 ms | – |
| 105.5 MHz | 54 ms | 31 dBµV | no | EVROPA 2 | 85 ms | 4190 ms |
| 93.1 MHz | 52 ms | 27 dBµV | no | R-BeNO | 416 ms | – |
| 87.5 MHz | 54 ms | 28 dBµV | no | – | – | – |

Display redraw (`show_radio`, I2C 400 kHz): **41.3 ms**. RDS wait limit: 15 s; "–" = not received within it.

**Findings:**
- Tuning takes **52–55 ms**. If the program waited with a blocking loop, the inputs and the display would stop for that time; 
- The **RDS station name** appears after 85 ms to 0.4 s on strong stations, but after 10.8 s on the weak 103.0 MHz. Radio text came after about 4 s from the stations that send it.
- The display redraw (41.3 ms) matches the component test (38.9 ms) and confirms the 200 ms display period.

The complete function is shown in the [video](#media); every feature (start-up, tuning, presets, volume, band wrap-around, RDS) worked as expected.

## Photos

| Prototype | RDS: station name and song |
|---|---|
| ![Prototype](images/photos/prototype.jpg) | ![RDS](images/photos/rds_display.jpg) |
| **Volume mode** | **Preset saved** |
| ![Volume](images/photos/volume_mode.jpg) | ![Preset saved](images/photos/preset_saved.jpg) |

# Documentation

The API documentation is generated with **Sphinx** from the docstrings in `src/`. The Sphinx sources and the build instructions are in [docs](docs/README.md).

# Assumptions and Limitations

- **Antenna:** the Si4703 uses the headphone cable as its antenna; without headphones the reception (RSSI) is poor and easily influenced by headphone cable position.
- **Audio** goes only to the headphone jack of the tuner module.
- **Display redraw blocks the program for ~40 ms**. Other tasks wait meanwhile, so an input can be handled up to ~40 ms later; encoder clicks are not lost, because the interrupt keeps counting.
- **RSSI threshold** for the green LED (20 dBµV) was set experimentally indoors.
- **RDS:** only radio text version 2A (64 characters) is decoded; a text is shown when its last part arrives. Blocks are not checked for errors, so with a weak signal a wrong character can appear.
- **Presets:** max. 9, stored in `presets.json` in the Pico flash; the volume is not saved after power-off.

# Media
- **[A3 poster](poster/de2_proj_poster_ppp.pdf)**
- **[Video demonstration](https://youtu.be/qljLLULMRT4)**

# References and Tools
## Tools
- **VS Code + MicroPico:** Development and upload of MicroPython code.
- **Sphinx:** Generation of the API documentation.
- **Git/GitHub:** Version control and documentation.
- **Claude:** Used for general tech-support and verification, Sphinx and testing files.

## References
- **[MicroPython course labs, T. Frýza, BUT](<https://gitlab.fekt.vut.cz/fryza/micropython-course-labs>)**
- **[MicroPython documentation – RP2 quick reference](<https://docs.micropython.org/en/latest/rp2/quickref.html>)**
- **[Silicon Labs – Si4702/03-C19 data sheet](<https://html.alldatasheet.com/html-pdf/525875/SILABS/SI4702-C19/444/2/SI4702-C19.html>)**
- **[Silicon Labs – AN230 Si4700/01/02/03 Programming Guide](<https://cdn.sparkfun.com/assets/learn_tutorials/2/7/4/AN230.pdf>)**
- **IEC 62106 – Radio Data System (RDS) specification** – group types 0A/0B (station name) and 2A (radio text)

# License

The project code is released under the [MIT License](LICENSE).
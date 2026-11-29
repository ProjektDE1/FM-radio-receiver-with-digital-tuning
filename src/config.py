"""Configuration: pins, band, timing. Frequencies in 100 kHz (1025 = 102.5 MHz)."""

# I2C0 bus shared by the tuner and the display
I2C_ID = 0
SDA_PIN = 4             # D/4
SCL_PIN = 5             # C/5
I2C_FREQ = 400_000
TUNER_ADDR = 0x10
DISPLAY_ADDR = 0x3C
TUNER_RST_PIN = 15

# Inputs
ENC_CLK_PIN = 19
ENC_DT_PIN = 20
ENC_SW_PIN = 21         # push-button: frequency / volume mode
ENC_STEPS_PER_CLICK = 4 # set 2 if one step needs two clicks
TOUCH_PIN = 2

# RGB LED
LED_R_PIN = 12
LED_G_PIN = 13
LED_B_PIN = 14

# Radio
FREQ_MIN = 875          # 87.5 MHz
FREQ_MAX = 1080         # 108.0 MHz
FREQ_DEFAULT = 1025     # when no preset is saved
VOLUME = 8              # 0..15
RSSI_STATION = 20       # dBuV, green LED at or above

# Timing [ms]
INPUT_PERIOD_MS = 20
TUNE_DELAY_MS = 150     # knob still this long -> tune
TUNE_TIMEOUT_MS = 1000
RDS_PERIOD_MS = 40      # an RDS group comes every ~88 ms
STATUS_PERIOD_MS = 500  # RSSI and LED
DISPLAY_PERIOD_MS = 200 # max. 5 Hz, song scrolls every 2nd redraw
LONG_TOUCH_MS = 800     # release after this = save preset
DELETE_TOUCH_MS = 5000  # hold this long = delete preset
MESSAGE_MS = 1500

# Presets
PRESETS_FILE = "presets.json"
MAX_PRESETS = 9

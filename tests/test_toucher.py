from drivers.touch_sensor import TouchSensor
import time

TOUCH_PIN = 2

def main():
    touch = TouchSensor(TOUCH_PIN)
    events = 0

    print("Tap or hold the sensor; press Ctrl+C to stop.")

    try:
        while True:
            event = touch.update()

            if event == "short":
                events += 1
                print(f"{time.ticks_ms()} Short touch: next preset (#{events})")

            elif event == "hold":
                print(f"{time.ticks_ms()}   held 0.8 s: release = save, hold 5 s = delete")

            elif event == "long":
                events += 1
                print(f"{time.ticks_ms()} Long touch: save preset (#{events})")

            elif event == "delete":
                events += 1
                print(f"{time.ticks_ms()} 5 s touch: delete preset (#{events})")

            time.sleep_ms(20)

    except KeyboardInterrupt:
        print(f"\nProgram stopped. Exiting... ({events} events)")


if __name__ == "__main__":
    main()
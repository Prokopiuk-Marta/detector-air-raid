import time

import network
import rp2
from machine import ADC, PWM, Pin

import config

try:
    import requests
except ImportError:
    import urequests as requests

POLL_SECONDS = 30
HTTP_TIMEOUT = 8
WIFI_TIMEOUT_SECONDS = 20
BLINK_MS = {"fast": 150, "slow": 700}
OK_PULSE = (60, 3000)
SCREEN_BRIGHT_SECONDS = 30
SCREEN_DIM = 0.15
BATTERY_EMPTY, BATTERY_FULL = 3.3, 4.2

SOUNDS = {
    "red": [(1320, 350), (0, 120), (1320, 350), (0, 120), (1320, 350)],
    "yellow": [(880, 350)],
    "down": [(660, 150), (0, 80), (520, 250)],
}



def leds_for(status, wifi_ok):
    """Режим кожного світлодіода: "off", "on", "fast", "slow" або "pulse"."""
    leds = {"alert": "off", "down": "off", "ok": "off", "data": "off", "wifi": "off"}
    if not wifi_ok:
        leds["wifi"] = "slow"
        return leds
    if status is None:
        leds["data"] = "slow"
        return leds
    alert = status.get("alert") is not None
    stale = bool(status.get("stale"))
    down = bool(status.get("services_down")) and not stale
    if alert:
        leds["alert"] = "fast"
    if stale:
        leds["data"] = "on"
    if down:
        leds["down"] = "on"
    if not alert and not stale and not down:
        leds["ok"] = "pulse"
    return leds


def band_for(status, wifi_ok):
    """Текст і колір смуги під заголовком екрана."""
    import display

    if not wifi_ok:
        return "NO WI-FI", display.GREY_BG
    if status is None:
        return "SERVER ERROR", display.PURPLE_BG
    level = status.get("alert")
    if level == "red":
        return "ALERT: RED", display.RED_BG
    if level == "yellow":
        return "ALERT: YELLOW", display.YELLOW_BG
    if status.get("stale"):
        return "NO FRESH DATA", display.PURPLE_BG
    return "NO ALERT", display.GREEN_BG


def screen_rows(status):
    """Рядки сервісів у порядку з config.SERVICES: [(коротка назва, up)]."""
    if not status:
        return []
    by_slug = {s["slug"]: s.get("up") for s in status.get("services", [])}
    rows = [
        (short, by_slug[slug]) for slug, short in config.SERVICES if slug in by_slug
    ]
    known = [slug for slug, _ in config.SERVICES]
    rows += [(slug, up) for slug, up in by_slug.items() if slug not in known]
    return rows


def sound_for(previous, current):
    """Звук на нову подію: тривога почалась (чи посилилась) або впав новий сервіс.

    previous, current — успішні відповіді сервера (None — ще не було).
    """
    if current is None:
        return None
    before_alert = previous.get("alert") if previous else None
    now_alert = current.get("alert")
    if now_alert == "red" and before_alert != "red":
        return "red"
    if now_alert == "yellow" and before_alert is None:
        return "yellow"
    if current.get("stale"):
        return None
    before_down = set(previous.get("services_down", [])) if previous else set()
    if set(current.get("services_down", [])) - before_down:
        return "down"
    return None


def is_lit(mode, now):
    if mode == "on":
        return True
    if mode in BLINK_MS:
        return (now // BLINK_MS[mode]) % 2 == 0
    if mode == "pulse":
        return now % OK_PULSE[1] < OK_PULSE[0]
    return False


def battery_percent(volts):
    if volts < 2.5:
        return None
    p = (volts - BATTERY_EMPTY) / (BATTERY_FULL - BATTERY_EMPTY) * 100
    return int(max(0, min(100, p)))



class Buzzer:
    def __init__(self, pin, button):
        self.pwm = PWM(Pin(pin)) if pin is not None else None
        self.button = button

    def play(self, name):
        if self.pwm is None or name is None:
            return
        for freq, ms in SOUNDS[name]:
            if self.button is not None and self.button.value() == 0:
                break  # «тиша»: натиснули під час сигналу
            if freq:
                self.pwm.freq(freq)
                self.pwm.duty_u16(20000)
            else:
                self.pwm.duty_u16(0)
            time.sleep_ms(ms)
        self.pwm.duty_u16(0)


def read_battery(adc):
    if adc is None:
        return None
    raw = sum(adc.read_u16() for _ in range(8)) / 8
    return battery_percent(raw / 65535 * 3.3 * 2)


def connect_wifi(wlan):
    if wlan.isconnected():
        return True
    print("Підключення до Wi-Fi", config.WIFI_SSID)
    wlan.connect(config.WIFI_SSID, config.WIFI_PASSWORD)
    deadline = time.ticks_add(time.ticks_ms(), WIFI_TIMEOUT_SECONDS * 1000)
    while not wlan.isconnected():
        if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
            print("Wi-Fi: не вдалося, статус", wlan.status())
            return False
        time.sleep_ms(250)
    print("Wi-Fi: підключено, IP", wlan.ifconfig()[0])
    return True


def fetch_status():
    """Словник з /status/ або None, якщо сервер не відповів як слід."""
    try:
        response = requests.get(config.API_URL, timeout=HTTP_TIMEOUT)
    except Exception as error:  # мережа, таймаут, DNS
        print("Запит не вдався:", error)
        return None
    try:
        if response.status_code != 200:
            print("Сервер відповів", response.status_code)
            return None
        return response.json()
    except Exception as error:  # не JSON
        print("Незрозуміла відповідь:", error)
        return None
    finally:
        response.close()


def make_display():
    if not config.DISPLAY:
        return None
    import display

    d = config.DISPLAY
    return display.Display(d["sck"], d["mosi"], d["res"], d["dc"], d["blk"])


def age_text(seconds):
    if seconds is None:
        return "upd --"
    if seconds < 100:
        return "upd %ds" % seconds
    return "upd %dm" % (seconds // 60)




def main():
    rp2.country("UA")
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)

    pins = {name: Pin(gp, Pin.OUT) for name, gp in config.LED_PINS.items()}
    onboard = Pin("LED", Pin.OUT)
    button = (
        Pin(config.BUTTON_PIN, Pin.IN, Pin.PULL_UP)
        if config.BUTTON_PIN is not None
        else None
    )
    buzzer = Buzzer(config.BUZZER_PIN, button)
    adc = ADC(config.BATTERY_PIN) if config.BATTERY_PIN is not None else None
    screen = make_display()

    for pin in pins.values():
        pin.value(1)
    time.sleep_ms(500)

    leds = leds_for(None, wifi_ok=False)
    last_ok = None
    last_ok_at = None
    next_poll = time.ticks_ms()
    bright_until = time.ticks_add(time.ticks_ms(), SCREEN_BRIGHT_SECONDS * 1000)
    next_footer = time.ticks_ms()

    while True:
        now = time.ticks_ms()

        if button is not None and button.value() == 0:
            print("Кнопка: тиша, екран яскравий")
            bright_until = time.ticks_add(now, SCREEN_BRIGHT_SECONDS * 1000)
            while button.value() == 0:
                time.sleep_ms(20)

        if time.ticks_diff(now, next_poll) >= 0:
            wifi_ok = connect_wifi(wlan)
            status = fetch_status() if wifi_ok else None
            leds = leds_for(status, wifi_ok)
            print("Стан:", status, "->", leds)

            if status is not None:
                sound = sound_for(last_ok, status)
                if sound:
                    bright_until = time.ticks_add(
                        time.ticks_ms(), SCREEN_BRIGHT_SECONDS * 1000
                    )
                buzzer.play(sound)
                last_ok, last_ok_at = status, time.ticks_ms()

            if screen is not None:
                message, bg = band_for(status, wifi_ok)
                data = (
                    status or last_ok
                )
                fresh = status is not None and not status.get("stale")
                screen.header(data.get("time") if data else None)
                screen.alert_band(message, bg)
                screen.service_rows(screen_rows(data), fresh)
                next_footer = time.ticks_ms()
            next_poll = time.ticks_add(time.ticks_ms(), POLL_SECONDS * 1000)

        now = time.ticks_ms()
        if screen is not None:
            screen.brightness(
                1.0 if time.ticks_diff(bright_until, now) > 0 else SCREEN_DIM
            )
            if time.ticks_diff(now, next_footer) >= 0:
                level = read_battery(adc)
                age = (
                    None
                    if last_ok_at is None
                    else time.ticks_diff(now, last_ok_at) // 1000
                )
                screen.footer(
                    "bat --" if level is None else "bat %d%%" % level, age_text(age)
                )
                next_footer = time.ticks_add(now, 5000)

        for name, pin in pins.items():
            pin.value(1 if is_lit(leds[name], now) else 0)
        onboard.value(pins["wifi"].value() if "wifi" in pins else 0)

        time.sleep_ms(20)


main()

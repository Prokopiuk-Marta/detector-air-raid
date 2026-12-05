WIFI_SSID = "назва-мережі"
WIFI_PASSWORD = "пароль"

API_URL = "http://192.168.0.105:8000/api/v1/status/"

LED_PINS = {
    "alert": 20,
    "down": 19,
    "ok": 18,
    "data": 17,
    "wifi": 16,
}

BUTTON_PIN = 14

BUZZER_PIN = 15

# None — живлення від USB.
BATTERY_PIN = None

DISPLAY = {"sck": 10, "mosi": 11, "res": 12, "dc": 13, "blk": 9}

SERVICES = [
    ("monobank", "mono"),
    ("privat24", "privat"),
    ("diia", "diia"),
    ("ukma-dms", "dms"),
    ("uz", "uz"),
]

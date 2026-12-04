WIFI_SSID = "назва-мережі"
WIFI_PASSWORD = "пароль"

API_URL = "http://192.168.0.105:8000/api/v1/status/"

# Світлодіоди: правий ряд Pico знизу (піни 26, 25, 24, 22, 21), спільний GND — пін 23.
LED_PINS = {
    "alert": 20,
    "down": 19,
    "ok": 18,
    "data": 17,
    "wifi": 16,
}

BUTTON_PIN = 14

BUZZER_PIN = 15

BATTERY_PIN = 26

# Екран ST7789 240x240 (SPI1). None — екрана немає.
DISPLAY = {"sck": 10, "mosi": 11, "res": 12, "dc": 13, "blk": 9}

SERVICES = [
    ("monobank", "mono"),
    ("privat24", "privat"),
    ("diia", "diia"),
    ("ukma-dms", "dms"),
    ("uz", "uz"),
]

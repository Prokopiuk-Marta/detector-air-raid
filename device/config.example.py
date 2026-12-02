# Wi-Fi: лише мережа 2.4 ГГц, Pico W не бачить 5 ГГц.
WIFI_SSID = "назва-мережі"
WIFI_PASSWORD = "пароль"

API_URL = "http://192.168.0.105:8000/api/v1/status/"

LED_PINS = {
    "alert": 2,
    "down": 3,
    "ok": 4,
    "data": 5,
    "wifi": 6,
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

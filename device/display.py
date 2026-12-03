import time

import framebuf
from machine import PWM, SPI, Pin

WIDTH = 240
HEIGHT = 240


def color(r, g, b):
    """Колір RGB565 з байтами в порядку, який очікує ST7789."""
    c = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
    return ((c & 0xFF) << 8) | (c >> 8)


BLACK = color(5, 7, 12)
WHITE = color(232, 235, 245)
GREY = color(110, 118, 135)
LINE = color(42, 51, 80)
GREEN = color(81, 207, 102)
RED = color(255, 90, 90)
RED_BG = color(200, 30, 30)
YELLOW_BG = color(230, 160, 0)
GREEN_BG = color(30, 120, 60)
PURPLE_BG = color(120, 40, 160)
GREY_BG = color(60, 66, 80)

HEADER = (0, 28)
BAND = (32, 36)
ROWS_Y = 76
ROW_H = 28
MAX_ROWS = 5
FOOTER = (216, 24)


class Display:
    def __init__(self, sck, mosi, res, dc, blk):
        self.spi = SPI(
            1, baudrate=40_000_000, polarity=1, phase=1, sck=Pin(sck), mosi=Pin(mosi)
        )
        self.res = Pin(res, Pin.OUT, value=1)
        self.dc = Pin(dc, Pin.OUT, value=0)
        self.light = PWM(Pin(blk))
        self.light.freq(1000)
        self.buf = bytearray(WIDTH * BAND[1] * 2)
        self.init()

    def cmd(self, c, data=None):
        self.dc.value(0)
        self.spi.write(bytes([c]))
        if data is not None:
            self.dc.value(1)
            self.spi.write(data)

    def init(self):
        self.res.value(0)
        time.sleep_ms(50)
        self.res.value(1)
        time.sleep_ms(120)
        self.cmd(0x01)  # програмний скидання
        time.sleep_ms(150)
        self.cmd(0x11)
        time.sleep_ms(120)
        self.cmd(0x3A, b"\x55")
        self.cmd(0x36, b"\x00")
        self.cmd(0x21)
        self.cmd(0x13)  # звичайний режим
        self.cmd(0x29)  # увімкнути дисплей
        self.brightness(1.0)
        self.fill(BLACK)

    def window(self, x, y, w, h):
        self.cmd(0x2A, bytes([x >> 8, x & 0xFF, (x + w - 1) >> 8, (x + w - 1) & 0xFF]))
        self.cmd(0x2B, bytes([y >> 8, y & 0xFF, (y + h - 1) >> 8, (y + h - 1) & 0xFF]))
        self.cmd(0x2C)
        self.dc.value(1)

    def brightness(self, level):
        self.light.duty_u16(int(max(0.0, min(1.0, level)) * 65535))

    def fill(self, c):
        line = bytearray(WIDTH * 2)
        framebuf.FrameBuffer(line, WIDTH, 1, framebuf.RGB565).fill(c)
        self.window(0, 0, WIDTH, HEIGHT)
        for _ in range(HEIGHT):
            self.spi.write(line)

    def band(self, y, h, bg):
        """Почати смугу: повертає буфер-полотно розміром 240 x h."""
        fb = framebuf.FrameBuffer(self.buf, WIDTH, h, framebuf.RGB565)
        fb.fill(bg)
        self._band = (y, h)
        return fb

    def flush(self):
        y, h = self._band
        self.window(0, y, WIDTH, h)
        self.spi.write(memoryview(self.buf)[: WIDTH * h * 2])

    @staticmethod
    def text(fb, s, x, y, fg, scale=2, align="left"):
        """Текст вбудованим шрифтом 8x8, збільшений у scale разів."""
        w = len(s) * 8
        if align == "right":
            x -= w * scale
        elif align == "center":
            x -= w * scale // 2
        glyphs = bytearray((w + 7) // 8 * 8)
        mono = framebuf.FrameBuffer(glyphs, w, 8, framebuf.MONO_HLSB)
        mono.fill(0)
        mono.text(s, 0, 0, 1)
        for gy in range(8):
            for gx in range(w):
                if mono.pixel(gx, gy):
                    fb.fill_rect(x + gx * scale, y + gy * scale, scale, scale, fg)

    def header(self, clock):
        fb = self.band(HEADER[0], HEADER[1], BLACK)
        self.text(fb, "DETECTOR BRO", 8, 10, WHITE, scale=1)
        self.text(fb, clock or "--:--", WIDTH - 8, 6, WHITE, scale=2, align="right")
        fb.hline(8, HEADER[1] - 1, WIDTH - 16, LINE)
        self.flush()

    def alert_band(self, message, bg):
        fb = self.band(BAND[0], BAND[1], bg)
        self.text(fb, message, WIDTH // 2, 10, WHITE, scale=2, align="center")
        self.flush()

    def service_rows(self, rows, fresh):
        """rows: список (коротка назва, up), up = True / False / None."""
        for i in range(MAX_ROWS):
            fb = self.band(ROWS_Y + i * ROW_H, ROW_H, BLACK)
            if i < len(rows):
                name, up = rows[i]
                if up is None:
                    word, col = "?", GREY
                elif up:
                    word, col = "UP", GREEN
                else:
                    word, col = "DOWN", RED
                self.text(fb, name[:8], 12, 6, WHITE if fresh else GREY, scale=2)
                self.text(
                    fb,
                    word,
                    WIDTH - 12,
                    6,
                    col if fresh else GREY,
                    scale=2,
                    align="right",
                )
            self.flush()

    def footer(self, battery, age):
        fb = self.band(FOOTER[0], FOOTER[1], BLACK)
        fb.hline(8, 0, WIDTH - 16, LINE)
        self.text(fb, battery, 12, 6, GREY, scale=2)
        self.text(fb, age, WIDTH - 12, 10, GREY, scale=1, align="right")
        self.flush()

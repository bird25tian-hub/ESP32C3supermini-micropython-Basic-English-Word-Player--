import time
import framebuf


class ST7735:
    def __init__(
        self,
        spi,
        dc,
        rst,
        cs,
        width=128,
        height=160,
        x_offset=2,
        y_offset=1,
        bgr=False,
    ):
        self.spi = spi
        self.dc = dc
        self.rst = rst
        self.cs = cs
        self.width = width
        self.height = height
        self.x_offset = x_offset
        self.y_offset = y_offset
        self.bgr = bgr

        self.dc.init(self.dc.OUT, value=0)
        self.rst.init(self.rst.OUT, value=1)
        self.cs.init(self.cs.OUT, value=1)

        self.buffer = bytearray(self.width * self.height * 2)
        self.fb = framebuf.FrameBuffer(
            self.buffer, self.width, self.height, framebuf.RGB565
        )
        self.init_display()

    def _write_cmd(self, cmd):
        self.cs(0)
        self.dc(0)
        self.spi.write(bytearray([cmd]))
        self.cs(1)

    def _write_data(self, buf):
        self.cs(0)
        self.dc(1)
        self.spi.write(buf)
        self.cs(1)

    def reset(self):
        self.rst(1)
        time.sleep_ms(20)
        self.rst(0)
        time.sleep_ms(40)
        self.rst(1)
        time.sleep_ms(120)

    def _set_window(self, x0, y0, x1, y1):
        x0 += self.x_offset
        x1 += self.x_offset
        y0 += self.y_offset
        y1 += self.y_offset
        self._write_cmd(0x2A)
        self._write_data(
            bytearray([(x0 >> 8) & 0xFF, x0 & 0xFF, (x1 >> 8) & 0xFF, x1 & 0xFF])
        )
        self._write_cmd(0x2B)
        self._write_data(
            bytearray([(y0 >> 8) & 0xFF, y0 & 0xFF, (y1 >> 8) & 0xFF, y1 & 0xFF])
        )
        self._write_cmd(0x2C)

    def init_display(self):
        self.reset()
        self._write_cmd(0x11)  # Sleep out
        time.sleep_ms(120)

        # Frame rate control (normal mode)
        self._write_cmd(0xB1)
        self._write_data(bytearray([0x01, 0x2C, 0x2D]))
        self._write_cmd(0xB2)
        self._write_data(bytearray([0x01, 0x2C, 0x2D]))
        self._write_cmd(0xB3)
        self._write_data(bytearray([0x01, 0x2C, 0x2D, 0x01, 0x2C, 0x2D]))

        # Column inversion
        self._write_cmd(0xB4)
        self._write_data(bytearray([0x07]))

        # Power sequence
        self._write_cmd(0xC0)
        self._write_data(bytearray([0xA2, 0x02, 0x84]))
        self._write_cmd(0xC1)
        self._write_data(bytearray([0xC5]))
        self._write_cmd(0xC2)
        self._write_data(bytearray([0x0A, 0x00]))
        self._write_cmd(0xC3)
        self._write_data(bytearray([0x8A, 0x2A]))
        self._write_cmd(0xC4)
        self._write_data(bytearray([0x8A, 0xEE]))

        # VCOM
        self._write_cmd(0xC5)
        self._write_data(bytearray([0x0E]))

        # MADCTL: MX | MY | (BGR if needed)
        madctl = 0xC0 | (0x08 if self.bgr else 0x00)
        self._write_cmd(0x36)
        self._write_data(bytearray([madctl]))

        # 16-bit RGB565
        self._write_cmd(0x3A)
        self._write_data(bytearray([0x05]))

        self._write_cmd(0x29)  # Display ON
        time.sleep_ms(50)
        self.fb.fill(0x0000)
        self.show()

    def show(self):
        self._set_window(0, 0, self.width - 1, self.height - 1)
        self.cs(0)
        self.dc(1)
        self.spi.write(self.buffer)
        self.cs(1)

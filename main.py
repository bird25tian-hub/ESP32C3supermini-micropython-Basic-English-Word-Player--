import os
import time
from machine import Pin, SPI, I2S
import sdcard
from st7735 import ST7735

from mod_enhancements import (
    resolve_category_title,
    load_single_category_words,
    load_progress,
    save_progress,
    render_enhanced_view,
    find_wav_data_offset,
)

# ================= 1. 硬件初始化 =================
tft_cs = Pin(10, Pin.OUT, value=1)
sd_cs = Pin(7, Pin.OUT, value=1)
time.sleep_ms(30)

spi = SPI(
    1,
    baudrate=1000000,
    polarity=0,
    phase=0,
    sck=Pin(4),
    mosi=Pin(6),
    miso=Pin(5),
)


def _sd_select():
    tft_cs.value(1)
    sd_cs.value(0)


def _sd_deselect():
    sd_cs.value(1)
    tft_cs.value(1)


def _is_dir(path):
    _sd_select()
    try:
        return bool(os.stat(path)[0] & 0x4000)
    except OSError:
        return False
    finally:
        _sd_deselect()


def mount_sd_direct():
    try:
        os.umount("/sd")
    except Exception:
        pass

    sd = sdcard.SDCard(spi, sd_cs, baudrate=1000000)
    os.mount(sd, "/sd")
    print("已挂载 SD 卡到 /sd")

    spi.init(baudrate=2000000, polarity=0, phase=0, sck=Pin(4), mosi=Pin(6), miso=Pin(5))
    _sd_deselect()

    if _is_dir("/sd/dict"):
        print("使用词库目录: /sd/dict")
        return "/sd/dict"

    print("SD 卡已挂载但未找到 /sd/dict，回退到 /dict")
    return "/dict"


BASE_DIR = mount_sd_direct()

EXPECTED_FOLDERS = [
    "01_operations",
    "02_general",
    "03_picturable",
    "04_qualities",
    "05_opposites",
    "06_sentence",
]

CATEGORY_DISPLAY_MAP = {
    "01_operations": "OPERATORS 00",
    "02_general": "GENERAL 00",
    "03_picturable": "PICTYRABLE 00",
    "04_qualities": "QUALITIES 00",
    "05_opposites": "OPPOSITES 00",
    "06_sentence": "SENTENCES 00",
}


def discover_categories():
    cats = []
    seen = set()

    _sd_select()
    try:
        existing = set(os.listdir(BASE_DIR))
    except OSError:
        return cats
    finally:
        _sd_deselect()

    for folder in EXPECTED_FOLDERS:
        if folder in existing and folder not in seen and _is_dir(f"{BASE_DIR}/{folder}"):
            title = resolve_category_title(folder, CATEGORY_DISPLAY_MAP)
            cats.append((title, folder))
            seen.add(folder)

    for folder in sorted(existing):
        if folder not in seen and _is_dir(f"{BASE_DIR}/{folder}"):
            title = resolve_category_title(folder, CATEGORY_DISPLAY_MAP)
            cats.append((title, folder))
            seen.add(folder)

    return cats


def _load_words_safe(base_dir, folder):
    _sd_select()
    try:
        words = load_single_category_words(base_dir, folder)
        # 若首次读到空列表，短停后重试一次，避免总线切换偶发失败
        if not words:
            time.sleep_ms(15)
            _sd_select()
            words = load_single_category_words(base_dir, folder)
        return words
    finally:
        _sd_deselect()


CATEGORIES = discover_categories()
cat_idx, init_pos = load_progress(len(CATEGORIES))
current_words = (
    _load_words_safe(BASE_DIR, CATEGORIES[cat_idx][1]) if CATEGORIES else []
)
current_pos = (init_pos % len(current_words)) if current_words else 0

tft = ST7735(
    spi=spi,
    dc=Pin(3),
    rst=Pin(20),
    cs=tft_cs,
    width=128,
    height=160,
    x_offset=2,
    y_offset=1,
)
_sd_deselect()

audio_out = I2S(
    0,
    sck=Pin(1),
    ws=Pin(0),
    sd=Pin(2),
    mode=I2S.TX,
    bits=16,
    format=I2S.MONO,
    rate=16000,
    ibuf=8192,
)

btn_cat = Pin(21, Pin.IN, Pin.PULL_UP)
btn_word = Pin(8, Pin.IN, Pin.PULL_UP)


class DirectTwoKeyController:
    """按下计时，松开后根据真实时长判断短按/长按"""
    def __init__(self, pin_cat, pin_word, debounce_ms=25, hold_ms=450):
        self.pin_cat = pin_cat
        self.pin_word = pin_word
        self.debounce_ms = debounce_ms
        self.hold_ms = hold_ms
        self.last_event_ms = 0

    def _down(self):
        return (self.pin_cat.value() == 0, self.pin_word.value() == 0)

    def poll(self):
        now = time.ticks_ms()
        if time.ticks_diff(now, self.last_event_ms) < self.debounce_ms:
            return None

        c_down, w_down = self._down()
        if not c_down and not w_down:
            return None

        time.sleep_ms(self.debounce_ms)
        c_down, w_down = self._down()
        if not c_down and not w_down:
            return None

        is_cat = c_down and not w_down
        is_word = w_down and not c_down
        if not (is_cat or is_word):
            while any(self._down()):
                time.sleep_ms(15)
            self.last_event_ms = time.ticks_ms()
            return None

        press_start = time.ticks_ms()
        timeout = press_start + 5000
        while any(self._down()):
            if time.ticks_ms() > timeout:
                break
            time.sleep_ms(8)

        duration = time.ticks_diff(time.ticks_ms(), press_start)
        self.last_event_ms = time.ticks_ms()

        if duration < self.debounce_ms:
            return None

        if is_cat:
            return "PREV_CAT" if duration >= self.hold_ms else "NEXT_CAT"
        else:
            return "REPLAY" if duration >= self.hold_ms else "NEXT_WORD"


key_ctrl = DirectTwoKeyController(btn_cat, btn_word, debounce_ms=25, hold_ms=450)


def file_exists(path):
    for attempt in range(2):
        _sd_select()
        try:
            os.stat(path)
            return True
        except OSError:
            if attempt == 0:
                time.sleep_ms(15)
        finally:
            _sd_deselect()
    return False


def get_wav_path(folder, idx):
    return f"{BASE_DIR}/{folder}/{idx + 1:04d}.wav"


def switch_to_category(new_cat_idx, reset_to_first=True):
    global cat_idx, current_words, current_pos
    if not CATEGORIES:
        return
    cat_idx = new_cat_idx % len(CATEGORIES)
    _, folder = CATEGORIES[cat_idx]
    current_words = _load_words_safe(BASE_DIR, folder)
    current_pos = (
        0 if reset_to_first or not current_words else (current_pos % len(current_words))
    )
    save_progress(cat_idx, current_pos)


def _play_wav_simple(wav_path):
    buf = bytearray(2048)
    mv = memoryview(buf)

    spi.init(baudrate=1000000, polarity=0, phase=0, sck=Pin(4), mosi=Pin(6), miso=Pin(5))
    _sd_select()
    try:
        with open(wav_path, "rb") as f:
            offset = find_wav_data_offset(f)
            f.seek(offset)
            while True:
                try:
                    n = f.readinto(mv)
                except OSError:
                    time.sleep_ms(15)
                    _sd_select()
                    n = f.readinto(mv)
                if not n:
                    break
                audio_out.write(mv[:n])
    except Exception as e:
        print("WAV play err:", e)
    finally:
        _sd_deselect()
        spi.init(baudrate=2000000, polarity=0, phase=0, sck=Pin(4), mosi=Pin(6), miso=Pin(5))


def show_and_speak(status_when_playing="SPEAK"):
    if not CATEGORIES or not current_words:
        render_enhanced_view(
            tft, CATEGORIES, cat_idx, current_words, 0, status="EMPTY", has_wav=False
        )
        return

    _, folder = CATEGORIES[cat_idx]
    idx = current_pos % len(current_words)
    wav_path = get_wav_path(folder, idx)
    has_wav = file_exists(wav_path)

    render_enhanced_view(
        tft,
        CATEGORIES,
        cat_idx,
        current_words,
        idx,
        status=status_when_playing if has_wav else "READY",
        has_wav=has_wav,
    )
    time.sleep_ms(30)

    if not has_wav:
        return

    _play_wav_simple(wav_path)

    render_enhanced_view(
        tft,
        CATEGORIES,
        cat_idx,
        current_words,
        idx,
        status="READY",
        has_wav=True,
    )


def run():
    global cat_idx, current_words, current_pos
    if not CATEGORIES:
        CATEGORIES[:] = discover_categories()
    if CATEGORIES and not current_words:
        current_words = _load_words_safe(BASE_DIR, CATEGORIES[cat_idx][1])

    show_and_speak("SPEAK")

    while True:
        key = key_ctrl.poll()
        if key is None:
            time.sleep_ms(12)
            continue

        if not CATEGORIES:
            time.sleep_ms(50)
            continue

        if key == "NEXT_CAT":
            switch_to_category(cat_idx + 1, reset_to_first=True)
            show_and_speak("SPEAK")
        elif key == "PREV_CAT":
            switch_to_category(cat_idx - 1, reset_to_first=True)
            show_and_speak("SPEAK")
        elif key == "NEXT_WORD":
            if current_words:
                current_pos = (current_pos + 1) % len(current_words)
                save_progress(cat_idx, current_pos)
            show_and_speak("SPEAK")
        elif key == "REPLAY":
            show_and_speak("REPLAY")

        time.sleep_ms(20)

if __name__ == "__main__":
    while True:
        try:
            run()
        except KeyboardInterrupt:
            break
        except Exception as e:
            print("run err:", e)
            time.sleep_ms(200)


# =====================================================================
# [增强模块 - mod_enhancements.py]
#   - 分类标题规范化与高亮分类横幅显示（适配 128x160 屏幕）
#   - 按需加载当前分类词表 + gc.collect() 回收内存
#   - 切换分类时自动保存/恢复学习进度
#   - 英文按空格智能折行显示
#   - 动态定位 WAV 'data' 块并支持按键打断播放
# =====================================================================

import gc
import os

PROGRESS_FILE = "/sd/dict/progress.cfg"

# 默认分类显示映射（文件夹名 -> 128px 屏宽适用的短标题）
DEFAULT_CATEGORY_TITLES =  {
    "01_operations": "OPERATORS 00",
    "02_general": "GENERAL 00",
    "03_picturable": "PICTYRABLE 00",
    "04_qualities": "QUALITIES 00",
    "05_opposites": "OPPOSITES 00",
    "06_sentence": "SENTENCES 00",
}


def resolve_category_title(folder_name, custom_map=None):
    """根据文件夹名生成适合 128px 宽屏幕显示的分类标题"""
    if custom_map and folder_name in custom_map:
        raw = custom_map[folder_name]
    elif folder_name in DEFAULT_CATEGORY_TITLES:
        raw = DEFAULT_CATEGORY_TITLES[folder_name]
    else:
        # 去掉前导数字前缀如 "06_"，把下划线转为空格并转大写
        parts = folder_name.split("_", 1)
        clean = parts[1] if (len(parts) == 2 and parts[0].isdigit()) else folder_name
        raw = clean.replace("_", " ").upper()

    return raw.strip()[:14]


def load_single_category_words(base_dir, folder):
    gc.collect()
    list_path = f"{base_dir}/{folder}/list.txt"
    try:
        with open(list_path, "r", encoding="utf-8") as f:
            words = [line.strip() for line in f.readlines() if line.strip()]
    except OSError:
        words = []
    gc.collect()
    return words


def load_progress(cat_count):
    saved_cat = 0
    saved_pos = 0
    if cat_count <= 0:
        return 0, 0
    try:
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            parts = f.read().strip().split(",")
            if len(parts) >= 2:
                saved_cat = int(parts[0]) % cat_count
                saved_pos = max(0, int(parts[1]))
    except (OSError, ValueError):
        pass
    return saved_cat, saved_pos


def save_progress(cat_idx, pos):
    try:
        with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
            f.write(f"{cat_idx},{pos}\n")
    except OSError:
        pass


def smart_wrap_text(text, max_chars=15, max_rows=6):
    words = text.split(" ")
    lines = []
    current = ""

    for w in words:
        if not w:
            continue
        while len(w) > max_chars:
            if current:
                lines.append(current)
                current = ""
                if len(lines) >= max_rows:
                    return lines
            lines.append(w[:max_chars])
            w = w[max_chars:]
            if len(lines) >= max_rows:
                return lines

        candidate = w if not current else f"{current} {w}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            lines.append(current)
            if len(lines) >= max_rows:
                return lines
            current = w

    if current and len(lines) < max_rows:
        lines.append(current)

    return lines


def render_enhanced_view(
    tft,
    categories,
    cat_idx,
    words,
    pos_idx,
    status="READY",
    has_wav=False,
):
    tft.fb.fill(0x0000)

    if not categories:
        tft.fb.fill_rect(0, 0, 128, 16, 0x8000)
        tft.fb.text("NO /SD/DICT", 4, 4, 0xFFFF)
        tft.fb.text("Check SD & dict", 4, 32, 0xFFE0)
        tft.fb.text("folders.", 4, 46, 0xFFFF)
        tft.show()
        return

    cat_title, _ = categories[cat_idx]
    total = len(words)

    # 顶部高亮分类横幅（深蓝底 + 青/白字 + 分类计数）
    tft.fb.fill_rect(0, 0, 128, 16, 0x0015)
    tft.fb.text(f"{cat_idx + 1}/{len(categories)} {cat_title}"[:16], 3, 4, 0x07FF)

    if total == 0:
        tft.fb.text("list.txt empty", 4, 30, 0xF800)
        tft.fb.text("Add lines first", 4, 46, 0xFFFF)
    else:
        idx = pos_idx % total
        text = words[idx]
        st_color = 0x07E0 if status == "SPEAK" else (0x07FF if status == "REPLAY" else 0xFFE0)

        # 状态与词条序号栏
        tft.fb.text(f"{idx + 1}/{total} {status}"[:12], 4, 20, st_color)
        tft.fb.text("WAV" if has_wav else "NO-WAV", 88, 20, 0x07E0 if has_wav else 0xF800)
        tft.fb.hline(0, 31, 128, 0x4208)

        # 中部词条区（智能折行）
        y = 37
        rows = smart_wrap_text(text, max_chars=15, max_rows=6)
        for i, row in enumerate(rows):
            color = 0xFFE0 if i == 0 else 0xFFFF
            tft.fb.text(row, 4, y, color)
            y += 14

    # 底部操作提示栏
    tft.fb.hline(0, 130, 128, 0x4208)
    tft.fb.text("A:Cat+ (Hold-)", 4, 136, 0x8410)
    tft.fb.text("B:Next (Hold=Re)", 4, 147, 0x8410)
    tft.show()


def find_wav_data_offset(f):
    f.seek(0)
    header = f.read(12)
    if len(header) < 12 or header[0:4] != b"RIFF" or header[8:12] != b"WAVE":
        return 44

    while True:
        chunk_hdr = f.read(8)
        if len(chunk_hdr) < 8:
            return 44
        chunk_id = chunk_hdr[0:4]
        chunk_size = int.from_bytes(chunk_hdr[4:8], "little")
        if chunk_id == b"data":
            return f.tell()
        skip = chunk_size + (chunk_size & 1)
        try:
            f.seek(skip, 1)
        except OSError:
            return 44


def play_wav_enhanced(audio_out, wav_path, key_ctrl, on_interrupt=None):
    try:
        os.stat(wav_path)
    except OSError:
        return None

    buf = bytearray(2048)
    mv = memoryview(buf)

    try:
        with open(wav_path, "rb") as f:
            data_offset = find_wav_data_offset(f)
            f.seek(data_offset)

            while True:
                k = key_ctrl.poll()
                if k is not None:
                    if callable(on_interrupt):
                        on_interrupt(k)
                    return k

                n = f.readinto(mv)
                if not n:
                    break
                audio_out.write(mv[:n])
    except OSError:
        pass

    return None

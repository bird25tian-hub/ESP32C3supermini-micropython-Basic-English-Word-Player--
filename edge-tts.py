import asyncio
import shutil
import subprocess
import tempfile
from pathlib import Path
import edge_tts

# ================= 固定针对 E:\dict\02_general_nouns =================
TARGET_DIR = Path(r"E:\dict\06_sentence")
LIST_FILE = TARGET_DIR / "list.txt"
VOICE = "en-US-JennyNeural"     # 可换 "en-US-GuyNeural" 或 "en-GB-SoniaNeural"
RATE = "+0%"                    # 如需慢一点可改 "-10%"
OVERWRITE = True                # True: 覆盖重生成；False: 跳过已存在文件
RETRIES = 3                     # 单条合成失败时的最大重试次数
# =================================================================


async def synth_mp3_with_retry(text: str, mp3_path: Path, retries: int = 3):
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            comm = edge_tts.Communicate(text=text, voice=VOICE, rate=RATE)
            await comm.save(str(mp3_path))
            if mp3_path.exists() and mp3_path.stat().st_size > 0:
                return
            raise RuntimeError("生成的临时 MP3 为空")
        except Exception as e:
            last_err = e
            if attempt < retries:
                await asyncio.sleep(0.5 * attempt)
    raise RuntimeError(f"重试 {retries} 次后仍失败: {last_err}")


def to_mono_16k_wav(src_mp3: Path, dst_wav: Path):
    # 去掉 afade，仅做标准 16000Hz / 16-bit / 单声道 PCM WAV 转换
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(src_mp3),
        "-ar",
        "16000",
        "-ac",
        "1",
        "-c:a",
        "pcm_s16le",
        str(dst_wav),
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.decode("utf-8", errors="ignore").strip())


async def main():
    if not shutil.which("ffmpeg"):
        print("[错误] 找不到 ffmpeg，请先安装并配置到系统 PATH。")
        return

    if not LIST_FILE.exists():
        print(f"[错误] 未找到文件: {LIST_FILE}")
        return

    with open(LIST_FILE, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f.readlines() if line.strip()]

    print(f"读取到 {len(lines)} 条词条（OVERWRITE={OVERWRITE}）")
    tmp_dir = Path(tempfile.mkdtemp(prefix="op01_"))

    ok, skip, err = 0, 0, 0
    try:
        for idx, word in enumerate(lines, start=1):
            out_wav = TARGET_DIR / f"{idx:04d}.wav"
            if out_wav.exists() and not OVERWRITE:
                skip += 1
                continue

            tmp_mp3 = tmp_dir / f"{idx:04d}.mp3"
            try:
                await synth_mp3_with_retry(word, tmp_mp3, retries=RETRIES)
                to_mono_16k_wav(tmp_mp3, out_wav)
                ok += 1
                print(f"[{idx:02d}/{len(lines):02d}] 生成 {out_wav.name} <- {word}")
            except Exception as e:
                err += 1
                print(f"[{idx:02d}/{len(lines):02d}] 失败 ({word}): {e}")
            finally:
                if tmp_mp3.exists():
                    try:
                        tmp_mp3.unlink()
                    except OSError:
                        pass
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    print(f"\n处理完成：新增/覆盖 {ok} 个，跳过 {skip} 个，失败 {err} 个。")
    print(f"文件位置：{TARGET_DIR}")


if __name__ == "__main__":
    asyncio.run(main())

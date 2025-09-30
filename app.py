import io
import os
import time
import glob
import uuid
import tempfile
from concurrent.futures import ThreadPoolExecutor, Future

import streamlit as st
from streamlit.runtime.scriptrunner import get_script_run_ctx
import whisper
import ffmpeg  # 需已安裝 ffmpeg/ffprobe

# ==============================
# 自動關閉（最佳版）：最後一個分頁關閉 → 直接結束程式（CMD 也會關）
# ==============================
@st.cache_resource(show_spinner=False)
def _active_sessions():
    # 這是跨分頁共享的集合（process 內共用）
    return set()

def _register_session():
    ctx = get_script_run_ctx()
    if ctx is None:
        return
    sid = ctx.session_id
    sessions = _active_sessions()
    sessions.add(sid)

    # 當這個分頁的 Script 結束時（分頁關、重整、連線中斷）會呼叫
    def _on_exit():
        sessions.discard(sid)
        if not sessions:  # 沒有任何分頁存活 → 關閉整個伺服器（CMD 同步關）
            os._exit(0)

    # 在 1.50 可用；若未來版本移除，try/except 保險
    try:
        ctx.on_script_exit(_on_exit)
    except Exception:
        pass

# 註冊目前這個分頁
_register_session()

# ==============================
# 你的原本 App（UI/轉錄）
# ==============================

st.set_page_config(page_title="Whisper 逐字稿小工具", layout="centered")
st.title("🎧 Whisper 逐字稿小工具（連續進度＋ETA）")
st.caption("上傳 MP3 / WAV / M4A 等音訊 → 使用 OpenAI Whisper 轉逐字稿（離線，不上傳雲端）。")

# === Sidebar ===
with st.sidebar:
    st.header("選項")
    model_size = st.selectbox(
        "模型大小（越大越準確、越慢）",
        options=["tiny", "base", "small", "medium", "large"],
        index=2
    )
    language = st.selectbox(
        "語言",
        options=["auto", "zh", "en", "ja", "ko"],
        index=1
    )
    compute_type = st.selectbox(
        "CPU/GPU 精度（影響速度）",
        options=["float32", "float16", "int8"],
        index=0
    )
    temperature = st.slider("Temperature（隨機性，越低越保守）", 0.0, 1.0, 0.0, 0.1)
    word_timestamps = st.checkbox("輸出逐字時間戳（可能較慢）", value=False)
    st.markdown("---")
    chunk_seconds = st.slider("分段長度（秒）", 20, 120, 60, 10,
                              help="切小段可顯示持續進度與 ETA；60 秒較穩定。")

    st.markdown("---")
    # 保留手動關閉按鈕做為保險（立刻結束）
    if st.button("❌ 關閉伺服器（結束並關閉視窗）", use_container_width=True):
        st.warning("伺服器即將關閉…")
        time.sleep(0.2)
        os._exit(0)

    st.caption("提示：需先安裝 `ffmpeg`（含 `ffprobe`）。")

@st.cache_resource(show_spinner=False)
def load_model(size: str):
    return whisper.load_model(size)

def format_timestamp(seconds: float):
    seconds = max(0.0, float(seconds))
    m, s = divmod(seconds, 60)
    h, m = divmod(int(m), 60)
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace('.', ',')

def to_srt(segments):
    lines = []
    for i, seg in enumerate(segments, start=1):
        start = format_timestamp(seg["start"])
        end = format_timestamp(seg["end"])
        text = seg["text"].strip()
        lines.append(f"{i}\n{start} --> {end}\n{text}\n")
    return "\n".join(lines)

def to_vtt(segments):
    lines = ["WEBVTT\n"]
    for seg in segments:
        start = format_timestamp(seg["start"])
        end = format_timestamp(seg["end"])
        text = seg["text"].strip()
        lines.append(f"{start} --> {end}\n{text}\n")
    return "\n".join(lines)

def get_audio_duration_sec(path: str) -> float | None:
    try:
        probe = ffmpeg.probe(path)
        for stream in probe.get("streams", []):
            if stream.get("codec_type") == "audio":
                dur = stream.get("duration")
                if dur is not None:
                    return float(dur)
        if "format" in probe and "duration" in probe["format"]:
            return float(probe["format"]["duration"])
    except Exception:
        pass
    return None

def split_audio_to_wav_chunks(src_path: str, out_dir: str, chunk_sec: int) -> list[str]:
    pattern = os.path.join(out_dir, "chunk_%05d.wav")
    (
        ffmpeg
        .input(src_path)
        .output(
            pattern,
            f="segment",
            segment_time=chunk_sec,
            ac=1, ar=16000,
        )
        .overwrite_output()
        .run(quiet=True)
    )
    files = sorted(glob.glob(os.path.join(out_dir, "chunk_*.wav")))
    return files

def transcribe_chunk(model, wav_path, lang, temperature, word_ts):
    """在背景執行緒跑 transcribe，回傳 (result_dict, wall_time_sec, audio_dur_sec)."""
    t0 = time.monotonic()
    res = model.transcribe(
        wav_path,
        language=(None if lang == "auto" else lang),
        temperature=temperature,
        word_timestamps=word_ts
    )
    wall = time.monotonic() - t0
    aud_dur = get_audio_duration_sec(wav_path) or 0.0
    return res, wall, aud_dur

uploaded = st.file_uploader("選擇音訊檔案（mp3/wav/m4a）", type=["mp3", "wav", "m4a", "mp4", "aac", "flac"])

if uploaded is not None:
    st.audio(uploaded, format="audio/mp3")
    if st.button("開始轉逐字稿", type="primary"):
        with st.spinner("載入模型中…"):
            model = load_model(model_size)

        # 暫存原始音檔
        with tempfile.NamedTemporaryFile(delete=False, suffix=f"_{uploaded.name}") as tmp:
            tmp.write(uploaded.read())
            tmp_path = tmp.name

        st.info("正在轉換…（本版採用分段轉寫，支援連續進度條與 ETA）")
        prog = st.progress(0.0, text="準備中…")
        eta_box = st.empty()
        live_line = st.empty()  # 即時小字串（可顯示「正在處理第 N 段…」）

        try:
            with tempfile.TemporaryDirectory() as tdir:
                total_dur = get_audio_duration_sec(tmp_path) or 0.0
                chunks = split_audio_to_wav_chunks(tmp_path, tdir, chunk_seconds)
                if not chunks:
                    st.error("切段失敗，請確認 ffmpeg 是否安裝正確。")
                    raise RuntimeError("No chunks produced")

                total_chunks = len(chunks)
                processed_text = []
                all_segments = []
                offset = 0.0

                # 速度估計（移動平均）
                sec_per_audio_sec = 1.5  # 初始猜測（CPU 約 1.0~2.5）
                alpha = 0.25

                start_all = time.monotonic()
                done_chunks = 0

                for idx, wav_path in enumerate(chunks, start=1):
                    # 背景轉檔
                    with ThreadPoolExecutor(max_workers=1) as ex:
                        fut: Future = ex.submit(transcribe_chunk, model, wav_path, language, temperature, word_timestamps)

                        # 本段估計
                        this_aud = get_audio_duration_sec(wav_path) or float(chunk_seconds)
                        est_this_wall = max(0.5, this_aud * sec_per_audio_sec)
                        t0 = time.monotonic()

                        # fut 完成前，每 0.2 秒持續更新
                        while not fut.done():
                            elapsed = time.monotonic() - t0
                            frac_this = max(0.0, min(1.0, elapsed / est_this_wall))
                            overall_frac = (done_chunks + frac_this) / total_chunks
                            prog.progress(overall_frac, text=f"進度：{int(overall_frac*100)}%")

                            elapsed_all = time.monotonic() - start_all
                            remaining_audio = max(0.0, total_dur - (offset + min(this_aud, this_aud * frac_this)))
                            eta_sec = remaining_audio * sec_per_audio_sec
                            eta_box.write(
                                f"⏳ 預估剩餘：{int(eta_sec // 60)} 分 {int(eta_sec % 60)} 秒　｜　"
                                f"⏱ 已用時：{int(elapsed_all // 60)} 分 {int(elapsed_all % 60)} 秒　｜　"
                                f"🧩 正在處理第 {idx}/{total_chunks} 段"
                            )
                            live_line.write("")
                            time.sleep(0.2)

                        # 這段完成 → 取結果、對齊進度
                        (part, wall, aud_dur) = fut.result()
                        done_chunks += 1
                        overall_frac = done_chunks / total_chunks
                        prog.progress(overall_frac, text=f"進度：{int(overall_frac*100)}%")

                        # 速度估計更新
                        if aud_dur > 0:
                            current_ratio = wall / aud_dur
                            sec_per_audio_sec = (1 - alpha) * sec_per_audio_sec + alpha * current_ratio

                        # 累計文本與修正時間戳
                        txt = part.get("text", "").strip()
                        if txt:
                            processed_text.append(txt)
                        segs = part.get("segments", []) or []
                        for s in segs:
                            all_segments.append({
                                "start": s["start"] + offset,
                                "end": s["end"] + offset,
                                "text": s["text"]
                            })
                        offset += float(aud_dur) if aud_dur else float(chunk_seconds)

                # 完成
                full_text = "\n".join(processed_text).strip()
                prog.progress(1.0, text="完成！")
                elapsed_all = time.monotonic() - start_all
                eta_box.write(f"✅ 全部完成！總耗時：{int(elapsed_all // 60)} 分 {int(elapsed_all % 60)} 秒")

                st.success("完成！下方為逐字稿：")
                st.text_area("逐字稿（可複製）", value=full_text, height=300)

                srt_str = to_srt(all_segments)
                vtt_str = to_vtt(all_segments)
                c1, c2, c3 = st.columns(3)
                c1.download_button("下載 .txt", full_text.encode("utf-8"), file_name="transcript.txt", mime="text/plain")
                c2.download_button("下載 .srt", srt_str.encode("utf-8"), file_name="transcript.srt", mime="text/plain")
                c3.download_button("下載 .vtt", vtt_str.encode("utf-8"), file_name="transcript.vtt", mime="text/vtt")

                with st.expander("查看分段（含時間戳）"):
                    for i, seg in enumerate(all_segments, start=1):
                        st.write(f"**#{i}** [{format_timestamp(seg['start'])} → {format_timestamp(seg['end'])}]")
                        st.write(seg["text"].strip())
                        st.write("---")

        except Exception as e:
            st.error(f"轉換失敗：{e}")
        finally:
            try:
                os.remove(tmp_path)
            except Exception:
                pass
else:
    st.info("請上傳音訊檔開始。")

st.markdown("---")
st.caption("⚠️ 關掉最後一個瀏覽器分頁將自動關閉伺服器（與 CMD 視窗）。")

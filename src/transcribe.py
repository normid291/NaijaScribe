"""
Tok234 transcription wrapper for NaijaScribe.

Rather than hand-rolling the sherpa-onnx setup, this wraps the *vendored
reference classes* from Tala Labs (see src/tok234_live.py):

    Tok234MiniLive(model_dir)  -> streaming, 141 MB, on-device
    Tok234Live(model_dir)      -> sliding-window, 8-bit ONNX, more accurate

Both take 16 kHz mono float32 audio and handle the model's quirks for us:
  * drop the leading language tag (<|yo|>, <|pd|>, ...)
  * map the stand-in digits (ب -> 6, к -> 8)
  * Mini: 160 ms leading / 1.5 s trailing silence

    transcribe("clip.wav", size="mini")   -> (text, guessed_language)
    transcribe("clip.wav", size="mini", mock=True)  -> canned text

If the model files are missing the error is explicit, so you can fall back to
`--mock` instead of failing on stage.
"""

from __future__ import annotations

import math
import subprocess
import tempfile
import threading
from pathlib import Path

from . import config
from .tok234_live import DIGITS, LANG, Tok234Live, Tok234MiniLive


# ---------------------------------------------------------------------------
# audio loading
# ---------------------------------------------------------------------------
def _ffmpeg_decode(p: Path):
    """Decode any audio/video file to float32 mono 16 kHz WAV via ffmpeg."""
    import soundfile as sf

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name
    try:
        proc = subprocess.run(
            ["ffmpeg", "-y", "-i", str(p), "-ac", "1", "-ar", "16000", tmp_path],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            lines = [ln.strip() for ln in (proc.stderr or "").splitlines() if ln.strip()]
            detail = lines[-1] if lines else f"exit status {proc.returncode}"
            raise ValueError(f"ffmpeg could not decode {p.name}: {detail}")
        try:
            audio, sr = sf.read(tmp_path, dtype="float32", always_2d=True)
        except Exception as e:
            raise ValueError(f"audio file {p.name} could not be decoded: {e}") from e
        return audio.mean(axis=1), sr
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def _load_audio_16k_mono(path: str):
    """Return float32 mono audio at 16 kHz. Uses soundfile for standard
    wav/flac and ffmpeg for everything else — or as a fallback when soundfile
    can't read the file (e.g. FLAC with an unknown-length header)."""
    import numpy as np
    import soundfile as sf

    p = Path(path)
    audio = sr = None
    if p.suffix.lower() in {".wav", ".flac"}:
        try:
            audio, sr = sf.read(str(p), dtype="float32", always_2d=True)
            audio = audio.mean(axis=1)
        except Exception:
            audio = sr = None
    if audio is None:
        audio, sr = _ffmpeg_decode(p)

    if sr != config.SAMPLE_RATE:
        target = config.SAMPLE_RATE
        idx = np.linspace(0, len(audio) - 1, int(len(audio) * target / sr))
        audio = np.interp(idx, np.arange(len(audio)), audio).astype("float32")
    return audio.astype("float32")


def _check_model_dir(model_dir: Path) -> None:
    needed = ["encoder.onnx", "decoder.onnx", "joiner.onnx", "tokens.txt"]
    missing = [n for n in needed if not (model_dir / n).exists()]
    if missing:
        raise FileNotFoundError(
            f"Tok234 files missing in {model_dir}: {missing}\n"
            "Run:  bash scripts/fetch_models.sh   (or use --mock)"
        )


# --- cached recognizers (loaded once per process) -------------------------
_REC_CACHE: dict = {}
# One decode at a time: the Flask dev server handles requests in threads, and a
# cached recognizer is shared across them. Decoding is fast (~2 s), so queueing
# is cheap and avoids any thread-safety surprises.
_DECODE_LOCK = threading.Lock()


def _mini_instance(model_dir: Path, num_threads: int) -> Tok234MiniLive:
    """Fresh Tok234MiniLive stream, reusing a cached recognizer (avoids ~7.5 s
    model load on every request)."""
    import numpy as np

    key = ("mini", str(model_dir), num_threads)
    rec = _REC_CACHE.get(key)
    if rec is None:
        rec = Tok234MiniLive(str(model_dir), num_threads=num_threads).rec
        _REC_CACHE[key] = rec
    t = object.__new__(Tok234MiniLive)
    t.rec = rec
    t.stream = rec.create_stream()
    t.language = None
    t.accept(np.zeros(int(0.16 * config.SAMPLE_RATE), np.float32))
    return t


def _large_instance(model_dir: Path, num_threads: int, beam: int) -> Tok234Live:
    """Fresh Tok234Live stream, reusing a cached recognizer."""
    key = ("large", str(model_dir), num_threads, beam)
    rec = _REC_CACHE.get(key)
    if rec is None:
        rec = Tok234Live(str(model_dir), num_threads=num_threads, beam=beam).rec
        _REC_CACHE[key] = rec
    t = object.__new__(Tok234Live)
    t.rec = rec
    # Match Tok234Live.__init__ defaults (chunk_s=4.0, left_s=2.0, right_s=1.0).
    t.chunk, t.left, t.right = (
        math.ceil(round(s * config.SAMPLE_RATE / t.HOP, 6))
        for s in (4.0, 2.0, 1.0)
    )
    t.done = []
    t.language = None
    t._new_phrase()
    return t


# ---------------------------------------------------------------------------
# public API
# ---------------------------------------------------------------------------
def transcribe(path: str, size: str = "mini", mock: bool = False) -> tuple[str, str | None]:
    """Transcribe an audio/video file with Tok234.

    Returns (text, guessed_language_code). Language is the model's hint, e.g.
    'yo', 'ha', 'ig', 'pd', 'en'.
    """
    if mock:
        return _mock_transcript(path), "pd"

    model_dir = config.MINI_DIR if size == "mini" else config.LARGE_ONNX_DIR
    _check_model_dir(model_dir)

    samples = _load_audio_16k_mono(path)
    step = config.SAMPLE_RATE // 10  # feed in 100 ms pieces, like a microphone

    if size not in ("mini", "large"):
        raise ValueError(f"unknown size {size!r} (use 'mini' or 'large')")

    with _DECODE_LOCK:
        if size == "mini":
            t = _mini_instance(model_dir, config.MINI_THREADS)
        else:
            t = _large_instance(model_dir, config.LARGE_THREADS, config.LARGE_BEAM)

        for i in range(0, len(samples), step):
            t.accept(samples[i:i + step])
        text = t.finish()
        lang = t.language
    return text, lang


def transcribe_timed(path: str) -> dict:
    """Transcribe with segment-level timestamps using the Large recognizer.

    Tok234 Mini is a streaming model whose sherpa-onnx result is only a string
    (no timestamps). Tok234 Large is an offline transducer whose result carries
    per-token ``tokens`` and ``timestamps``; we reuse the cached recognizer and
    turn those into word/segment timings.

    Returns {"language": str|None, "duration": float, "segments": [
        {"start": float, "end": float, "text": str}, ...
    ]}.
    """
    model_dir = config.LARGE_ONNX_DIR
    _check_model_dir(model_dir)
    samples = _load_audio_16k_mono(path)
    duration = len(samples) / config.SAMPLE_RATE
    if len(samples) == 0:
        return {"language": None, "duration": 0.0, "segments": []}

    key = ("large", str(model_dir), config.LARGE_THREADS, config.LARGE_BEAM)
    with _DECODE_LOCK:
        rec = _REC_CACHE.get(key)
        if rec is None:
            rec = Tok234Live(
                str(model_dir),
                num_threads=config.LARGE_THREADS,
                beam=config.LARGE_BEAM,
            ).rec
            _REC_CACHE[key] = rec
        st = rec.create_stream()
        st.accept_waveform(config.SAMPLE_RATE, samples)
        rec.decode_stream(st)
        result = st.result

    tokens = list(result.tokens or [])
    stamps = list(result.timestamps or [])
    lang = None
    words: list[dict] = []
    pending_space = False
    for tok, ts in zip(tokens, stamps):
        m = LANG.fullmatch(tok.strip())
        if m:
            lang = lang or m.group(1)
            continue
        if not tok.strip():
            # A bare space token separates two words in this tokenizer.
            pending_space = True
            continue
        start = float(ts)
        piece = tok.replace("▁", " ").strip()
        if not piece:
            pending_space = True
            continue
        if pending_space or tok.startswith((" ", "▁")) or not words:
            words.append({"start": start, "last_token": start, "text": piece})
        else:
            words[-1]["text"] += piece
            words[-1]["last_token"] = start
        pending_space = False

    if not words:
        return {"language": lang, "duration": duration, "segments": []}

    segments: list[dict] = []
    cur: list[dict] = []

    def flush(seg_end: float | None = None):
        if not cur:
            return
        start = cur[0]["start"]
        end = seg_end if seg_end is not None else cur[-1]["last_token"] + 0.45
        end = min(duration, max(end, start + 0.25))
        text = " ".join(w["text"] for w in cur).translate(DIGITS)
        segments.append({
            "start": round(start, 3),
            "end": round(end, 3),
            "text": " ".join(text.split()),
        })

    for w in words:
        if cur:
            # Gap between the last token onset of the previous word and the
            # next word's onset. A much larger gap than normal speech tokens
            # (~0.2-1.1 s here with word-level tokens) signals a pause.
            gap = w["start"] - cur[-1]["last_token"]
            span = w["start"] - cur[0]["start"]
            if gap >= 1.6 or span >= 12.0 or len(cur) >= 40:
                flush(seg_end=w["start"])
                cur = []
        cur.append(w)
    flush(seg_end=duration)
    return {"language": lang, "duration": round(duration, 3), "segments": segments}


def _mock_transcript(path: str) -> str:
    """Offline safety net: read a pre-written transcript beside the audio
    (clip.wav -> clip.txt), else a generic sample."""
    side = Path(path).with_suffix(".txt")
    if side.exists():
        return side.read_text(encoding="utf-8").strip()
    fallback = config.SAMPLE_DIR / "transcript_yo.txt"
    if fallback.exists():
        return fallback.read_text(encoding="utf-8").strip()
    return ("abeg remind me make i call mama by six o clock we go do the "
            "market run tomorrow morning")


if __name__ == "__main__":
    import sys

    txt, lang = transcribe(sys.argv[1], size="mini", mock="--mock" in sys.argv)
    print(f"[{lang}] {txt}")

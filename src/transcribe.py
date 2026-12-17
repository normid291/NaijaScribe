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

import subprocess
import tempfile
from pathlib import Path

from . import config
from .tok234_live import Tok234Live, Tok234MiniLive


# ---------------------------------------------------------------------------
# audio loading
# ---------------------------------------------------------------------------
def _load_audio_16k_mono(path: str):
    """Return float32 mono audio at 16 kHz. Uses soundfile for wav/flac and
    ffmpeg for everything else (mp4, mp3, m4a voice notes, ...)."""
    import numpy as np
    import soundfile as sf

    p = Path(path)
    if p.suffix.lower() in {".wav", ".flac"}:
        audio, sr = sf.read(str(p), dtype="float32", always_2d=True)
        audio = audio.mean(axis=1)
    else:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(p), "-ac", "1", "-ar", "16000", tmp_path],
            check=True, capture_output=True,
        )
        audio, sr = sf.read(tmp_path, dtype="float32", always_2d=True)
        audio = audio.mean(axis=1)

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

    if size == "mini":
        t = Tok234MiniLive(str(model_dir), num_threads=config.MINI_THREADS)
    elif size == "large":
        t = Tok234Live(str(model_dir), num_threads=config.LARGE_THREADS,
                       beam=config.LARGE_BEAM)
    else:
        raise ValueError(f"unknown size {size!r} (use 'mini' or 'large')")

    for i in range(0, len(samples), step):
        t.accept(samples[i:i + step])
    text = t.finish()
    return text, t.language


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

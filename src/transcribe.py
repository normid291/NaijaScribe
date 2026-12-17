"""
Tok234 transcription wrapper.

Two backends, one interface:

    transcribe("clip.wav", size="mini")   -> raw lowercase text
    transcribe("clip.wav", size="large")  -> raw lowercase text

`size="mini"` uses the streaming ONNX model (fast, on-device, good for a demo
that must not depend on the network). `size="large"` uses the richer 8-bit ONNX
model (more accurate, slower). For maximum accuracy on a laptop you can instead
run the full-precision NeMo model — see the model card.

If the models are missing or sherpa-onnx can't load, this raises a clear error
so you can flip to `--mock` mode instead of crashing on stage.

The Tok234 post-processing quirks are handled here:
  * strip the leading language tag (e.g. `<|yo|>`)
  * map the stand-in digits:  ب -> 6,  к -> 8
  * output is lower-case and unpunctuated (the LLM stage fixes that)
"""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

from . import config

# The tokenizer has no pieces for 6 and 8; the model writes these stand-ins.
STANDIN_DIGITS = {"ب": "6", "к": "8"}
_LANG_TAG = re.compile(r"<\|[a-z\-]+\|>|^\|[a-z\-]+\|>")


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _load_audio_16k_mono(path: str):
    """Return (samples, sample_rate) as float32 mono @16 kHz using soundfile,
    falling back to ffmpeg for non-wav inputs."""
    import numpy as np
    import soundfile as sf

    p = Path(path)
    if p.suffix.lower() in {".wav", ".flac"}:
        audio, sr = sf.read(str(p), dtype="float32", always_2d=True)
        audio = audio.mean(axis=1)  # to mono
    else:
        # transcode with ffmpeg (mp4/mp3/ogg/voice notes...)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(p), "-ac", "1", "-ar", "16000", tmp_path],
            check=True, capture_output=True,
        )
        audio, sr = sf.read(tmp_path, dtype="float32", always_2d=True)
        audio = audio.mean(axis=1)

    if sr != config.SAMPLE_RATE:
        # simple linear resample — good enough for a prototype
        import numpy as np

        target = config.SAMPLE_RATE
        idx = np.linspace(0, len(audio) - 1, int(len(audio) * target / sr))
        audio = np.interp(idx, np.arange(len(audio)), audio).astype("float32")
    return audio.astype("float32"), config.SAMPLE_RATE


def _postprocess(text: str) -> str:
    text = _LANG_TAG.sub("", text).strip()
    for bad, good in STANDIN_DIGITS.items():
        text = text.replace(bad, good)
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------------------
# backends
# ---------------------------------------------------------------------------
def _transcribe_mini(samples, sr) -> str:
    import numpy as np
    import sherpa_onnx

    f = config.MINI_FILES
    missing = [str(p) for p in f.values() if not Path(p).exists()]
    if missing:
        raise FileNotFoundError(
            "Tok234 Mini model files not found:\n  " + "\n  ".join(missing) +
            "\nRun: bash scripts/fetch_models.sh  (or use --mock)"
        )

    recognizer = sherpa_onnx.OnlineRecognizer.from_transducer(
        tokens=str(f["tokens"]),
        encoder=str(f["encoder"]),
        decoder=str(f["decoder"]),
        joiner=str(f["joiner"]),
        num_threads=config.NUM_THREADS,
        sample_rate=sr,
        feature_dim=config.FEATURE_DIM,
        decoding_method=config.DECODING_METHOD,
        enable_endpoint_detection=True,
        rule1_min_trailing_silence=2.4,
        rule2_min_trailing_silence=1.2,
        rule3_min_utterance_length=300,
    )

    # 160 ms of leading silence keeps accuracy up (per the model card)
    lead = np.zeros(int(sr * config.MINI_SILENCE_LEAD_S), dtype="float32")
    tail = np.zeros(int(sr * config.MINI_SILENCE_TAIL_S), dtype="float32")
    audio = np.concatenate([lead, samples, tail])

    stream = recognizer.create_stream()
    stream.accept_waveform(sr, audio)
    stream.input_finished()
    while recognizer.is_ready(stream):
        recognizer.decode_stream(stream)
    return recognizer.get_result(stream)


def _transcribe_large_onnx(samples, sr) -> str:
    import sherpa_onnx

    f = config.LARGE_ONNX_FILES
    missing = [str(p) for p in f.values() if not Path(p).exists()]
    if missing:
        raise FileNotFoundError(
            "Tok234 Large (8-bit ONNX) files not found:\n  " + "\n  ".join(missing) +
            "\nRun: bash scripts/fetch_models.sh  (or use --mock)"
        )

    recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
        tokens=str(f["tokens"]),
        encoder=str(f["encoder"]),
        decoder=str(f["decoder"]),
        joiner=str(f["joiner"]),
        num_threads=config.NUM_THREADS,
        sample_rate=sr,
        feature_dim=config.FEATURE_DIM,
        decoding_method=config.DECODING_METHOD,
    )
    stream = recognizer.create_stream()
    stream.accept_waveform(sr, samples)
    recognizer.decode_stream(stream)
    return stream.result.text


# ---------------------------------------------------------------------------
# public API
# ---------------------------------------------------------------------------
def transcribe(path: str, size: str = "mini", mock: bool = False) -> str:
    """Transcribe an audio/video file with Tok234. Returns raw text."""
    if mock:
        return _mock_transcript(path)

    samples, sr = _load_audio_16k_mono(path)
    if size == "mini":
        text = _transcribe_mini(samples, sr)
    elif size == "large":
        text = _transcribe_large_onnx(samples, sr)
    else:
        raise ValueError(f"unknown size: {size!r} (use 'mini' or 'large')")
    return _postprocess(text)


def _mock_transcript(path: str) -> str:
    """Offline safety net for demos: read a pre-written transcript next to the
    audio file (clip.wav -> clip.txt), or a generic sample."""
    p = Path(path)
    side = p.with_suffix(".txt")
    if side.exists():
        return side.read_text(encoding="utf-8").strip()
    fallback = config.SAMPLE_DIR / "transcript_yo.txt"
    if fallback.exists():
        return fallback.read_text(encoding="utf-8").strip()
    return ("abeg remind me make i call mama by six o clock we go do the "
            "market run tomorrow morning")


if __name__ == "__main__":
    import sys

    print(transcribe(sys.argv[1], size="mini", mock="--mock" in sys.argv))

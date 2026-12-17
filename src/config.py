"""
Central config for NaijaScribe.

⚠️ VERIFY THESE AGAINST THE TOK234 MODEL CARD before you rely on them:
   https://huggingface.co/Ray-Tala/Tok234        (Large)
   https://huggingface.co/Ray-Tala/Tok234-Mini   (Mini)

The feature_dim / sample_rate / file names below are the documented defaults,
but the exact ONNX filenames live in the model repo. Run `scripts/fetch_models.sh`
and then `ls` the model folder — align MODEL_FILES to what is actually there.
If a value is wrong you get a confusing sherpa-onnx error, not a nice one.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
OUT_DIR = ROOT / "out"
SAMPLE_DIR = ROOT / "data" / "sample"

# --- Tok234 Mini (streaming, 141 MB, on-device / browser) -------------------
MINI_DIR = MODELS_DIR / "tok234-mini-int8"
MINI_FILES = {
    "tokens": MINI_DIR / "tokens.txt",
    "encoder": MINI_DIR / "encoder-epoch-99-avg-1.int8.onnx",  # ← verify exact name
    "decoder": MINI_DIR / "decoder-epoch-99-avg-1.onnx",
    "joiner": MINI_DIR / "joiner-epoch-99-avg-1.int8.onnx",
}

# --- Tok234 Large, 8-bit ONNX (whole-recording, ~922 MB) --------------------
LARGE_ONNX_DIR = MODELS_DIR / "tok234-int8"
LARGE_ONNX_FILES = {
    "tokens": LARGE_ONNX_DIR / "tokens.txt",
    "encoder": LARGE_ONNX_DIR / "encoder.int8.onnx",   # ← verify exact name
    "decoder": LARGE_ONNX_DIR / "decoder.onnx",
    "joiner": LARGE_ONNX_DIR / "joiner.int8.onnx",
}

# --- decoder / audio settings (from the Tok234 model card) ------------------
SAMPLE_RATE = 16000          # model expects 16 kHz mono
FEATURE_DIM = 80             # log-mel bins; VERIFY (Large may differ)
NUM_THREADS = 4
DECODING_METHOD = "greedy_search"   # phone-safe. Use beam_search on laptop for accuracy.

# Mini streaming: the model card says text updates every ~1.12 s of audio.
MINI_SILENCE_LEAD_S = 0.16   # feed 160 ms of silence before audio (else WER worse)
MINI_SILENCE_TAIL_S = 1.5    # feed 1.5 s of silence at the end, then finish

# --- LLM cleanup stage ------------------------------------------------------
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")

LANGUAGE_NAMES = {
    "yo": "Yoruba",
    "ha": "Hausa",
    "ig": "Igbo",
    "pcm": "Nigerian Pidgin",
    "en-ng": "Nigerian English",
    "en": "English",
}

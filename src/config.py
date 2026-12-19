"""
Central config for NaijaScribe.

Model dirs match what `scripts/fetch_models.sh` downloads. The reference
classes in src/tok234_live.py handle the (verified) model parameters, so
there is nothing to guess here anymore.

  models/tok234-mini-int8/{encoder,decoder,joiner}.onnx + tokens.txt   (141 MB)
  models/tok234-int8/{encoder,decoder,joiner}.onnx + tokens.txt        (~922 MB)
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

# --- Tok234 model dirs ------------------------------------------------------
MINI_DIR = MODELS_DIR / "tok234-mini-int8"      # streaming, 141 MB, on-device
LARGE_ONNX_DIR = MODELS_DIR / "tok234-int8"     # sliding-window, 8-bit ONNX

SAMPLE_RATE = 16000
MINI_THREADS = 2      # reference uses 2 (2 beat 4 on phones)
LARGE_THREADS = 4
LARGE_BEAM = 4        # reference default; beam=1 (greedy) is ~3x faster on CPU

# --- LLM cleanup stage ------------------------------------------------------
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")

LANGUAGE_NAMES = {
    "yo": "Yoruba",
    "ha": "Hausa",
    "ig": "Igbo",
    "pd": "Nigerian Pidgin",
    "pcm": "Nigerian Pidgin",
    "en": "Nigerian English",
    "en-ng": "Nigerian English",
}

# Translation targets for the LLM stage. "nupe" is text-only/experimental:
# Tok234 has no Nupe ASR, so Nupe is reachable only via LLM translation.
TRANSLATION_TARGETS = {
    "en": "English",
    "yo": "Yoruba",
    "ha": "Hausa",
    "ig": "Igbo",
    "pcm": "Nigerian Pidgin",
    "nupe": "Nupe",
}

# --- Subtitled video feature ------------------------------------------------
# Configurable limits (override with env vars). Keep upload overhead in mind
# when Flask computes MAX_CONTENT_LENGTH.
MAX_VIDEO_MB = int(os.getenv("NAIJASCRIBE_MAX_VIDEO_MB", "200"))
MAX_VIDEO_SECONDS = int(os.getenv("NAIJASCRIBE_MAX_VIDEO_SECONDS", "300"))
VIDEO_ALLOWED_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}
# Audio/video extensions accepted by the Content kit upload endpoint.
MEDIA_UPLOAD_EXTS = VIDEO_ALLOWED_EXTS | {
    ".wav", ".mp3", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac", ".amr", ".3gp",
}
# Protect a small demo instance from too many simultaneous background video
# jobs (each uses ffmpeg + the Large ASR recognizer). One at a time by default.
MAX_ACTIVE_VIDEO_JOBS = max(1, int(os.getenv("NAIJASCRIBE_MAX_ACTIVE_VIDEO_JOBS", "1")))
VIDEO_TARGETS = ("yo", "ha", "ig", "pcm")
SUBTITLE_POSITIONS = ("bottom", "top", "middle")
FONTS_DIR = ROOT / "assets" / "fonts"
SUBTITLE_FONT_NAME = "Noto Sans"
SUBTITLE_MAX_CHARS = 42
SUBTITLE_MAX_LINES = 2
SUBTITLE_MIN_SECONDS = 1.0
SUBTITLE_MAX_SECONDS = 6.0

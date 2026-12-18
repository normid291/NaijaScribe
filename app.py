"""
NaijaScribe — local web UI (demo surface).

    python app.py
    # open http://127.0.0.1:5000

Upload a voice note / video, pick the language, and see:
raw Tok234 transcript -> cleaned transcript -> English -> caption + hashtags -> 7-day plan.

Uses the same pipeline as `python -m src.pipeline` (src/transcribe.py + src/cleanup.py).
"""

from __future__ import annotations

import time
import uuid
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_file

from src import config
from src.cleanup import cleanup_result
from src.transcribe import transcribe

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024  # 60 MB uploads

UPLOAD_DIR = config.OUT_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# UI language codes -> values used by cleanup/config
LANG_MAP = {"yo": "yo", "ha": "ha", "ig": "ig", "pcm": "pcm", "en": "en"}


def _run(path: Path, lang: str, size: str, target_lang: str = "en") -> dict:
    """Transcribe + cleanup one file. Never raises; returns JSON-safe dict."""
    t0 = time.time()
    try:
        raw, lang_guess = transcribe(str(path), size=size)
    except Exception as e:  # missing model, ffmpeg error, ...
        return {"ok": False, "stage": "transcribe", "error": f"{type(e).__name__}: {e}"}
    asr_s = round(time.time() - t0, 2)

    # "auto" -> let the LLM detect the language from the transcript; the ASR
    # language tag is unreliable (e.g. Hausa is often tagged "en").
    use_lang = lang if lang in LANG_MAP else "auto"
    use_target = target_lang if target_lang in config.TRANSLATION_TARGETS else "en"

    llm_available = bool(config.LLM_API_KEY)
    t1 = time.time()
    try:
        res = cleanup_result(raw, lang=use_lang, target_lang=use_target)
    except Exception as e:  # LLM call failed -> still show the raw transcript
        return {
            "ok": True, "raw": raw, "lang": use_lang, "lang_guess": lang_guess,
            "size": size, "asr_seconds": asr_s, "llm_seconds": 0,
            "cleaned": raw, "detected_language": use_lang,
            "english": "", "translation": "", "translation_language": "",
            "translations": {}, "caption": "", "hashtags": [], "platforms": {}, "calendar": [],
            "llm_used": False, "llm_error": f"{type(e).__name__}: {e}",
        }
    llm_s = round(time.time() - t1, 2)

    out = res.to_dict()
    resolved_lang = use_lang
    if use_lang == "auto":
        name_to_code = {
            "yoruba": "yo", "hausa": "ha", "igbo": "ig",
            "nigerian pidgin": "pcm", "pidgin": "pcm",
            "nigerian english": "en", "english": "en",
        }
        resolved_lang = name_to_code.get((res.detected_language or "").strip().lower(), "auto")
    out.update({
        "ok": True, "lang": resolved_lang, "lang_guess": lang_guess, "size": size,
        "target_lang": use_target,
        "asr_seconds": asr_s, "llm_seconds": llm_s,
        "llm_used": llm_available,
    })
    return out


@app.route("/")
def index():
    return render_template("index.html", llm_available=bool(config.LLM_API_KEY))


@app.route("/api/process", methods=["POST"])
def api_process():
    f = request.files.get("audio")
    if not f or not f.filename:
        return jsonify({"ok": False, "error": "No file uploaded."}), 400
    lang = request.form.get("lang", "auto")
    size = request.form.get("size", "mini")
    target_lang = request.form.get("target_lang", "en")

    suffix = Path(f.filename).suffix.lower() or ".wav"
    dest = UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"
    f.save(dest)
    try:
        result = _run(dest, lang, size, target_lang)
    finally:
        try:
            dest.unlink()
        except OSError:
            pass
    return jsonify(result)


SAMPLES = {
    "pcm": ("sample_pcm.wav", "pcm"),
    "yo": ("sample_yo.wav", "yo"),
}


@app.route("/api/sample", methods=["POST"])
def api_sample():
    """Process a built-in sample (demo safety net, no upload needed)."""
    which = request.form.get("which", "pcm")
    if which not in SAMPLES:
        return jsonify({"ok": False, "error": f"unknown sample {which!r}"}), 400
    fname, default_lang = SAMPLES[which]
    sample = config.SAMPLE_DIR / fname
    if not sample.exists():
        return jsonify({"ok": False, "error": f"{fname} not found"}), 404
    lang = request.form.get("lang", default_lang)
    if lang == "auto":
        lang = default_lang
    size = request.form.get("size", "mini")
    target_lang = request.form.get("target_lang", "en")
    return jsonify(_run(sample, lang, size, target_lang))


@app.route("/api/sample_audio/<which>")
def api_sample_audio(which: str):
    """Serve a built-in sample clip so the browser player can preview it."""
    if which not in SAMPLES:
        return jsonify({"ok": False, "error": f"unknown sample {which!r}"}), 404
    fname, _ = SAMPLES[which]
    path = config.SAMPLE_DIR / fname
    if not path.exists():
        return jsonify({"ok": False, "error": f"{fname} not found"}), 404
    return send_file(path, mimetype="audio/wav")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)

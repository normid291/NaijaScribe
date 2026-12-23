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

from flask import Flask, Response, jsonify, render_template, request, send_file
from flask_limiter import Limiter
from flask_limiter.errors import RateLimitExceeded
from flask_limiter.util import get_remote_address
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.middleware.proxy_fix import ProxyFix

from src import config, video_jobs
from src.cleanup import cleanup_result
from src.subtitles import MediaError, check_media_stack
from src.transcribe import transcribe
from src.video_jobs import ValidationError

app = Flask(__name__, template_folder="templates", static_folder="static")
# Caddy terminates TLS in front of gunicorn and sets X-Forwarded-* headers.
# Trust exactly one proxy hop so per-IP rate limits see the real client IP.
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

# Audio uploads stay modest; video uploads allow the configured video limit
# plus a little multipart overhead. The per-job validator enforces exact size.
app.config["MAX_CONTENT_LENGTH"] = max(60, config.MAX_VIDEO_MB + 5) * 1024 * 1024

# Per-IP limits are enforced in-memory (single gunicorn worker). Heavy
# endpoints get route-specific limits; polling/static requests stay unrestricted.
limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    storage_uri="memory://",
    default_limits=[],
)

video_jobs.cleanup_expired_jobs()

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
    return render_template(
        "index.html",
        llm_available=bool(config.LLM_API_KEY),
        max_video_mb=config.MAX_VIDEO_MB,
        max_video_seconds=config.MAX_VIDEO_SECONDS,
    )


@app.route("/api/process", methods=["POST"])
@limiter.limit("30 per minute; 120 per hour")
def api_process():
    f = request.files.get("audio")
    if not f or not f.filename:
        return jsonify({"ok": False, "error": "No file uploaded."}), 400
    lang = request.form.get("lang", "auto")
    size = request.form.get("size", "mini")
    target_lang = request.form.get("target_lang", "en")

    suffix = Path(f.filename).suffix.lower()
    if suffix not in config.MEDIA_UPLOAD_EXTS:
        return jsonify({
            "ok": False,
            "stage": "upload",
            "error": (
                f"Unsupported file type '{suffix or 'unknown'}'. "
                "Upload an audio or video file (WAV, MP3, M4A, OGG, FLAC, "
                "MP4, MOV, MKV, WebM, M4V or AVI)."
            ),
        }), 400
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
@limiter.limit("30 per minute; 120 per hour")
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


# ---------------------------------------------------------------------------
# Subtitled video endpoints
# ---------------------------------------------------------------------------
@app.errorhandler(RequestEntityTooLarge)
def handle_too_large(_e):
    return jsonify({
        "ok": False,
        "stage": "upload",
        "error": (
            f"Upload is too large. Maximum video size is {config.MAX_VIDEO_MB} MB "
            f"(set NAIJASCRIBE_MAX_VIDEO_MB to change it)."
        ),
    }), 413


@app.errorhandler(RateLimitExceeded)
def handle_rate_limit(_e):
    resp = jsonify({
        "ok": False,
        "stage": "rate_limit",
        "error": "Too many requests. Please wait a moment and try again.",
    })
    resp.status_code = 429
    resp.headers["Retry-After"] = "60"
    return resp


@app.route("/api/video/health")
def api_video_health():
    media = check_media_stack()
    fonts_ok = (config.FONTS_DIR / "NotoSans-Bold.ttf").exists()
    return jsonify({
        "ok": bool(media["ok"] and fonts_ok),
        "media": media,
        "fonts_ok": fonts_ok,
        "llm_configured": bool(config.LLM_API_KEY),
        "fonts_dir": str(config.FONTS_DIR),
        "limits": {
            "max_mb": config.MAX_VIDEO_MB,
            "max_seconds": config.MAX_VIDEO_SECONDS,
            "targets": list(config.VIDEO_TARGETS),
            "positions": list(config.SUBTITLE_POSITIONS),
        },
    })


@app.route("/api/video/jobs", methods=["POST"])
@limiter.limit("10 per minute; 40 per hour")
def api_video_create_job():
    media = check_media_stack()
    if not media["ok"]:
        return jsonify({
            "ok": False,
            "stage": "preflight",
            "error": "Missing video dependencies: " + ", ".join(media["missing"]) + ". " + media["install_hint"],
            "media": media,
        }), 503

    f = request.files.get("video")
    if not f or not f.filename:
        return jsonify({"ok": False, "stage": "upload", "error": "No video uploaded."}), 400
    suffix = Path(f.filename).suffix.lower()
    if suffix not in config.VIDEO_ALLOWED_EXTS:
        return jsonify({
            "ok": False,
            "stage": "upload",
            "error": (
                f"Unsupported video format '{suffix or 'unknown'}'. "
                "Use MP4, MOV, MKV, WebM, M4V or AVI."
            ),
        }), 400
    target_lang = request.form.get("target_lang", "yo")
    if target_lang not in config.VIDEO_TARGETS:
        return jsonify({
            "ok": False,
            "stage": "upload",
            "error": "Choose a subtitle language: Yoruba, Hausa, Igbo or Pidgin.",
        }), 400
    position = request.form.get("position", "bottom")
    if position not in config.SUBTITLE_POSITIONS:
        return jsonify({"ok": False, "stage": "upload", "error": "Invalid subtitle position."}), 400
    box = str(request.form.get("box", "1")).strip().lower() not in ("0", "false", "off", "no", "")

    dest = UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"
    f.save(dest)
    try:
        job_id = video_jobs.create_job(dest, f.filename, target_lang, position, box)
    except video_jobs.BusyError as e:
        return jsonify({"ok": False, "stage": "busy", "error": str(e)}), 429
    except (ValidationError, MediaError) as e:
        return jsonify({"ok": False, "stage": "preflight", "error": str(e)}), 400
    except Exception as e:
        return jsonify({"ok": False, "stage": "preflight", "error": f"{type(e).__name__}: {e}"}), 500
    finally:
        try:
            dest.unlink(missing_ok=True)
        except OSError:
            pass
    return jsonify({"ok": True, "job_id": job_id, "job": video_jobs.get_job(job_id)}), 202


@app.route("/api/video/jobs/<job_id>", methods=["GET"])
def api_video_get_job(job_id: str):
    job = video_jobs.get_job(job_id)
    if not job:
        return jsonify({"ok": False, "error": "Job not found (it may have expired)."}), 404
    return jsonify({"ok": True, "job": job})


@app.route("/api/video/jobs/<job_id>/render", methods=["POST"])
@limiter.limit("20 per minute; 60 per hour")
def api_video_render(job_id: str):
    data = request.get_json(silent=True) or {}
    if data.get("subtitles") is None:
        return jsonify({"ok": False, "error": "Missing subtitle lines."}), 400
    position = data.get("position")
    if position is not None and position not in config.SUBTITLE_POSITIONS:
        return jsonify({"ok": False, "error": "Invalid subtitle position."}), 400
    box = data.get("box")
    box = None if box is None else bool(box)
    try:
        job = video_jobs.start_render(job_id, data.get("subtitles"), position, box)
    except video_jobs.BusyError as e:
        return jsonify({"ok": False, "stage": "busy", "error": str(e)}), 429
    except ValidationError as e:
        status = 404 if "not found" in str(e).lower() else 400
        return jsonify({"ok": False, "error": str(e)}), status
    except Exception as e:
        return jsonify({"ok": False, "error": f"{type(e).__name__}: {e}"}), 500
    return jsonify({"ok": True, "job": job}), 202


def _job_mp4_or_404(job_id: str):
    path = video_jobs.get_mp4_path(job_id)
    if not path:
        return None, (jsonify({"ok": False, "error": "The rendered video is not ready."}), 404)
    return path, None


@app.route("/api/video/jobs/<job_id>/video")
def api_video_preview(job_id: str):
    path, err = _job_mp4_or_404(job_id)
    if err:
        return err
    return send_file(
        path, mimetype="video/mp4", conditional=True, as_attachment=False,
        download_name=f"naijascribe-{job_id[:8]}.mp4", max_age=0,
    )


@app.route("/api/video/jobs/<job_id>/download/mp4")
def api_video_download_mp4(job_id: str):
    path, err = _job_mp4_or_404(job_id)
    if err:
        return err
    return send_file(
        path, mimetype="video/mp4", conditional=True, as_attachment=True,
        download_name="naijascribe-subtitled.mp4",
    )


@app.route("/api/video/jobs/<job_id>/download/srt")
def api_video_download_srt(job_id: str):
    text = video_jobs.get_srt_text(job_id)
    if text is None:
        return jsonify({"ok": False, "error": "No subtitles available yet."}), 404
    return Response(
        text,
        mimetype="text/plain",
        headers={"Content-Disposition": 'attachment; filename="naijascribe-subtitles.srt"'},
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)

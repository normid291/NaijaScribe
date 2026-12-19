"""Background job manager for the Subtitled Video feature.

Jobs run in daemon threads (Flask's dev server is a single local process) and
are polled by the UI. Each job has a directory under out/video_jobs/<job_id>/.
Temporary files (extracted audio, uploaded source, ASS/log files) are removed
when a job finishes or fails; only the final MP4 is kept for download.
"""

from __future__ import annotations

import shutil
import threading
import time
import traceback
import uuid
from pathlib import Path

from . import config
from .subtitles import (
    MediaError,
    TranslationError,
    burn_subtitles,
    extract_audio,
    format_ass,
    format_srt,
    layout_for,
    probe_video,
    resegment_cues,
    translate_segments,
    write_text,
)
from .transcribe import transcribe_timed


class ValidationError(ValueError):
    """Bad input or edit submitted by the user."""


class BusyError(RuntimeError):
    """Too many background video jobs are already running."""


JOBS_DIR = config.OUT_DIR / "video_jobs"
JOBS_DIR.mkdir(parents=True, exist_ok=True)

_LOCK = threading.RLock()
_JOBS: dict[str, dict] = {}
_ACTIVE_STATUSES = {"queued", "extracting", "transcribing", "translating", "rendering"}


def _now() -> float:
    return time.time()


def _active_jobs_locked() -> int:
    """Count running jobs. Caller must hold _LOCK."""
    return sum(1 for j in _JOBS.values() if j.get("status") in _ACTIVE_STATUSES)


def _set(job_id: str, **fields) -> None:
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is not None:
            job.update(fields)


def _error_message(exc: Exception) -> str:
    if isinstance(exc, (MediaError, TranslationError, ValidationError)):
        return str(exc)
    return f"{type(exc).__name__}: {exc}"


def _safe_rmtree(path: Path) -> None:
    try:
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)
    except OSError:
        pass


def _cleanup_job_files(job: dict, keep_output: bool = False) -> None:
    workdir = Path(job["workdir"])
    if keep_output and job.get("result_path"):
        keep = Path(job["result_path"])
        for p in workdir.iterdir():
            if p == keep:
                continue
            if p.is_dir():
                _safe_rmtree(p)
            else:
                try:
                    p.unlink(missing_ok=True)
                except OSError:
                    pass
    else:
        _safe_rmtree(workdir)


def cleanup_expired_jobs(max_age_hours: float = 24.0) -> int:
    """Delete old job folders from previous runs (called at startup)."""
    removed = 0
    cutoff = _now() - max_age_hours * 3600
    if not JOBS_DIR.exists():
        return 0
    for p in JOBS_DIR.iterdir():
        try:
            if p.is_dir() and p.stat().st_mtime < cutoff:
                shutil.rmtree(p, ignore_errors=True)
                removed += 1
        except OSError:
            pass
    return removed


def _validate_metadata(upload_path: Path, display_name: str | None = None) -> dict:
    try:
        size = upload_path.stat().st_size
    except OSError:
        raise ValidationError("Uploaded video file is missing.")
    if size <= 0:
        raise ValidationError("Uploaded video file is empty.")
    max_bytes = config.MAX_VIDEO_MB * 1024 * 1024
    if size > max_bytes:
        raise ValidationError(
            f"Video is too large ({size / 1048576:.1f} MB). Maximum is {config.MAX_VIDEO_MB} MB."
        )
    meta = probe_video(upload_path, display_name=display_name)
    if meta["duration"] > config.MAX_VIDEO_SECONDS:
        raise ValidationError(
            f"Video is too long ({meta['duration']:.1f}s). Maximum is "
            f"{config.MAX_VIDEO_SECONDS}s ({config.MAX_VIDEO_SECONDS // 60} min)."
        )
    if not meta.get("has_audio"):
        raise ValidationError("No audio track found in this video. Upload a video with speech audio.")
    if meta["width"] <= 0 or meta["height"] <= 0:
        raise ValidationError("Could not read the video's resolution.")
    return meta


def create_job(upload_path: str | Path, filename: str, target_lang: str,
               position: str = "bottom", box: bool = True) -> str:
    """Validate an uploaded video and start the prepare job in the background."""
    upload_path = Path(upload_path)
    if target_lang not in config.VIDEO_TARGETS:
        raise ValidationError(
            f"Unsupported subtitle language. Choose one of: {', '.join(config.VIDEO_TARGETS)}."
        )
    if position not in config.SUBTITLE_POSITIONS:
        raise ValidationError("Subtitle position must be bottom, top or middle.")
    meta = _validate_metadata(upload_path, filename)
    suffix = upload_path.suffix.lower() or ".mp4"

    with _LOCK:
        if _active_jobs_locked() >= config.MAX_ACTIVE_VIDEO_JOBS:
            raise BusyError(
                "The server is busy processing other videos. "
                "Please try again in a few minutes."
            )
        job_id = uuid.uuid4().hex
        workdir = JOBS_DIR / job_id
        workdir.mkdir(parents=True, exist_ok=True)
        source = workdir / f"source{suffix}"
        try:
            shutil.move(str(upload_path), str(source))
        except Exception as e:
            _safe_rmtree(workdir)
            raise ValidationError(f"Could not store upload: {e}") from e

        job = {
            "id": job_id,
            "status": "queued",
            "progress": 0,
            "message": "Starting job…",
            "error": None,
            "filename": filename or source.name,
            "target_lang": target_lang,
            "position": position,
            "box": bool(box),
            "width": meta["width"],
            "height": meta["height"],
            "duration": meta["duration"],
            "orientation": meta["orientation"],
            "detected_language": None,
            "subtitles": [],
            "raw_segments": [],
            "workdir": str(workdir),
            "source_path": str(source),
            "audio_path": str(workdir / "audio.wav"),
            "result_path": None,
            "created_at": _now(),
        }
        _JOBS[job_id] = job
    t = threading.Thread(target=_run_prepare, args=(job_id,), daemon=True,
                         name=f"naijascribe-prepare-{job_id[:8]}")
    t.start()
    return job_id


def _run_prepare(job_id: str) -> None:
    with _LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return
        source = Path(job["source_path"])
        audio = Path(job["audio_path"])
        target_lang = job["target_lang"]
        workdir = Path(job["workdir"])
    try:
        _set(job_id, status="extracting", progress=4,
             message="Extracting audio from the video…")
        extract_audio(source, audio)

        _set(job_id, status="transcribing", progress=14,
             message="Transcribing with Tok234 Large (timestamps)…")
        timed = transcribe_timed(str(audio))
        try:
            audio.unlink(missing_ok=True)
        except OSError:
            pass
        raw_segments = timed.get("segments") or []
        if not raw_segments:
            raise MediaError(
                "No speech detected in this video. Check that someone is speaking clearly."
            )
        _set(job_id, raw_segments=raw_segments,
             detected_language=timed.get("language"),
             status="translating", progress=48, message="Translating subtitles…")

        def on_translate(done: int, total: int) -> None:
            _set(job_id, progress=50 + int(38 * (done / max(1, total))))

        with _LOCK:
            target_code = _JOBS[job_id]["target_lang"]
            duration = _JOBS[job_id]["duration"]
            width = _JOBS[job_id]["width"]
            height = _JOBS[job_id]["height"]
        translated = translate_segments(
            raw_segments, target_code, batch_size=8, progress_cb=on_translate
        )
        layout = layout_for(width, height)
        cues = resegment_cues(translated, max_chars=layout["max_chars"], max_end=duration)
        if not cues:
            raise MediaError("Translation produced no usable subtitle lines.")
        _set(job_id, subtitles=cues, status="review", progress=100,
             message="Subtitles ready. Review and edit them, then burn into the video.")
    except Exception as e:
        msg = _error_message(e)
        if not isinstance(e, (MediaError, TranslationError, ValidationError)):
            # Keep the full stack in the server log for unexpected bugs, while
            # showing the user a concise message.
            print("Subtitled-video job failed unexpectedly:\n" + traceback.format_exc(),
                  flush=True)
        with _LOCK:
            cur = _JOBS.get(job_id)
            if cur:
                cur.update(status="error", error=msg, message=msg, progress=0,
                           source_path=None, result_path=None)
                _cleanup_job_files(cur, keep_output=False)
    finally:
        try:
            audio.unlink(missing_ok=True)
        except OSError:
            pass


def _clean_cues(subtitles, duration: float) -> list[dict]:
    if not isinstance(subtitles, list):
        raise ValidationError("Subtitles must be a list.")
    if len(subtitles) > 500:
        raise ValidationError("Too many subtitle lines (maximum 500).")
    cues: list[dict] = []
    for i, item in enumerate(subtitles, 1):
        if not isinstance(item, dict):
            raise ValidationError(f"Subtitle line {i} is not valid.")
        try:
            start = float(item.get("start"))
            end = float(item.get("end"))
        except Exception:
            raise ValidationError(f"Subtitle line {i} has an invalid timestamp.")
        raw = str(item.get("text", "")).replace("\r\n", "\n").replace("\r", "\n")
        lines = [" ".join(ln.split()) for ln in raw.split("\n")]
        text = "\n".join(ln for ln in lines if ln)
        if not text:
            continue
        if len(text) > 600:
            raise ValidationError(f"Subtitle line {i} is too long (maximum 600 characters).")
        if start < 0:
            raise ValidationError(f"Subtitle line {i} starts before 0s.")
        if end <= start:
            raise ValidationError(f"Subtitle line {i} must end after it starts.")
        if start >= duration:
            raise ValidationError(f"Subtitle line {i} starts after the video ends.")
        end = min(end, duration)
        cues.append({"start": round(start, 3), "end": round(end, 3), "text": text})
    if not cues:
        raise ValidationError("Add at least one subtitle line before burning.")
    cues.sort(key=lambda c: (c["start"], c["end"]))
    for i in range(1, len(cues)):
        if cues[i]["start"] < cues[i - 1]["end"] - 0.001:
            raise ValidationError(
                f"Subtitle line {i + 1} overlaps the previous line. "
                "Adjust the start or end times so lines don't overlap."
            )
    return cues


def start_render(job_id: str, subtitles, position: str | None = None,
                 box: bool | None = None) -> dict:
    """Save edited subtitles and start the background burn-in job."""
    with _LOCK:
        job = _JOBS.get(job_id)
        if not job:
            raise ValidationError("Job not found.")
        status = job["status"]
        if status == "rendering":
            raise ValidationError("Rendering is already in progress.")
        if status == "error":
            raise ValidationError("This job failed. Start a new upload.")
        if status != "review":
            raise ValidationError("Subtitles are not ready for rendering yet.")
        if not job.get("source_path") or not Path(job["source_path"]).exists():
            raise ValidationError("The source video is no longer available. Upload it again.")
        if _active_jobs_locked() >= config.MAX_ACTIVE_VIDEO_JOBS:
            raise BusyError(
                "The server is busy rendering another video. "
                "Please try again in a few minutes."
            )
        duration = float(job["duration"])
        cues = _clean_cues(subtitles, duration)
        pos = position if position is not None else job["position"]
        if pos not in config.SUBTITLE_POSITIONS:
            raise ValidationError("Subtitle position must be bottom, top or middle.")
        use_box = job["box"] if box is None else bool(box)
        job.update(subtitles=cues, position=pos, box=use_box,
                   status="rendering", progress=5,
                   message="Rendering subtitles into the video…", error=None)
    t = threading.Thread(target=_run_render, args=(job_id,), daemon=True,
                         name=f"naijascribe-render-{job_id[:8]}")
    t.start()
    return get_job(job_id)


def _run_render(job_id: str) -> None:
    with _LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return
        source = job["source_path"]
        workdir = Path(job["workdir"])
        ass_path = workdir / "subs.ass"
        out_path = workdir / "output.mp4"
        width, height = int(job["width"]), int(job["height"])
        duration = float(job["duration"])
        cues = list(job["subtitles"])
        position = job["position"]
        box = bool(job["box"])
    try:
        ass_text = format_ass(cues, width, height, position=position, box=box)
        write_text(ass_path, ass_text)

        def on_progress(pct: int) -> None:
            # burn_subtitles reports 10..100; keep mapping within 10..98 here.
            _set(job_id, progress=min(98, max(5, int(pct))), message="Rendering subtitles into the video…")

        burn_subtitles(
            source, ass_path, out_path, width, height,
            fonts_dir=config.FONTS_DIR, duration=duration,
            progress_cb=on_progress,
        )
        with _LOCK:
            cur = _JOBS.get(job_id)
            if cur:
                cur.update(status="done", progress=100, result_path=str(out_path),
                           source_path=None, message="Subtitled video is ready.",
                           error=None)
                _cleanup_job_files(cur, keep_output=True)
    except Exception as e:
        msg = _error_message(e)
        if not isinstance(e, (MediaError, TranslationError, ValidationError)):
            print("Subtitled-video render failed unexpectedly:\n" + traceback.format_exc(),
                  flush=True)
        with _LOCK:
            cur = _JOBS.get(job_id)
            if cur:
                cur.update(status="error", error=msg, message=msg, progress=0,
                           source_path=None, result_path=None)
                _cleanup_job_files(cur, keep_output=False)


def get_job(job_id: str) -> dict | None:
    with _LOCK:
        j = _JOBS.get(job_id)
        if not j:
            return None
        snap = {
            "id": j["id"],
            "status": j["status"],
            "progress": j["progress"],
            "message": j["message"],
            "error": j["error"],
            "filename": j["filename"],
            "target_lang": j["target_lang"],
            "position": j["position"],
            "box": j["box"],
            "width": j["width"],
            "height": j["height"],
            "duration": j["duration"],
            "orientation": j["orientation"],
            "detected_language": j["detected_language"],
            "subtitles": [dict(c) for c in j.get("subtitles") or []],
            "created_at": j["created_at"],
        }
        if snap["status"] in ("review", "rendering", "done") and snap["subtitles"]:
            snap["srt_url"] = f"/api/video/jobs/{job_id}/download/srt"
        if snap["status"] == "done":
            snap["video_url"] = f"/api/video/jobs/{job_id}/video"
            snap["mp4_url"] = f"/api/video/jobs/{job_id}/download/mp4"
        return snap


def get_mp4_path(job_id: str) -> Path | None:
    with _LOCK:
        j = _JOBS.get(job_id)
        if not j or j["status"] != "done" or not j.get("result_path"):
            return None
        p = Path(j["result_path"])
        return p if p.exists() else None


def get_srt_text(job_id: str) -> str | None:
    with _LOCK:
        j = _JOBS.get(job_id)
        if not j:
            return None
        cues = [dict(c) for c in j.get("subtitles") or []]
    if not cues:
        return None
    return format_srt(cues)

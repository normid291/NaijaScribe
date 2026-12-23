"""Subtitled video pipeline helpers.

Turns a video's speech into translated, readable subtitles and burns them in
with FFmpeg/libass:

    video -> FFmpeg extract 16 kHz mono audio
          -> Tok234 Large timed tokens (src.transcribe.transcribe_timed)
          -> batched LLM translation (one translated line per segment)
          -> readability re-segmentation -> SRT + ASS
          -> FFmpeg (libass, libx264 + AAC, original resolution)

Kept independent of Flask so it can be tested from the command line.
"""

from __future__ import annotations

import json
import math
import re
import subprocess
from functools import lru_cache
from pathlib import Path

from . import config


class MediaError(RuntimeError):
    """Missing ffmpeg/libass, bad file, or an FFmpeg failure."""


class TranslationError(RuntimeError):
    """LLM translation failed or returned the wrong number of lines."""


# ---------------------------------------------------------------------------
# system dependency preflight
# ---------------------------------------------------------------------------
INSTALL_HINT = (
    "Install FFmpeg with libass, libx264 and AAC support. "
    "Ubuntu/Debian: sudo apt update && sudo apt install -y ffmpeg fonts-noto-core. "
    "Verify with: ffmpeg -version | grep libass && ffmpeg -filters | grep -E ' ass | subtitles '"
)


@lru_cache(maxsize=1)
def check_media_stack() -> dict:
    """Confirm ffmpeg + libass + libx264 + AAC are usable on this machine."""
    out = {
        "ok": False,
        "ffmpeg": "",
        "ffprobe": "",
        "libass": False,
        "ass_filter": False,
        "libx264": False,
        "aac": False,
        "missing": [],
        "install_hint": INSTALL_HINT,
    }
    try:
        ver = subprocess.run(
            ["ffmpeg", "-version"], capture_output=True, text=True, timeout=15
        )
        out["ffmpeg_build"] = ver.returncode == 0
        out["ffmpeg"] = (ver.stdout or "").splitlines()[0] if ver.stdout else ""
        out["libass"] = "libass" in (ver.stdout or "") or "--enable-libass" in (ver.stdout or "")
    except Exception as e:
        out["ffmpeg_error"] = f"{type(e).__name__}: {e}"
    try:
        fp = subprocess.run(
            ["ffprobe", "-version"], capture_output=True, text=True, timeout=15
        )
        out["ffprobe_ok"] = fp.returncode == 0
        out["ffprobe"] = (fp.stdout or "").splitlines()[0] if fp.stdout else ""
    except Exception as e:
        out["ffprobe_error"] = f"{type(e).__name__}: {e}"

    try:
        fl = subprocess.run(
            ["ffmpeg", "-hide_banner", "-filters"],
            capture_output=True, text=True, timeout=20,
        )
        text = fl.stdout or ""
        out["ass_filter"] = bool(
            re.search(r"^\s*\S+\s+ass\s+V->V", text, re.M)
            or "Render ASS subtitles onto input video using the libass library" in text
        )
    except Exception:
        pass
    try:
        enc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True, text=True, timeout=20,
        )
        text = enc.stdout or ""
        out["libx264"] = "libx264" in text
        out["aac"] = bool(re.search(r"\baac\b", text))
    except Exception:
        pass

    missing = []
    if not out.get("ffmpeg_build"):
        missing.append("ffmpeg")
    if not out.get("ffprobe_ok"):
        missing.append("ffprobe")
    if not out["libass"]:
        missing.append("libass")
    if not out["ass_filter"]:
        missing.append("ass filter")
    if not out["libx264"]:
        missing.append("libx264")
    if not out["aac"]:
        missing.append("aac encoder")
    out["missing"] = missing
    out["ok"] = not missing
    return out


# ---------------------------------------------------------------------------
# probing / extraction
# ---------------------------------------------------------------------------
def _tail(text: str, lines: int = 6) -> str:
    rows = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    return " | ".join(rows[-lines:]) if rows else "unknown error"


def probe_video(path: str | Path, display_name: str | None = None) -> dict:
    """Return video metadata, raising MediaError for unsupported/broken files."""
    shown_name = display_name or Path(path).name
    cmd = [
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except FileNotFoundError as e:
        raise MediaError("ffprobe is not installed. " + INSTALL_HINT) from e
    except Exception as e:
        raise MediaError(f"ffprobe failed: {type(e).__name__}: {e}") from e
    if proc.returncode != 0:
        raise MediaError(
            f"Unsupported or corrupt video file ({shown_name}). "
            f"ffprobe said: {_tail(proc.stderr, 3)}"
        )
    try:
        info = json.loads(proc.stdout or "{}")
    except Exception as e:
        raise MediaError("Could not read video metadata.") from e
    streams = info.get("streams") or []
    fmt = info.get("format") or {}
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not video:
        raise MediaError("No video stream found — upload a video file (MP4, MOV, MKV, WebM).")

    width = int(video.get("width") or 0)
    height = int(video.get("height") or 0)
    # Phone videos may store landscape frames plus a rotation flag; FFmpeg
    # auto-rotates before applying filters, so use the displayed dimensions.
    rotation = 0
    try:
        rotation = int(float((video.get("tags") or {}).get("rotate", 0)))
    except Exception:
        rotation = 0
    for sd in video.get("side_data_list") or []:
        if "rotation" in sd:
            try:
                rotation = int(float(sd["rotation"]))
            except Exception:
                pass
    if abs(rotation) % 180 == 90:
        width, height = height, width

    try:
        duration = float(fmt.get("duration") or video.get("duration") or 0)
    except Exception:
        duration = 0.0
    if duration <= 0:
        raise MediaError("Could not determine video duration.")
    return {
        "width": width,
        "height": height,
        "duration": round(duration, 3),
        "orientation": "portrait" if height > width else "landscape",
        "video_codec": video.get("codec_name") or "",
        "audio_codec": (audio or {}).get("codec_name") or "",
        "has_audio": audio is not None,
    }


def extract_audio(video_path: str | Path, wav_path: str | Path) -> None:
    """Extract mono 16 kHz WAV audio for Tok234."""
    cmd = [
        "ffmpeg", "-y", "-nostdin", "-hide_banner", "-loglevel", "error",
        "-i", str(video_path), "-vn", "-ac", "1", "-ar", str(config.SAMPLE_RATE),
        "-c:a", "pcm_s16le", str(wav_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not Path(wav_path).exists():
        raise MediaError(f"FFmpeg could not extract audio from the video: {_tail(proc.stderr)}")


# ---------------------------------------------------------------------------
# batch translation
# ---------------------------------------------------------------------------
_TRANSLATION_SYSTEM = """You are a professional subtitle translator for Nigerian creators.
Translate every subtitle segment into {target_name} ({target_code}).
Rules:
- The source may be English, Nigerian Pidgin, Yoruba, Hausa, Igbo or code-mixed.
  Translate the meaning faithfully and naturally, not word-for-word.
- Return EXACTLY one translated line per input segment, keeping the same index.
  Never merge, split, skip, duplicate or add segments.
- Keep proper nouns, brand names, place names and numbers accurate.
- Keep lines concise and natural for on-screen subtitles.
{guidance}
Output ONLY valid JSON in this exact shape:
{{"translations":[{{"index": 0, "text": "<translated line>"}}]}}"""

_GUIDANCE = {
    "yo": "- Use Yoruba orthography with tone marks (ẹ, ọ, ṣ, á/à/é/è/í/ì/ó/ò/ú/ù) where you are confident.",
    "ha": "- Use standard Hausa orthography with hooked letters (ɓ, ɗ, ƙ) where appropriate.",
    "ig": "- Use standard Igbo orthography with dotted letters (ị, ọ, ụ, ṅ) where appropriate.",
    "pcm": "- Write natural Nigerian Pidgin as spoken by Nigerian creators — not broken English "
           "or caricature. Use natural particles (dey, na, go, abeg, o, sha) only where they fit.",
}


def _translate_batch(items: list[dict], target_code: str, context: list[tuple[str, str]]) -> list[str]:
    from .cleanup import _client

    target_name = config.TRANSLATION_TARGETS.get(target_code, target_code)
    n = len(items)
    system = _TRANSLATION_SYSTEM.format(
        target_name=target_name,
        target_code=target_code,
        guidance=_GUIDANCE.get(target_code, ""),
    )
    ctx_text = ""
    if context:
        ctx_rows = []
        for src, tr in context[-3:]:
            ctx_rows.append(f"- source: {src[:240]}\n  translated: {tr[:240]}")
        ctx_text = "Context from the previous batch (do not translate again, use for consistency):\n" + "\n".join(ctx_rows) + "\n\n"
    payload = [{"index": i, "text": item["text"]} for i, item in enumerate(items)]
    base_user = (
        f"{ctx_text}Translate these {n} segments from index 0 to {n - 1}:\n"
        f"{json.dumps(payload, ensure_ascii=False)}\n"
        f"Return exactly {n} translations."
    )

    last_problem = ""
    for attempt in range(2):
        user = base_user
        if attempt:
            user += (
                f"\n\nYour previous answer was invalid ({last_problem}). "
                f"Return exactly {n} items with indices 0..{n - 1}."
            )
        try:
            resp = _client().chat.completions.create(
                model=config.LLM_MODEL,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0.2,
                response_format={"type": "json_object"},
            )
            content = resp.choices[0].message.content or ""
        except Exception as e:
            raise TranslationError(
                f"Translation failed: {type(e).__name__}: {e}"
            ) from e

        try:
            data = json.loads(content)
        except Exception:
            last_problem = "response was not valid JSON"
            continue
        rows = data.get("translations") if isinstance(data, dict) else data
        if not isinstance(rows, list):
            last_problem = "missing translations list"
            continue
        if all(isinstance(x, str) for x in rows):
            if len(rows) == n and all(x.strip() for x in rows):
                return [x.strip() for x in rows]
            last_problem = f"got {len(rows)} lines for {n} segments"
            continue
        # list of {"index": i, "text": "..."} objects
        mapped: dict[int, str] = {}
        for row in rows:
            if not isinstance(row, dict):
                continue
            try:
                idx = int(row.get("index"))
            except Exception:
                continue
            text = str(row.get("text", "")).strip()
            if text:
                mapped[idx] = text
        if set(mapped.keys()) == set(range(n)):
            return [mapped[i] for i in range(n)]
        last_problem = f"got indices {sorted(mapped.keys())} for {n} segments"
    raise TranslationError(f"Translation failed: model returned the wrong number of lines ({last_problem}).")


def translate_segments(segments: list[dict], target_lang: str, batch_size: int = 8,
                       progress_cb=None) -> list[dict]:
    """Translate each segment, preserving timestamps and one line per segment.

    Returns a new list of {"start","end","text"} with the translated text.
    """
    if target_lang not in config.VIDEO_TARGETS:
        raise TranslationError(f"Unsupported subtitle language: {target_lang}")
    if not segments:
        return []
    if not config.LLM_API_KEY:
        raise TranslationError(
            "Translation is not configured on this server yet. Please try again later."
        )
    out: list[dict] = []
    # Recent (source, translated) pairs give the model context for the next
    # batch so names/terms stay consistent across a long video.
    context: list[tuple[str, str]] = []
    total = len(segments)
    done = 0
    for i in range(0, total, batch_size):
        batch = segments[i:i + batch_size]
        lines = _translate_batch(batch, target_lang, context)
        for seg, line in zip(batch, lines):
            out.append({
                "start": seg["start"],
                "end": seg["end"],
                "text": line,
            })
            context.append((seg["text"], line))
        done += len(batch)
        if progress_cb:
            progress_cb(done, total)
    return out


# ---------------------------------------------------------------------------
# readability re-segmentation
# ---------------------------------------------------------------------------
def _wrap_lines(text: str, max_chars: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    cur = ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= max_chars:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _text_groups(text: str, max_chars: int, max_lines: int) -> list[str]:
    lines = _wrap_lines(text, max_chars)
    groups = []
    for i in range(0, len(lines), max_lines):
        groups.append("\n".join(lines[i:i + max_lines]))
    return groups or [text.strip()]


def _split_group(group: str) -> list[str] | None:
    words = group.replace("\n", " ").split()
    if len(words) < 2:
        return None
    mid = len(words) // 2
    return [" ".join(words[:mid]), " ".join(words[mid:])]


def resegment_cues(segments: list[dict], max_chars: int | None = None,
                   max_lines: int | None = None, min_dur: float | None = None,
                   max_dur: float | None = None, max_end: float | None = None) -> list[dict]:
    """Turn translated segments into readable subtitle cues.

    Constraints: at most ``max_lines`` lines per cue, about ``max_chars`` chars
    per line, display time around ``min_dur``..``max_dur`` seconds. Long
    translated lines are split and the segment's time is shared by length.
    """
    max_chars = max_chars or config.SUBTITLE_MAX_CHARS
    max_lines = max_lines or config.SUBTITLE_MAX_LINES
    min_dur = config.SUBTITLE_MIN_SECONDS if min_dur is None else min_dur
    max_dur = config.SUBTITLE_MAX_SECONDS if max_dur is None else max_dur

    ordered = sorted(segments, key=lambda s: float(s.get("start", 0)))
    out: list[dict] = []
    for seg in ordered:
        start = max(0.0, float(seg.get("start", 0)))
        end = float(seg.get("end", start))
        if max_end is not None:
            end = min(end, max_end)
        if end <= start:
            end = start + 0.25
        text = " ".join(str(seg.get("text", "")).split())
        if not text:
            continue
        groups = _text_groups(text, max_chars, max_lines)
        duration = end - start
        needed = max(1, math.ceil(duration / max_dur)) if max_dur > 0 else len(groups)
        # Split the wordiest group until we have enough cues for max duration.
        while len(groups) < needed:
            best_i = max(range(len(groups)), key=lambda i: len(groups[i].split()))
            parts = _split_group(groups[best_i])
            if not parts or len(parts) < 2:
                break
            groups[best_i:best_i + 1] = parts

        n = len(groups)
        weights = [max(1, len(g.replace("\n", " "))) for g in groups]
        wsum = sum(weights)
        if duration >= n * min_dur:
            durs = [min_dur + (duration - n * min_dur) * w / wsum for w in weights]
        else:
            durs = [duration * w / wsum for w in weights]

        cursor = start
        for i, (group, dur) in enumerate(zip(groups, durs)):
            dur = min(dur, max_dur)
            c_end = cursor + dur
            if max_end is not None:
                c_end = min(c_end, max_end)
            if i == n - 1 and duration <= n * max_dur and c_end < end:
                c_end = min(end, cursor + max_dur)
            if c_end - cursor < 0.05:
                continue
            out.append({
                "start": round(cursor, 3),
                "end": round(c_end, 3),
                "text": group,
            })
            cursor = c_end

    # Give very short cues a little breathing room into the following gap.
    for i, cue in enumerate(out):
        if cue["end"] - cue["start"] < min_dur - 1e-6:
            limit = out[i + 1]["start"] if i + 1 < len(out) else (
                max_end if max_end is not None else cue["start"] + min_dur
            )
            new_end = min(limit, cue["start"] + min_dur, cue["start"] + max_dur)
            if new_end > cue["end"]:
                cue["end"] = round(new_end, 3)
    return out


# ---------------------------------------------------------------------------
# SRT / ASS
# ---------------------------------------------------------------------------
def _srt_time(t: float) -> str:
    t = max(0.0, float(t))
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _ass_time(t: float) -> str:
    t = max(0.0, float(t))
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def format_srt(cues: list[dict]) -> str:
    blocks = []
    for i, c in enumerate(cues, 1):
        text = str(c.get("text", "")).replace("\r\n", "\n").strip()
        blocks.append(f"{i}\n{_srt_time(c['start'])} --> {_srt_time(c['end'])}\n{text}\n")
    return "\n".join(blocks)


def _ass_escape(text: str) -> str:
    s = str(text).replace("\r\n", "\n").replace("\r", "\n")
    s = s.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
    s = s.replace("\n", "\\N")
    return s


def layout_for(width: int, height: int) -> dict:
    """Choose font size, safe margins and per-line char budget for a frame.

    Portrait/vertical frames are width-constrained (9:16 phones), so the font
    and line length scale from the width; landscape frames scale from height.
    The char budget keeps a line from wrapping into a third line in libass.
    """
    vertical = height > width
    if vertical:
        font_size = max(18, round(min(width * 0.052, height * 0.045)))
        margin_lr = max(16, round(width * 0.06))
        margin_v_bottom = round(height * 0.19)
        margin_v_top = round(height * 0.10)
    else:
        font_size = max(18, round(min(height * 0.055, width * 0.075)))
        margin_lr = max(16, round(width * 0.04))
        margin_v_bottom = round(height * 0.055)
        margin_v_top = round(height * 0.055)
    usable = max(80, width - 2 * margin_lr)
    # Noto Sans average advance is ~0.54 em; leave a little slack for accents.
    max_chars = max(12, min(config.SUBTITLE_MAX_CHARS, int(usable / (0.58 * font_size))))
    return {
        "vertical": vertical,
        "font_size": font_size,
        "margin_lr": margin_lr,
        "margin_v_bottom": margin_v_bottom,
        "margin_v_top": margin_v_top,
        "max_chars": max_chars,
    }


def format_ass(cues: list[dict], width: int, height: int,
               position: str = "bottom", box: bool = True) -> str:
    """Build a styled ASS file. PlayRes matches the video pixels."""
    if position not in config.SUBTITLE_POSITIONS:
        position = "bottom"
    layout = layout_for(width, height)
    vertical = layout["vertical"]
    font_size = layout["font_size"]
    if box:
        border_style = 3
        outline = max(4, round(font_size * 0.20))
        outline_colour = "&H80000000"   # semi-transparent black box
        back_colour = "&H80000000"
        shadow = 0
    else:
        border_style = 1
        outline = max(2, round(font_size * 0.065))
        outline_colour = "&H00141414"   # near-black outline
        back_colour = "&H80000000"
        shadow = max(1, round(font_size * 0.03))

    margin_lr = layout["margin_lr"]
    if position == "bottom":
        alignment = 2
        margin_v = layout["margin_v_bottom"]
    elif position == "top":
        alignment = 8
        margin_v = layout["margin_v_top"]
    else:
        alignment = 5
        margin_v = 0

    font = config.SUBTITLE_FONT_NAME
    style = (
        "Style: Default,{font},{size},&H00FFFFFF,&H00FFFFFF,{outline_col},{back_col},"
        "-1,0,0,0,100,100,0,0,{border},{outline},{shadow},{align},"
        "{ml},{mr},{mv},1"
    ).format(
        font=font, size=font_size, outline_col=outline_colour, back_col=back_colour,
        border=border_style, outline=outline, shadow=shadow, align=alignment,
        ml=margin_lr, mr=margin_lr, mv=margin_v,
    )
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "ScaledBorderAndShadow: yes",
        "WrapStyle: 0",
        "YCbCr Matrix: TV.709",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        style,
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for c in cues:
        text = _ass_escape(c.get("text", ""))
        if not text:
            continue
        lines.append(
            f"Dialogue: 0,{_ass_time(c['start'])},{_ass_time(c['end'])},Default,,0,0,0,,{text}"
        )
    return "\n".join(lines) + "\n"


def write_text(path: str | Path, text: str) -> None:
    Path(path).write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------
# burn-in with FFmpeg + libass
# ---------------------------------------------------------------------------
def _escape_filter_path(value: str | Path) -> str:
    s = str(value)
    for ch in ("\\", ":", "'", ",", "[", "]", ";"):
        s = s.replace(ch, "\\" + ch)
    return s


def burn_subtitles(video_path: str | Path, ass_path: str | Path, out_path: str | Path,
                   width: int, height: int, fonts_dir: str | Path | None = None,
                   duration: float | None = None, progress_cb=None) -> None:
    """Burn ASS subtitles into the video (H.264 + AAC, same resolution/audio)."""
    ass_path = Path(ass_path)
    out_path = Path(out_path)
    fonts_dir = Path(fonts_dir or config.FONTS_DIR)
    if not fonts_dir.is_dir():
        raise MediaError(f"Bundled font directory missing: {fonts_dir}")
    workdir = ass_path.parent
    # FFmpeg's auto-rotation runs before filters, so odd output dimensions are
    # the only H.264 problem; nudge odd sizes to the nearest even value.
    pad = "scale=trunc(iw/2)*2:trunc(ih/2)*2," if (width % 2 or height % 2) else ""
    fonts_arg = _escape_filter_path(fonts_dir.resolve())
    vf = f"{pad}ass=filename='{_escape_filter_path(ass_path.name)}':fontsdir='{fonts_arg}'"
    cmd = [
        "ffmpeg", "-y", "-nostdin", "-hide_banner", "-loglevel", "error",
        "-i", str(Path(video_path).resolve()),
        "-map", "0:v:0", "-map", "0:a:0?",
        "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        "-progress", "pipe:1", "-nostats",
        str(out_path.resolve()),
    ]
    log_path = workdir / "_ffmpeg_render.log"
    pct = 10
    if progress_cb:
        progress_cb(pct)
    try:
        with open(log_path, "w+", encoding="utf-8", errors="replace") as logf:
            try:
                proc = subprocess.Popen(
                    cmd, cwd=str(workdir), stdout=subprocess.PIPE,
                    stderr=logf, text=True, bufsize=1,
                )
            except FileNotFoundError as e:
                raise MediaError("ffmpeg is not installed. " + INSTALL_HINT) from e
            assert proc.stdout is not None
            for line in proc.stdout:
                line = line.strip()
                if line.startswith(("out_time_us=", "out_time_ms=")):
                    try:
                        us = int(line.split("=", 1)[1])
                        sec = us / 1_000_000
                        if duration and duration > 0:
                            pct = min(98, max(pct, 10 + int(88 * min(1.0, sec / duration))))
                            if progress_cb:
                                progress_cb(pct)
                    except Exception:
                        pass
            rc = proc.wait()
            logf.seek(0)
            err_text = logf.read()
    finally:
        try:
            log_path.unlink(missing_ok=True)
        except OSError:
            pass
    if rc != 0 or not out_path.exists() or out_path.stat().st_size == 0:
        raise MediaError(f"FFmpeg failed while burning subtitles: {_tail(err_text)}")
    if progress_cb:
        progress_cb(100)

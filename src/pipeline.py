"""
End-to-end pipeline CLI.

    python -m src.pipeline data/sample/sample_yo.wav --lang yo
    python -m src.pipeline data/sample/sample_yo.wav --lang yo --mock

Steps:  audio -> Tok234 transcribe -> LLM cleanup/caption/calendar -> out/<name>.json
Writes a single JSON plus a human-readable .md next to it.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import config
from .cleanup import cleanup_result
from .transcribe import transcribe


def _to_markdown(res, source: str, lang: str) -> str:
    cal = "\n".join(
        f"- **{d.get('day', '')}** ({d.get('platform', '')}, {d.get('format', '')}) — {d.get('post', '')}"
        for d in res.calendar
    )
    tags = " ".join(res.hashtags)
    platforms = []
    for key, p in (res.platforms or {}).items():
        from .cleanup import PLATFORM_LABELS
        platforms.append(
            f"### {PLATFORM_LABELS.get(key, key)}\n{p.get('caption', '')}\n\n"
            f"{' '.join(p.get('hashtags') or [])}"
        )
    platform_md = "\n\n".join(platforms) if platforms else "_No platform captions._"
    translation_line = (
        f"## Translation ({res.translation_language})\n{res.translation}"
        if res.translation and res.translation_language.lower() != "english"
        else ""
    )
    return f"""# NaijaScribe output — {Path(source).name}

**Source language:** {config.LANGUAGE_NAMES.get(lang, lang)}
**Detected:** {res.detected_language}

## Raw transcript (Tok234)
> {res.raw}

## Cleaned transcript
{res.cleaned}

## English translation
{res.english}

{translation_line}

## Platform captions + hashtags
{platform_md}

## Main caption
{res.caption}

## Hashtags
{tags}

## 7-day posting plan
{cal}
"""


def main() -> None:
    ap = argparse.ArgumentParser(description="NaijaScribe: local-language captions & content agent")
    ap.add_argument("audio", help="path to an audio or video file")
    ap.add_argument("--lang", default="yo", help="source language code: yo|ha|ig|pcm|en-ng")
    ap.add_argument("--size", default="mini", choices=["mini", "large"], help="Tok234 edition")
    ap.add_argument("--target-lang", default="en",
                    choices=["en", "yo", "ha", "ig", "pcm", "nupe"],
                    help="translation target (nupe is LLM text-only/experimental)")
    ap.add_argument("--mock", action="store_true",
                    help="skip models + network; use canned data (demo safety net)")
    ap.add_argument("--out", default=None, help="output dir (default: out/)")
    args = ap.parse_args()

    out_dir = Path(args.out) if args.out else config.OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    raw, lang_guess = transcribe(args.audio, size=args.size, mock=args.mock)
    res = cleanup_result(raw, lang=args.lang, mock=args.mock, target_lang=args.target_lang)
    if not res.detected_language and lang_guess:
        res.detected_language = config.LANGUAGE_NAMES.get(lang_guess, lang_guess)

    stem = Path(args.audio).stem
    (out_dir / f"{stem}.json").write_text(
        json.dumps(res.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / f"{stem}.md").write_text(
        _to_markdown(res, args.audio, args.lang), encoding="utf-8"
    )

    print(f"✅ wrote {out_dir / (stem + '.json')} and .md")
    print("\n--- cleaned ---\n" + res.cleaned)
    print("\n--- english ---\n" + res.english)
    if res.translation and res.translation_language.lower() != "english":
        print(f"\n--- {res.translation_language} ---\n" + res.translation)
    for key, p in (res.platforms or {}).items():
        print(f"\n--- {key} caption ---\n{p.get('caption', '')}")


if __name__ == "__main__":
    main()

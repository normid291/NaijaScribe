"""Build the 5-slide NaijaScribe submission deck (PPTX + PDF via LibreOffice).

Run:  .venv/bin/python scripts/make_slides.py
Needs python-pptx + Pillow; converts with `soffice --headless` if available.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "docs" / "assets"
OUT = ROOT / "docs"

FOREST = RGBColor(0x0B, 0x4A, 0x34)
DEEP = RGBColor(0x07, 0x35, 0x24)
LEAF = RGBColor(0x1C, 0x7A, 0x54)
LIME = RGBColor(0xD7, 0xEF, 0xC3)
CREAM = RGBColor(0xF7, 0xF4, 0xEC)
PAPER = RGBColor(0xFF, 0xFD, 0xF8)
INK = RGBColor(0x12, 0x24, 0x1C)
MUTED = RGBColor(0x5F, 0x70, 0x67)
CLAY = RGBColor(0xC4, 0x51, 0x2D)
GOLD = RGBColor(0xE0, 0xA5, 0x2B)
LINE = RGBColor(0xE4, 0xDF, 0xD2)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

SERIF = "DejaVu Serif"
SANS = "DejaVu Sans"


def add_bg(slide, color):
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = color


def box(slide, l, t, w, h, fill=None, line=None, radius=None, lw=1):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    s = slide.shapes.add_shape(shape_type, Inches(l), Inches(t), Inches(w), Inches(h))
    if radius:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(lw)
    s.shadow.inherit = False
    return s


def text(slide, l, t, w, h, runs, size=18, color=INK, bold=False, font=SANS,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.0, space_after=6):
    """runs: str, or list of (text, dict) tuples, or list of paragraph dicts."""
    tb = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0

    def style_para(p, text_, size_, color_, bold_, font_, align_):
        p.alignment = align_
        p.line_spacing = spacing
        r = p.add_run()
        r.text = text_
        r.font.size = Pt(size_)
        r.font.bold = bold_
        r.font.name = font_
        r.font.color.rgb = color_

    if isinstance(runs, str):
        paras = [(runs, {})]
    elif runs and isinstance(runs[0], dict):
        paras = [(d.get("text", ""), d) for d in runs]
    else:
        paras = runs

    first = True
    for text_, opts in paras:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        style_para(
            p, text_,
            opts.get("size", size),
            opts.get("color", color),
            opts.get("bold", bold),
            opts.get("font", font),
            opts.get("align", align),
        )
        p.line_spacing = opts.get("spacing", spacing)
        p.space_after = Pt(opts.get("space_after", space_after))
    return tb


def kicker(slide, txt, color=CLAY):
    text(slide, 0.62, 0.45, 12.1, 0.3, txt.upper(), size=10.5, color=color, bold=True)


def footer(slide, num, dark=False):
    c = LIME if dark else MUTED
    text(slide, 0.62, 7.05, 9.0, 0.25,
         "NaijaScribe  ·  Kwara AI Summit 2.0  ·  Create track", size=9, color=c)
    text(slide, 12.0, 7.05, 0.7, 0.25, f"{num}/5", size=9, color=c, align=PP_ALIGN.RIGHT)


def notes(slide, txt):
    slide.notes_slide.notes_text_frame.text = txt


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # ------------------------------------------------------------------ 1
    s = prs.slides.add_slide(blank)
    add_bg(s, FOREST)
    # decorative sound bars
    for i, hh in enumerate([0.5, 1.1, 0.7, 1.5, 0.9, 1.3, 0.6, 1.0]):
        box(s, 10.9 + i * 0.22, 1.0 - hh / 2 + 0.1, 0.1, hh, fill=LIME if i % 2 else GOLD, radius=0.5)
    text(s, 0.8, 0.7, 8.0, 0.35, "KWARA AI SUMMIT 2.0  ·  CREATE TRACK  ·  ILORIN",
         size=11, color=LIME, bold=True)
    text(s, 0.8, 1.9, 10.5, 1.1, "NaijaScribe", size=72, color=WHITE, bold=True, font=SERIF)
    text(s, 0.82, 3.15, 10.8, 0.8,
         "Local-language captions & content agent for Nigerian creators.",
         size=24, color=WHITE, font=SERIF)
    box(s, 0.82, 4.25, 0.9, 0.06, fill=GOLD)
    text(s, 0.82, 4.55, 10.8, 0.5,
         "“Whisper can't hear us. This can — offline, built for budget phones.”",
         size=19, color=LIME, bold=True)
    text(s, 0.82, 5.38, 10.8, 0.35,
         "Faiz-Ahmad  ·  github.com/normid291/NaijaScribe",
         size=14, color=RGBColor(0xC8, 0xD9, 0xCE))
    text(s, 0.82, 5.88, 10.8, 0.45,
         "LIVE DEMO  ·  https://18-132-187-148.sslip.io",
         size=17, color=GOLD, bold=True)
    text(s, 0.82, 6.72, 10.8, 0.35,
         "Yorùbá  ·  Hausa  ·  Igbo  ·  Nigerian Pidgin",
         size=13, color=LIME, bold=True)
    notes(s, "Hook: Most speech AI doesn't understand Nigeria. NaijaScribe turns a voice note "
             "in a Nigerian language into clean captions, an English or target-language "
             "translation, platform-specific captions for TikTok/Instagram/YouTube/X/WhatsApp, "
             "and a 7-day posting plan — using an offline Nigerian speech model plus an AI agent.")

    # ------------------------------------------------------------------ 2
    s = prs.slides.add_slide(blank)
    add_bg(s, CREAM)
    kicker(s, "The problem  ·  Impact 25%")
    text(s, 0.62, 0.85, 11.9, 0.8,
         "Creators publish in our languages.\nTools don't hear them.",
         size=38, color=FOREST, bold=True, font=SERIF, spacing=0.95)

    cards = [
        ("89%", "avg clean WER for Whisper large-v3 across\nthe 4 languages (Hausa 97%, Yorùbá 107%)\n— unusable captions (reported)"),
        ("0", "support for Igbo or Nupe in Whisper large-v3"),
        ("100s", "of captions typed by hand, one post at a time,\nby Ilorin creators already publishing in Yorùbá"),
    ]
    x = 0.62
    for big, small in cards:
        box(s, x, 3.0, 3.85, 2.15, fill=PAPER, line=LINE, radius=0.06)
        text(s, x + 0.28, 3.22, 3.3, 0.75, big, size=48, color=CLAY, bold=True, font=SERIF)
        text(s, x + 0.28, 4.02, 3.3, 1.0, small, size=12.5, color=INK, spacing=1.1)
        x += 4.05

    box(s, 0.62, 5.55, 12.1, 1.1, fill=FOREST, radius=0.08)
    text(s, 0.95, 5.78, 11.5, 0.7,
         "Who has it: musicians, comedians, traders and wedding videographers in Ilorin who "
         "already publish in Yorùbá — but cannot caption it.",
         size=16, color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    footer(s, 2)
    notes(s, "Whisper covers Yoruba and Hausa but at ~107% and ~97% WER clean (reported); "
             "no Igbo or Nupe. So local creators either post English-only (losing reach) "
             "or type captions by hand.")

    # ------------------------------------------------------------------ 3
    s = prs.slides.add_slide(blank)
    add_bg(s, CREAM)
    kicker(s, "What it does  ·  Innovation 20%")
    text(s, 0.62, 0.82, 6.4, 0.6, "One voice note in.\nA content kit out.",
         size=31, color=FOREST, bold=True, font=SERIF, spacing=0.95)

    steps = [
        ("1", "Voice note / short video", "Yorùbá, Hausa, Igbo or Pidgin"),
        ("2", "Tok234 offline ASR", "Tala Labs' Nigerian model · Mini 141 MB"),
        ("3", "Agent: repair + translate", "EN ⇄ local, target picker, DeepSeek via river.ai"),
        ("4", "Platform captions + plan", "TikTok/IG/YouTube/X/WhatsApp + 7-day schedule"),
    ]
    y = 2.3
    for num, title_, sub in steps:
        box(s, 0.62, y, 5.9, 0.86, fill=PAPER, line=LINE, radius=0.12)
        c = box(s, 0.8, y + 0.19, 0.48, 0.48, fill=FOREST, radius=0.25)
        c.text_frame.text = num
        p = c.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        p.runs[0].font.size = Pt(16)
        p.runs[0].font.bold = True
        p.runs[0].font.color.rgb = WHITE
        p.runs[0].font.name = SANS
        text(s, 1.45, y + 0.11, 4.9, 0.3, title_, size=14, color=INK, bold=True)
        text(s, 1.45, y + 0.42, 4.9, 0.3, sub, size=10.5, color=MUTED)
        y += 1.02

    text(s, 0.62, 6.15, 6.1, 0.3,
         "+ Subtitled video: edit lines, burn local-language captions (FFmpeg · libass)",
         size=10.5, color=FOREST, bold=True)
    text(s, 0.62, 6.48, 6.1, 0.3,
         "Live on AWS · HTTPS · Docker · persistent EBS · SSM + GitHub OIDC deploys",
         size=10.5, color=CLAY, bold=True)
    text(s, 0.62, 6.85, 6.1, 0.25,
         "Not a wrapper of an American model that mangles our languages.",
         size=10, color=MUTED, bold=False)

    # screenshot of the real UI (results crop)
    shot = ASSETS / "ui_results.jpg"
    if shot.exists():
        box(s, 6.95, 0.72, 5.78, 6.1, fill=PAPER, line=LINE, radius=0.04)
        # crop image to fit ~ aspect of frame
        from PIL import Image
        im = Image.open(shot)
        iw, ih = im.size
        frame = (5.78, 6.1)
        target_ratio = frame[0] / frame[1]
        src_ratio = iw / ih
        if src_ratio > target_ratio:
            nw = int(ih * target_ratio)
            left = (iw - nw) // 2
            im = im.crop((left, 0, left + nw, ih))
        else:
            nh = int(iw / target_ratio)
            im = im.crop((0, 0, iw, min(ih, nh)))
        tmp = ASSETS / "_slide_ui_crop.jpg"
        im.save(tmp, quality=90)
        s.shapes.add_picture(str(tmp), Inches(7.02), Inches(0.79), width=Inches(5.64))
        tmp.unlink(missing_ok=True)
    footer(s, 3)
    notes(s, "Live Flask UI: upload or one-click samples, audio playback, raw Tok234 transcript, "
             "cleaned transcript, English translation + selected target language, five "
             "platform-specific captions + hashtags, and a 7-day platform-aware posting plan. "
             "Tok234 runs locally; only the cleanup text goes to the LLM. Nupe is text "
             "translation only, experimental and not native-speaker verified.")

    # ------------------------------------------------------------------ 4
    s = prs.slides.add_slide(blank)
    add_bg(s, CREAM)
    kicker(s, "Evidence  ·  Feasibility 15%")
    text(s, 0.62, 0.82, 11.9, 0.6,
         "Nigeria's own model wins where it matters.", size=34, color=FOREST, bold=True, font=SERIF)
    text(s, 0.62, 1.5, 11.9, 0.35,
         "Word error rate (%, lower is better) on 299 held-out clips — reported by Tala Labs.",
         size=12, color=MUTED)

    # bar chart (clean + noisy call)
    systems = [
        ("Tok234 Large (2.5 GB)", 19.9, 37.4, FOREST),
        ("Tok234 Mini (141 MB)", 28.7, 50.9, LEAF),
        ("ElevenLabs Scribe v2 (cloud)", 25.9, 63.4, MUTED),
        ("Whisper large-v3 (3.1 GB)", 89.1, 122.0, CLAY),
    ]
    cx, cy = 0.62, 2.12
    maxv = 122.0
    scale = 2.85 / maxv   # 2.85 in = 100% (max bar 122% -> 2.85 in)
    text(s, cx + 2.55, cy, 2.2, 0.28, "CLEAN AUDIO", size=10, color=MUTED, bold=True)
    text(s, cx + 5.95, cy, 2.6, 0.28, "NOISY PHONE CALL", size=10, color=MUTED, bold=True)
    y = cy + 0.42
    for name, clean, noisy, col in systems:
        text(s, cx, y + 0.12, 2.45, 0.55, name, size=11.5, color=INK, bold=True)
        # clean bar
        w1 = max(0.06, clean * scale)
        box(s, cx + 2.55, y + 0.08, w1, 0.21, fill=col, radius=0.3)
        text(s, cx + 2.62 + w1, y + 0.03, 0.7, 0.3, f"{clean:g}%", size=10.5, color=col, bold=True)
        # noisy bar
        w2 = max(0.06, noisy * scale)
        box(s, cx + 5.95, y + 0.42, w2, 0.21, fill=col, radius=0.3)
        text(s, cx + 6.02 + w2, y + 0.37, 0.8, 0.3, f"{noisy:g}%", size=10.5, color=col, bold=True)
        y += 0.72

    # evidence callouts bottom
    box(s, 0.62, 5.55, 3.9, 1.25, fill=PAPER, line=LINE, radius=0.08)
    text(s, 0.84, 5.68, 3.5, 0.3, "Single-clip checks (Mini, public samples)", size=9.5, color=MUTED, bold=True)
    text(s, 0.84, 5.97, 3.55, 0.8,
         "Pidgin: 11.1% WER (1/9 words).\nYorùbá: content words correct.\nHausa + Igbo also transcribed.",
         size=10.5, color=INK, spacing=1.08)

    box(s, 4.72, 5.55, 3.9, 1.25, fill=PAPER, line=LINE, radius=0.08)
    text(s, 4.94, 5.68, 3.5, 0.3, "Runs on the hackathon laptop", size=10.5, color=MUTED, bold=True)
    text(s, 4.94, 5.97, 3.55, 0.8,
         "Local: 25.8 s 3-language clip in 6.6 s; ~2 s warm.\nLive AWS HTTPS demo healthy; ~18% RAM idle.\n141 MB Mini — offline, no cloud ASR.",
         size=9.6, color=INK, spacing=1.06)

    box(s, 8.82, 5.55, 3.9, 1.25, fill=PAPER, line=LINE, radius=0.08)
    text(s, 9.04, 5.68, 3.5, 0.3, "Scope today", size=10.5, color=MUTED, bold=True)
    text(s, 9.04, 5.97, 3.55, 0.8,
         "ASR: Pidgin · Hausa · Yorùbá · Igbo.\nNupe: experimental LLM translation only (no ASR yet).",
         size=10.5, color=INK, spacing=1.08, bold=False)
    footer(s, 4)
    notes(s, "Vendor-reported numbers from Tala Labs' 299-clip comparison set (we re-scored their "
             "raw outputs: mean of four per-language WERs). Our own single-clip checks used public "
             "read-speech clips in Pidgin, Yoruba, Hausa and Igbo. Honest caveat: on clean audio top "
             "models are close; the big, reliable win is noisy calls and Pidgin. Real phone voice "
             "notes and phone-recorded video are not yet tested.")

    # ------------------------------------------------------------------ 5
    s = prs.slides.add_slide(blank)
    add_bg(s, FOREST)
    kicker(s, "Built with an agent  ·  What's next", color=LIME)
    text(s, 0.62, 0.85, 7.2, 0.9, "Built with an agent.\nTested at every step.",
         size=33, color=WHITE, bold=True, font=SERIF, spacing=0.95)

    items = [
        "Agent wrote the wrapper, prompt, UI, tests, Docker/AWS deploy; I verified every claim with real runs.",
        "Caught: wrong river.ai model ID (404), missing huggingface-cli, SSM snap-agent boot exit, OIDC subject format.",
        "Shipped: live HTTPS demo, OIDC auto-deploy with health check + rollback, persistent EBS, CloudWatch alarms.",
        "Full build log, benchmarks, benchmark caveats and deployment runbook are in the repo /docs.",
    ]
    y = 2.25
    for it in items:
        box(s, 0.65, y + 0.07, 0.12, 0.12, fill=GOLD, radius=0.5)
        text(s, 0.95, y, 6.4, 0.72, it, size=11.5, color=RGBColor(0xE9, 0xF2, 0xE4), spacing=1.08)
        y += 0.78

    box(s, 7.45, 1.25, 5.25, 5.2, fill=DEEP, line=RGBColor(0x1C, 0x5A, 0x43), radius=0.06)
    text(s, 7.8, 1.55, 4.6, 0.3, "WHAT'S NEXT", size=10.5, color=LIME, bold=True)
    text(s, 7.8, 1.95, 4.6, 0.9, "Pilot with 10 Ilorin creators.",
         size=25, color=WHITE, bold=True, font=SERIF)
    text(s, 7.8, 2.95, 4.55, 1.0,
         "Record more Yorùbá, Hausa, Igbo and Pidgin voice notes; package as a lightweight phone app; "
         "add Nupe via NaijaVoices / NgV fine-tuning.",
         size=12, color=RGBColor(0xD7, 0xE9, 0xDA), spacing=1.12)
    box(s, 7.8, 4.35, 4.55, 0.02, fill=RGBColor(0x2B, 0x6A, 0x50))
    text(s, 7.8, 4.55, 4.55, 0.3, "ASK", size=10.5, color=GOLD, bold=True)
    text(s, 7.8, 4.9, 4.55, 1.0,
         "Support to run a 2-week pilot with 10 local creators and measure reach + caption time saved.",
         size=14, color=WHITE, bold=True, spacing=1.1)
    text(s, 0.65, 6.35, 11.9, 0.32,
         "TRY IT  ·  https://18-132-187-148.sslip.io",
         size=12, color=GOLD, bold=True)
    text(s, 0.65, 6.72, 11.9, 0.35,
         "github.com/normid291/NaijaScribe  ·  Tok234 by Tala Labs (CC BY-NC-SA 4.0)  ·  DeepSeek-V4.1-Flash via river.ai",
         size=9.2, color=RGBColor(0xB8, 0xD3, 0xC2))
    notes(s, "Judges weight 'Building with AI agents' at 25% — point them to docs/BUILD_LOG.md. "
             "Close with the ask: a pilot with 10 Ilorin creators.")

    pptx_path = OUT / "NaijaScribe_slides.pptx"
    prs.save(pptx_path)
    print("wrote", pptx_path)

    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(OUT), str(pptx_path)],
            check=True, capture_output=True, timeout=180,
        )
        print("wrote", OUT / "NaijaScribe_slides.pdf")
    else:
        print("LibreOffice not found — open the PPTX and export to PDF manually")


if __name__ == "__main__":
    build()

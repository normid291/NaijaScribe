# Submission — copy-paste card

Everything you need to paste on Saturday. Character counts checked (Python `len`)
and ≤ the limits.

## Title (≤ 80 chars) — 66 chars

```
NaijaScribe — local-language captions & content agent for creators
```

## Description (≤ 600 chars) — 536 chars

```
NaijaScribe turns a Yoruba, Hausa, Igbo or Pidgin voice note or video into clean captions, English or target-language translation (Yoruba, Hausa, Igbo, Pidgin; experimental text-only Nupe), platform-specific captions + hashtags for TikTok, Instagram, YouTube Shorts, X and WhatsApp, and a 7-day posting plan. Built on Tok234 (Tala Labs), a 141 MB offline Nigerian speech model built for budget phones, plus a DeepSeek agent that repairs transcription, detects language and writes the content. Prototype: github.com/normid291/NaijaScribe
```

## Links

- Repo: https://github.com/normid291/NaijaScribe
- Slides PDF: `docs/NaijaScribe_slides.pdf` (5 slides)
- Slides source: `scripts/make_slides.py` → `docs/NaijaScribe_slides.pptx`
- Demo video: **to record** (script: `docs/DEMO_SCRIPT.md`, ≤ 2 minutes)
- Build log: `docs/BUILD_LOG.md` (judges: "Building with AI agents", 25%)

## Final checklist

- [ ] Repo is **public** (`gh repo edit normid291/NaijaScribe --visibility public`)
- [ ] Demo video recorded ≤ 2 min and uploaded
- [ ] `docs/NaijaScribe_slides.pdf` uploaded (5 pages)
- [ ] Title + description pasted (above)
- [ ] Demo safety net ready: `python app.py`, open `http://127.0.0.1:5000`, click
      **Yorùbá sample** (works with no microphone; if Wi-Fi fails, `--mock` still shows text)
- [ ] Phone hotspot ready in case the venue Wi-Fi drops the LLM call

# Final submission — 5 slides (PDF, max 5)

**Built deck:** `docs/NaijaScribe_slides.pdf` (source: `scripts/make_slides.py`
→ `docs/NaijaScribe_slides.pptx`). Edit the script and re-run to regenerate.
The outline below is the original plan; the generated deck follows it.

---

## Slide 1 — Title + one line
**NaijaScribe** — local-language captions & content agent for Nigerian creators.
- Faiz-Ahmad · Kwara AI Summit 2.0 AI Hackathon · Create track
- One-liner: *"Whisper can't hear us. This can — offline, built for budget phones."*
- Small: repo link.

## Slide 2 — The problem (Impact, 25%)
- Creators lose reach because content is English-only.
- Mainstream tools ignore our languages: Whisper = no Igbo/Nupe; ~89% WER on Yoruba/Hausa.
- Yoruba/Hausa/Pidgin captions are typed by hand, one post at a time.
- **Who has it:** Ilorin creators — musicians, comedians, traders, wedding
  videographers — who already publish in Yoruba but can't caption.

## Slide 3 — What it does + the tech (Innovation, 20%)
- Voice note/video → captions + subtitles + translation + hashtags + week plan.
- Pipeline diagram: **Tok234 (offline Nigerian ASR) → LLM cleanup/agent → captions/calendar**.
- Why it's new: uses Nigeria's own model (Tala Labs, Dec 2026) + an agent repair
  layer. Not a wrapper of an American model that mangles our languages.
- **Screenshot** of the output.

## Slide 4 — Evidence (Feasibility, 15%)
- The WER comparison table/bars: **Tok234 19.9% vs Whisper 89.1% (clean, mean of 4
  languages); 37.4% vs 122% (noisy call)** — vendor-reported.
- Runs offline on the laptop today; 141 MB Mini is designed for budget phones
  (not yet tested on a phone).
- Works today on public read-speech sample clips (Yorùbá/Pidgin/Hausa/Igbo) —
  a real phone voice note is the next test.
- Scope: Pidgin/Hausa/Yoruba/Igbo now; **Nupe is the next step** (no model covers it yet).

## Slide 5 — How I built it with an agent + what's next (25% + close)
- The agent built the wrapper, the cleanup prompt, the calendar logic — I tested
  each step and fixed the tone-mark and name errors myself (link the build log).
- Next: record more data, add Nupe, package as a phone app for creators.
- Ask: **support to pilot with 10 Ilorin creators.**

---

### Speaker notes to have ready (they may ask)
- "Is it accurate?" — best open Nigerian model; on **clean audio** differences
  between the top models are small, the big win is **noisy calls and Pidgin**.
- "Why not just use Whisper?" — Igbo/Nupe unsupported; ~89–122% WER.
- "Can it scale / commercialise?" — the model is research-licensed; for a product
  there's a commercially licensed version (Tala Labs) to license.
- "What about Nupe?" — honest gap; the plan is fine-tuning on NgV/NaijaVoices data.

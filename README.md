# NaijaScribe

**Local-language captions & content agent for Nigerian creators.**

Built for the **Kwara AI Summit 2.0 AI Hackathon** (18–19 Dec 2026, Ilorin Innovation Hub).
Track: **Create: AI for the Creative Economy**.

> Drop in a short video or voice note → get accurate local-language captions and
> subtitles, an English or target-language translation (Yorùbá/Hausa/Igbo/Pidgin;
> experimental text-only Nupe), platform-specific captions + hashtags (TikTok,
> Instagram, YouTube Shorts, X, WhatsApp Status), and a 7-day posting plan.

The insight: mainstream tools ignore our languages. Whisper supports **no Igbo or
Nupe**, and scores ~90–120% word-error on Yoruba and Hausa — i.e. useless. NaijaScribe
is built on **Tok234**, a Nigerian speech model (Tala Labs, Dec 2026) that handles
Pidgin, Hausa, Yoruba, Igbo and Nigerian English, code-switching and noisy phone calls,
and runs **offline on a budget phone**. An LLM layer then repairs and formats the output.

![NaijaScribe web UI](docs/assets/ui_full.jpg)

---

## ⚠️ Read this first

- **Licence:** Tok234 is **CC BY-NC-SA 4.0 — non-commercial research only.** Fine for the
  hackathon and a pilot. For a product, email `info@talaresearch.com` about a
  commercially licensed version. Cite Tala Labs / Tok234 and its upstream (SBPN by
  Ogun et al., Parakeet-TDT by NVIDIA) in anything you publish.
- **Scope honesty:** Tok234 covers Pidgin, Hausa, Yoruba, Igbo, Nigerian English.
  **It does not cover Nupe.** Don't claim it does. Say Nupe is the known next step.
- **Build rule:** you may plan here, but the actual prototype must be **built during
  the hackathon**. This repo is the scaffold + notes, not the finished project.

---

## What's in here

```
NaijaScribe/
├── src/
│   ├── config.py        # model dirs + LLM settings
│   ├── tok234_live.py   # VENDORED reference classes from Tala Labs (do not edit)
│   ├── transcribe.py    # wraps Tok234MiniLive/Tok234Live + mock fallback
│   ├── cleanup.py       # LLM: repair text, translate, write captions + calendar
│   └── pipeline.py      # CLI that ties it together:  python -m src.pipeline clip.wav
├── app.py               # Flask web UI (demo surface)
├── templates/index.html # the UI
├── scripts/
│   ├── fetch_models.sh  # download Tok234 from Hugging Face
│   └── make_slides.py   # builds docs/NaijaScribe_slides.pptx + .pdf
├── data/sample/         # public test clips + transcripts (offline demo safety net)
├── docs/
│   ├── BUILD_LOG.md     # ← keep this during the hackathon. 25% of the score.
│   ├── BENCHMARKS.md    # Whisper vs Tok234 table + local measured results
│   ├── DEMO_SCRIPT.md   # 2-minute final demo video script
│   ├── SLIDES.md        # 5-slide outline
│   ├── SUBMISSION.md    # ready-to-paste title + description + checklist
│   ├── NaijaScribe_slides.pdf  # final 5-slide deck
│   └── assets/          # UI screenshots
├── .env.example         # copy to .env and add your API key
└── requirements.txt
```

---

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then put your LLM API key in .env
bash scripts/fetch_models.sh  # downloads Tok234 Mini (+ Large)
```

**LLM settings:** any OpenAI-compatible endpoint works. For river.ai the exact
model ID is `deepseek-ai/DeepSeek-V4.1-Flash-1214` (the bare name returns 404 —
the provider prefix is required; check `/v1/models` if unsure):

```bash
LLM_BASE_URL=https://api.river.ai/v1
LLM_MODEL=deepseek-ai/DeepSeek-V4.1-Flash-1214
```

Without a key, `cleanup_result` falls back to canned sample text; Tok234
transcription still runs for real.

**Do the setup tonight / before you leave.** The single biggest day-one risk is the
model not loading on the lab machine or the network being bad. Prove it works locally
first, then it works in the lab.

## Run

```bash
# Web UI (recommended for the demo) — open http://127.0.0.1:5000
python app.py

# CLI
python -m src.pipeline data/sample/sample_pcm.wav --lang pcm
python -m src.pipeline data/sample/sample_pcm.wav --lang pcm --size large
python -m src.pipeline data/sample/sample_pcm.wav --lang pcm --mock   # no models/network
```

Outputs land in `out/`: cleaned transcript, English translation, optional target
translation (`--target-lang en|yo|ha|ig|pcm|nupe`), platform-specific captions +
hashtags (TikTok, Instagram, YouTube, X, WhatsApp), and a 7-day platform-aware
posting plan.

---

## The pipeline

```
audio/video ──ffmpeg──► 16 kHz mono ──► Tok234 ──► raw text (no punctuation, lower-case)
                                                      │
                                                      ▼
                             LLM cleanup stage (the agent)  ──►  punctuated, cased,
                             fixes names/numbers/tone marks,      tone-marked captions
                             translates EN ⇄ local + target,      5 platform captions
                             writes per-platform captions +       + hashtags, 7-day
                             hashtags + 7-day calendar            platform plan
```

The **LLM cleanup stage is where the AI agent visibly does the work** — that's what
judges score under "Building with AI agents" (25%). Log it.

---

## What has been tested (and what hasn't)

**Tested:**
- Public **read-speech dataset clips** in Yorùbá, Pidgin, Hausa and Igbo
  (`data/sample/`, sources listed in `data/sample/README.md`).
- Formats via ffmpeg: WAV, FLAC, MP3, M4A (AAC), OGG (Opus — WhatsApp voice-note
  format), MP4 and MOV. The test videos were **synthetic colour frames with the
  sample audio muxed in**, not phone-recorded videos.
- Real river.ai LLM cleanup on all four languages; auto-detect via the LLM.
- **Platform-specific captions + hashtags** returned for TikTok, Instagram,
  YouTube Shorts, X and WhatsApp Status, and a 7-day plan with platform + format
  per day (verified via the live API).
- **Translation directions:** local → English (all four languages) and
  English → Yorùbá / Hausa / Igbo / Pidgin / Nupe (text translation via the LLM;
  tested on an English transcript). **Nupe is experimental and text-only**: there
  is no Nupe ASR, and the Nupe output has not been checked by a native speaker —
  do not treat it as production-quality.
- One **real, non-dataset user recording** (15.2 s Yorùbá/English FLAC): it
  exposed a FLAC unknown-length-header bug in `soundfile`, fixed by falling back
  to ffmpeg decode; after the fix the raw transcript, LLM cleanup, translation,
  platform captions and 7-day plan all came out correctly.
- **Tok234 Large (8-bit ONNX, 922 MB)** after download: first model load ~15 s,
  then faster; on the Pidgin sample it correctly produced **`sanusi`** (Mini
  had `sanocy`) and `with` for `wit`. Real 15 s FLAC: ok, detected Yoruba,
  ASR 22.6 s (first/cold run), LLM cleanup + translation + platforms + 7-day
  plan. Mini remains the default because it is much faster.
- Failure paths (corrupt audio, missing Large weights, LLM unreachable),
  concurrent requests, CLI `--mock`, and the browser UI.

**Not tested yet:**
- A **real phone-camera video** (video uploads were synthetic colour frames
  with sample audio; the ffmpeg format path is covered) and a live WhatsApp
  voice note recorded and uploaded from a phone. The format paths are covered
  by transcodes, but record one before the stage demo if you can.

---

## Final submission checklist (Sat 19 Dec, before the deadline)

- [ ] Working prototype / code link (make this repo **public** by then)
- [ ] Demo video, **max 2 minutes** (see `docs/DEMO_SCRIPT.md`)
- [x] 5 slides as a PDF → `docs/NaijaScribe_slides.pdf` (rebuild: `scripts/make_slides.py`)
- [x] Title (66 chars) + description (≤600 chars) → `docs/SUBMISSION.md`
- [ ] No personal data of others in code, video or slides (use sample/test data)

Full paste-ready card: [`docs/SUBMISSION.md`](docs/SUBMISSION.md).

## Judging weights (build to these)

| Criterion | Weight | How NaijaScribe scores it |
|---|---|---|
| Impact | 25% | Nigerian creators locked out of local-language reach |
| Building with AI agents | 25% | Keep `docs/BUILD_LOG.md` — prompts, mistakes, fixes |
| Innovation | 20% | "Whisper can't; a Nigerian model that runs offline can" |
| Feasibility | 15% | Runs offline on a laptop today; Mini designed for budget phones |
| Presentation | 15% | 2-min demo + 5 slides |

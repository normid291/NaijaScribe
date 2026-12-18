# NaijaScribe

**Local-language captions & content agent for Nigerian creators.**

Built for the **Kwara AI Summit 2.0 AI Hackathon** (18–19 Dec 2026, Ilorin Innovation Hub).
Track: **Create: AI for the Creative Economy**.

> Drop in a short video or voice note → get accurate local-language captions and
> subtitles, an English translation, platform-ready captions + hashtags, and a
> week's posting plan.

The insight: mainstream tools ignore our languages. Whisper supports **no Igbo or
Nupe**, and scores ~90–120% word-error on Yoruba and Hausa — i.e. useless. NaijaScribe
is built on **Tok234**, a Nigerian speech model (Tala Labs, Dec 2026) that handles
Pidgin, Hausa, Yoruba, Igbo and Nigerian English, code-switching and noisy phone calls,
and runs **offline on a budget phone**. An LLM layer then repairs and formats the output.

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
├── scripts/
│   └── fetch_models.sh  # download Tok234 from Hugging Face
├── data/sample/         # test clips + pre-written transcripts (offline demo safety net)
├── docs/
│   ├── BUILD_LOG.md     # ← keep this during the hackathon. 25% of the score.
│   ├── BENCHMARKS.md    # Whisper vs Tok234 table for your slides
│   ├── DEMO_SCRIPT.md   # 2-minute final demo video script
│   └── SLIDES.md        # outline of the 5-slide final submission
├── .env.example         # copy to .env and add your API key
└── requirements.txt
```

---

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then put your LLM API key in .env
bash scripts/fetch_models.sh  # downloads Tok234 (run this BEFORE the hackathon)
```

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

Outputs land in `out/`: cleaned transcript, English translation, caption + hashtags,
and `content-calendar.json`.

---

## The pipeline

```
audio/video ──ffmpeg──► 16 kHz mono ──► Tok234 ──► raw text (no punctuation, lower-case)
                                                      │
                                                      ▼
                             LLM cleanup stage (the agent)  ──►  punctuated, cased,
                             fixes names/numbers/tone marks,      tone-marked captions
                             translates to English, writes
                             captions + hashtags + calendar
```

The **LLM cleanup stage is where the AI agent visibly does the work** — that's what
judges score under "Building with AI agents" (25%). Log it.

---

## Final submission checklist (Sat 19 Dec, before the deadline)

- [ ] Working prototype / code link (make this repo **public** by then)
- [ ] Demo video, **max 2 minutes** (see `docs/DEMO_SCRIPT.md`)
- [ ] Up to **5 slides as a PDF** (see `docs/SLIDES.md`)
- [ ] Title (≤80 chars) + description (≤600 chars) — reuse the application text
- [ ] No personal data of others in code, video or slides (use sample/test data)

## Judging weights (build to these)

| Criterion | Weight | How NaijaScribe scores it |
|---|---|---|
| Impact | 25% | Nigerian creators locked out of local-language reach |
| Building with AI agents | 25% | Keep `docs/BUILD_LOG.md` — prompts, mistakes, fixes |
| Innovation | 20% | "Whisper can't; a Nigerian model that runs offline can" |
| Feasibility | 15% | Works offline, runs on a cheap phone, clear path to scale |
| Presentation | 15% | 2-min demo + 5 slides |

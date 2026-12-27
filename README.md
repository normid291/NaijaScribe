# NaijaScribe

**Local-language captions & content agent for Nigerian creators.**

Built for the **Kwara AI Summit 2.0 AI Hackathon** (18–19 Dec 2026, Ilorin Innovation Hub).
Track: **Create: AI for the Creative Economy**.

> **Deployment status (27 Dec 2026):** The hosted AWS demo has been shut down and its
> cloud resources cleaned up. The source code, infrastructure templates and docs
> remain here so anyone can run NaijaScribe locally or redeploy it.

> Drop in a short video or voice note → get accurate local-language captions and
> subtitles, an English or target-language translation (Yorùbá/Hausa/Igbo/Pidgin;
> experimental text-only Nupe), platform-specific captions + hashtags (TikTok,
> Instagram, YouTube Shorts, X, WhatsApp Status), and a 7-day posting plan.

The insight: mainstream tools ignore our languages. Whisper supports **no Igbo or
Nupe**, and scores ~90–120% word-error on Yoruba and Hausa — i.e. useless. NaijaScribe
is built on **Tok234**, a Nigerian speech model (Tala Labs, Dec 2026) that handles
Pidgin, Hausa, Yoruba, Igbo and Nigerian English, code-switching and noisy phone calls,
and runs **offline on a budget phone**. An LLM layer then repairs and formats the output.

![NaijaScribe landing page](docs/assets/ui_top.jpg)
![NaijaScribe content kit](docs/assets/ui_full.jpg)
![NaijaScribe subtitled video workspace](docs/assets/ui_video.jpg)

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
│   ├── transcribe.py    # wraps Tok234MiniLive/Tok234Live + mock fallback + timed Large path
│   ├── cleanup.py       # LLM: repair text, translate, write captions + calendar
│   ├── subtitles.py     # FFmpeg preflight/probe, batch translation, SRT/ASS, libass burn-in
│   ├── video_jobs.py    # background subtitle jobs, validation, edit + render, cleanup
│   └── pipeline.py      # CLI that ties it together:  python -m src.pipeline clip.wav
├── assets/fonts/        # bundled Noto Sans Regular/Bold + OFL licence (Yorùbá/Igbo/Hausa glyphs)
├── app.py               # Flask web UI (demo surface) + subtitled-video API
├── templates/index.html # the UI (Content kit + Subtitled video tabs)
├── static/video.js      # Subtitled Video workspace logic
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

# Subtitled video needs system FFmpeg with libass, libx264 and AAC (not a pip package)
sudo apt update && sudo apt install -y ffmpeg fonts-noto-core
ffmpeg -version | grep libass && ffmpeg -filters | grep -E ' ass | subtitles '
```

Fonts are already bundled in `assets/fonts/` (Noto Sans, SIL OFL 1.1), so the
video burn-in does not depend on the host's font setup.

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

### Subtitled video

Open the **Subtitled video** tab in the web UI:

1. Upload an MP4/MOV/MKV/WebM/M4V/AVI with speech and choose **Yorùbá, Hausa,
   Igbo or Nigerian Pidgin** as the subtitle language, plus position
   (bottom/top/middle) and a background box toggle.
2. A background job runs **Extracting audio → Transcribing (Tok234 Large, with
   timestamps) → Translating (batched, context-aware, one line per segment) →
   Review**. Progress is polled; the request is not blocked.
3. Edit translation text, start/end times, add/remove lines (non-overlapping,
   within the video duration), then press **Burn subtitles**.
4. Download the rendered MP4 (H.264 + AAC, original resolution/audio, libass
   burn-in, portrait safe margin ~19% from the bottom) and the matching `.srt`.

Limits default to **200 MB / 5 minutes** and are configurable with
`NAIJASCRIBE_MAX_VIDEO_MB` and `NAIJASCRIBE_MAX_VIDEO_SECONDS`. Jobs are
in-memory with per-job temp folders under `out/video_jobs/`; temp files are
removed after render or error and old job folders are cleaned on startup.
`GET /api/video/health` reports FFmpeg/libass/libx264/AAC/font readiness and the
install hint when something is missing. The browser tab and the live API cover
this flow; see the tested/untested lists below for the exact coverage.

---

## Honest limits of the video feature

- **Input language coverage is Tok234's, not “any language”.** Tok234 handles
  English (Nigerian), Pidgin, Yorùbá, Hausa and Igbo (plus code-switching). It
  does **not** support French or arbitrary languages — those need a different
  ASR model. The pipeline is generic, but the bundled ASR is not.
- **Existing in-frame captions cannot be painted out.** Use the top/middle
  position or the background box to avoid covering them.
- **Local Flask process, in-process threads, local disk.** Suitable for a
  laptop/demo and a long-running container. Serverless hosts with short request
  timeouts (Vercel/Lambda) are not suitable for multi-minute ASR + FFmpeg
  renders, and in-memory jobs are lost on restart.
- **CPU rendering.** FFmpeg `libx264` re-encodes the whole video; long/HD clips
  will take noticeably longer than the short samples tested. No GPU encoding.
- **No speaker-facing proofreading.** Translations are LLM output; always review
  the editable lines before burning, especially names and tone marks.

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
- **Subtitled video (synthetic clips, live API + browser UI):**
  - Preflight `/api/video/health`: FFmpeg 6.1.1, libass, `ass` filter, libx264
    and AAC detected; bundled Noto Sans fonts present and cover tested Yorùbá,
    Igbo and Hausa special characters.
  - Landscape 640×360 MP4 (Yorùbá audio): timed transcription → Hausa
    translation → edited cue → render → MP4/SRT downloads; output stayed
    H.264/AAC 640×360, 8.0 s, and an extracted frame showed the edited
    Hausa line with no missing-glyph boxes.
  - Portrait 720×1280 MOV (Pidgin audio): Igbo bottom subtitles with outline
    (box off) and Yorùbá top subtitles with box; output stayed H.264/AAC
    720×1280, ~4.1 s, had no missing-glyph boxes, and the top variant did not
    collide with a bottom platform UI zone. Vertical layout automatically uses
    a narrower line width so libass stays within 2 lines.
  - Browser flow: tab switch, file pick, background progress states,
    review rows, add/remove line, invalid edit rejected (end ≤ start,
    overlaps rejected in app code), manual newline preserved in SRT/ASS,
    burn progress → final preview (`readyState=4`, 640×360) + download links,
    zero console errors. Download endpoints verified with `curl` (MP4
    `Content-Type`/`Content-Disposition`, SRT UTF-8, HTTP range preview 206).
  - Error paths: unsupported extension, corrupt/fake MP4, missing audio track,
    silent audio (no speech detected), unsupported language, unknown job
    (all clear JSON errors); failed job's temp folder is deleted; finished
    job folder keeps only `output.mp4`.
  - Live API translation for the short clips produced Yorùbá, Hausa and Igbo
    lines; manual Line-break preservation verified after the fix.
  - **Real longer narrated video:** `Blood-Flow-through-SnapYT.App.mp4`
    (131.5 s, 640×360, stereo English audio) → Nigerian Pidgin, bottom
    background box. Pipeline detected `en`, produced 33 readable Pidgin cues
    (≤2 lines each, natural Pidgin such as “Wetin valves dey do na…”), rendered
    H.264/AAC at 640×360 with stereo audio preserved, and kept only the final
    MP4 after cleanup. Extracted frames at 3 s / 60 s / 120 s showed legible
    boxed subtitles with safe bottom margin and no missing-glyph boxes.
    Timing on this machine: ~90 s transcription (Tok234 Large), ~10 s
    translation, ~18 s render, ~2 min end-to-end; server log clean.
  - Found and fixed a real bug only this longer clip triggered: the context
    hand-off between translation batches unpacked translated dicts as pairs
    (`ValueError: too many values to unpack (expected 2)`); short clips stayed
    in one batch and never hit it. Batches now receive explicit
    `(source, translation)` context pairs.

**Not tested yet:**
- A **real phone-camera video** (video uploads were synthetic colour frames
  with sample audio; the ffmpeg format path is covered) and a live WhatsApp
  voice note recorded and uploaded from a phone. The format paths are covered
  by transcodes, but record one before the stage demo if you can.
- **Subtitled video gaps:** French or other non-Tok234 input speech (not
  supported by the ASR); near-limit 200 MB / full 5-minute videos or HD renders
  (a 131.5 s 640×360 clip took ~2 min end-to-end; expect 5 min to take several
  minutes more); concurrent render jobs; server restart mid-job (jobs are
  in-memory); real phone orientation/rotation metadata beyond the one portrait
  sample; fonts beyond the Noto Sans/punctuation samples tested.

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

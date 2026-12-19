# Build log — NaijaScribe

**Judges score "Building with AI agents" at 25%.** This file is your evidence.
Fill it in *as you go* during the hackathon — not from memory afterwards.
One short entry per meaningful step. Screenshots of prompts help; paste the text.

Tip: every entry answers three things — what you asked the agent, what it
produced, and what you checked / fixed yourself.

---

## Template

### <time or step name>
- **Goal:**
- **Agent + tool used:** (e.g. OpenCode + Claude/GPT, which model)
- **Prompt (or a summary):**
- **What it produced:**
- **What I checked / tested:**
- **What I fixed or decided myself:**
- **Time lost / gotchas:**

---

## Entries

### Fri 18 Dec — Setup: model wiring
- **Goal:** get Tok234 Mini transcribing real speech on the laptop.
- **Agent + tool used:** OpenCode (DeepSeek-V4.1-Flash-1214 on river.ai).
- **Prompt (summary):** wire up Tok234 Mini, prove it loads and decodes.
- **What it produced:** a wrapper around the Tala Labs reference classes
  (`src/tok234_live.py` vendored, `src/transcribe.py` wraps
  `Tok234MiniLive` / `Tok234Live`), correct filenames in `src/config.py`.
- **How it was verified (agent-run checks, then reviewed):**
  - first hand-rolled sherpa-onnx setup was replaced with the model repo's own
    reference `tok234_live.py` after finding it shipped in `models/code/`.
  - `scripts/fetch_models.sh` initially called `huggingface-cli` (not
    installed) — fixed to use `huggingface_hub` Python API and added it to
    `requirements.txt`.
  - smoke test on a synthetic tone returned empty text (no crash, no
    parameter mismatch).
- **What I fixed or decided myself:** defaulted to Mini (141 MB) after asking;
  Mini's measured decode on 2 threads was 2.2 s vs 5.9 s on 4 threads.
- **Time lost / gotchas:** ~20 min on the missing `huggingface-cli` and slow
  model download.

### Fri 18 Dec — Real speech validation
- **Goal:** prove the ASR works on real Nigerian-language speech.
- **What the agent did:** fetched one public clip each from
  `asr-nigerian-pidgin/nigerian-pidgin-1.0` (validation row 0) and
  `thisniyi/yoruba-speech-project-v2` (train row 0) via the HF datasets-server
  row API (avoids 150–470 MB parquet downloads).
- **Result (Tok234 Mini, single clips):**
  - Pidgin ref `sanusi reveal am for one interview with financial times`
    → hyp `sanocy reveal am for one interview with financial times`
    (1/9 word substitution = **11.1% WER**; the miss is a name).
  - Yoruba ref `pàtàkì ni igba ọgbẹlẹ nígbàtí iṣẹ oko din kù`
    → hyp `pàtàkì nígbà ọ̀gbẹlẹ̀ nígbà tí iṣẹ́ oko dínkù` — content words
    all correct; differences are token spacing/merging (`ni igba`/`nígbà`,
    `nígbàtí`/`nígbà tí`, `din kù`/`dínkù`) and tone marks.
- **Checked:** on the same clip, model load was ~7.5 s and decode ~2.2 s; added
  recognizer caching in `src/transcribe.py` → repeat requests ~2.0 s with
  identical output.

### Fri 18 Dec — Web UI + real LLM cleanup
- **Goal:** demo surface (Flask) + real DeepSeek cleanup/translate/caption/plan.
- **What it produced:** `app.py` + `templates/index.html` (upload, language,
  Mini/Large, sample buttons); `/api/process` and `/api/sample`.
- **How it was verified (agent-run checks):**
  - `GET /` 200; `/api/sample` for Pidgin and Yoruba returns real Tok234
    transcripts plus real LLM output (`llm_used: true`).
  - river.ai model ID needed the provider prefix:
    `deepseek-ai/DeepSeek-V4.1-Flash-1214` (bare name returned 404;
    verified via `/v1/models`).
  - saw one transient DNS failure on a live call → added `max_retries=4`,
    timeout 60 s to the OpenAI client.
- **What the LLM got wrong:** kept `Sanocy` instead of `Sanusi` on the Pidgin
  clip — it stayed conservative about guessing a proper noun even after the
  prompt was tightened to allow context-clear name fixes. Left as-is rather
  than risk hallucinating a name; noted for the demo.
- **What I fixed or decided myself:** added Yoruba sample to the UI; kept Pidgin
  as a second one-click sample.

### Fri 18 Dec — UI redesign + breadth tests
- **Goal:** make the demo UI presentable and test the remaining languages and formats.
- **What the agent did:** rebuilt `templates/index.html` (hero, stats, drag-and-drop,
  audio player, pipeline stepper, loading animation, result cards, copy-caption
  button); added `/api/sample_audio/<which>` to serve sample clips.
- **How it was verified (agent-run checks):**
  - clicked the Yorùbá sample in the real browser → full result rendered with
    audio player, raw/cleaned transcript, translation, caption + hashtags, 7-day plan;
  - fetched Hausa + Igbo clips from `McGill-NLP/NaijaS2ST` (row 0 each) and ran
    Mini on them (results in `docs/BENCHMARKS.md`);
  - encoded the public sample clips as MP3 and a **ffmpeg colour-frame MP4**
    (not a real phone video) and submitted with `lang=auto` → transcripts, LLM
    resolved `yo`;
  - concatenated three public clips to 25.8 s → transcribed in 6.6 s.
- **What broke / what I fixed:** Mini's language tag guessed `en` on the Hausa
  clip; changed `auto` mode to let the LLM detect the language from the
  transcript (verified: auto + Hausa raw text → detected `Hausa`). CV/name
  mistakes remain (`Sanocy`↔`Sanusi`, `Bujumbura`→`jumbari`) — noted honestly,
  not hard-coded.
- **Artifacts:** `docs/NaijaScribe_slides.pdf` (5 slides, built by
  `scripts/make_slides.py`), `docs/SUBMISSION.md` (title 66 / description 425
  chars), UI screenshots in `docs/assets/`.

### Fri 18 Dec — Full QA pass (no-issues check)
- **Goal:** make sure nothing breaks on stage: video, uploads, concurrency,
  failure paths, secrets, remote repo.
- **Honest scope of the test media:** the audio clips are **public read-speech
  dataset recordings**, not spontaneous phone voice notes. The test "videos"
  are **synthetic solid-colour frames generated by ffmpeg with that sample
  audio muxed in** (H.264/AAC) — they exercise the video/ffmpeg upload path,
  but they are **not real phone-recorded videos**. A real WhatsApp/m4a voice
  note or phone camera video has **not** been tested yet.
- **What the agent tested:**
  - ffmpeg-generated H.264/AAC **MP4** (Yorùbá sample audio) and **MOV** (Pidgin
    sample audio) submitted via `/api/process` and through the page's file-input
    change handler (a JS-injected `File`; the OS file picker was not clicked) →
    transcript, cleaning, caption and 7-day plan rendered (`detected: yo` on auto).
  - Phone-style transcodes of the Pidgin sample: **OGG/Opus** (WhatsApp voice
    note) and **M4A/AAC** (iPhone) both uploaded with `lang=auto` → correct
    Pidgin transcript, detected `pcm`, LLM used.
  - Two simultaneous `/api/sample` requests → both succeeded. Added a decode
    lock around the shared cached recognizer for thread safety.
  - Failure paths: corrupt WAV → clear `ok:false` transcribe error; `size=large`
    without weights → explicit missing-files message; no file → 400; bad sample
    name → 400; LLM unreachable → HTTP 200 with the real raw transcript and
    `llm_used:false` instead of a crash.
  - CLI `--mock` and real Mini pipeline both run; `py_compile` clean.
  - Repo hygiene: `.env` untracked and absent from history; no key patterns in
    tracked files.
- **Online:** `gh repo view` confirms `normid291/NaijaScribe` (private, branch
  `master`), slides PDF present on GitHub; README + all links track.

### Fri 18 Dec — Real user recording (FLAC bug found & fixed)
- **Goal:** run a real, non-dataset recording through the full pipeline.
- **Input:** the user's own recording, `/home/normid/Music/Recording 2.flac`
  (15.15 s, 44.1 kHz stereo FLAC, Yorùbá with English code-switching; header
  reports unknown length). This is a real user recording, not a dataset clip.
  It is **not committed** to the repo (not ours to publish).
- **What broke:** `soundfile.read` raised `ValueError: array is too big` /
  `LibsndfileError` because the FLAC header has no length; `ffprobe` also shows
  `duration=N/A`. So the real-world case the dataset clips didn't cover broke
  the loader.
- **Fix (`src/transcribe.py`):** `_load_audio_16k_mono` now tries soundfile for
  `.wav`/`.flac`, and on any failure falls back to `_ffmpeg_decode()` (ffmpeg →
  mono 16 kHz WAV), which decodes this file correctly. Temp file now cleaned up.
- **Verified after fix:**
  - Raw Tok234 Mini transcript (5.1–5.9 s): `ẹ̀ka lọ níbí yìí nǹkan tí a fẹ́ ṣe ni
    pé a fẹ́ bí ó di ai 2 tó wọ́n máa ṣe àwọn caption nǹkan tá a ń wò ká máa gbé
    jáde fún wa kó ta fi ń ṣe nìyẹn` (language guess `yo`).
  - river.ai LLM (6.2–6.6 s): auto-detected **Yorùbá**, cleaned the text, wrote
    English translation, caption, hashtags and a 7-day plan.
  - Live `/api/process` upload of the real file: `ok: true`, `lang: yo`, ASR
    5.09 s, LLM 6.58 s, 7 calendar days, no server errors.
- **What it still showed:** a couple of disfluencies/code-switch fragments
  (`ai 2`, `ẹ̀ka lọ`) are cleaned only partially — the LLM does not invent
  missing context. Honest limitation, not hidden.

### Fri 18 Dec — Brief gap check: platform captions, bidirectional translation, Nupe
- **Trigger:** review against the track brief ("transcribes, translates (Yoruba ⇄
  English, Hausa, Nupe), writes platform-specific captions/hashtags, drafts a
  week's posting schedule"). The first build only had one generic caption and
  source → English translation, with no Nupe at all.
- **What changed (agent-built, then verified):**
  - `src/cleanup.py` prompt/JSON schema now returns `captions` for **TikTok,
    Instagram, YouTube Shorts, X, WhatsApp Status** (caption + hashtags each).
  - Added `target_lang` (`en|yo|ha|ig|pcm|nupe`) through CLI, API and UI, so
    translation works local → English and English → Yorùbá/Hausa/Igbo/Pidgin/Nupe.
  - 7-day calendar entries now include `platform` and `format` per day.
  - Updated mock fallback, CLI markdown/JSON output, Flask routes, and UI
    (translate-into selector, translation card, per-platform caption cards with
    copy buttons, platform-aware calendar).
- **Verified:**
  - Live API Yorùbá sample → 5 platform captions + 7-day plan with platforms;
    `target_lang=nupe` returns a Nupe translation field.
  - English transcript → Yorùbá, Hausa and Nupe translations via the LLM; all 5
    platform captions and 7 calendar days returned.
  - CLI `--mock --target-lang yo` and `--target-lang` flags work; `py_compile`
    clean; server returns `id="targetLang"` and `id="platforms"` in the HTML.
- **Follow-up UI QA (Mini):** browser re-test showed all 5 platform cards, the
  Hausa translation card and the 7-day platform calendar render correctly.
  Fixed two issues found during QA: (1) corrupt audio now returns a clear
  `ValueError: ffmpeg could not decode …` instead of a raw subprocess error;
  (2) the translation card is hidden when the target equals the source language
  (it duplicated the cleaned transcript). Prompt tightened so platform captions
  vary by platform instead of repeating one sentence.
- **Honest caveats:** **Nupe has no ASR** (Tok234 doesn't cover it) and the Nupe
  text output is experimental, unverified by a native speaker and visibly rough.
  English → local translation was tested on a text transcript, not through an
  English audio clip (no English sample clip was recorded).

### Fri 18 Dec — Tok234 Large model download + integration
- **What happened:** user asked to download the Large 8-bit ONNX model
  (`Ray-Tala/Tok234`, `tok234-int8/*`, 880 MB on disk / 922 MB nominal). After
  the download finished, the first Large run crashed with
  `AttributeError: 'Tok234Live' object has no attribute 'chunk'`.
- **What broke:** `_large_instance()` builds the reference `Tok234Live` object
  via `object.__new__` to reuse a cached recognizer, but copied only the
  recognizer and phrase fields — not `chunk`, `left`, `right`, which the
  reference `__init__` computes from its window defaults (4 s / 2 s / 1 s).
  This path had never been exercised because the weights weren't downloaded.
- **Fix:** compute `chunk`, `left`, `right` in `_large_instance()` with the same
  formula/defaults as `Tok234Live.__init__`.
- **Verified after fix (Mini untouched):**
  - CLI `transcribe(..., size="large")`: Yoruba sample 15.2 s cold / 8.5 s warm;
    Pidgin sample 2.5 s; language tags `yo` / `pd`.
  - Live API `size=large` Pidgin sample: `ok:true`, ASR 9.0 s, raw
    `sanusi reveal am for one interview wit financial times` — **fixes the
    `Sanocy`/`Sanusi` miss** seen with Mini; LLM cleaned `Sanusi` and
    `Financial Times`; 5 platform captions + 7-day plan.
  - Live API real FLAC with `size=large`: `ok:true`, detected Yoruba, ASR 22.6 s
    (first run), LLM 6.8 s, full content kit returned.
  - Server log clean; Mini default still working.

### Fri 18 Dec — Subtitled video output with burned-in local-language subtitles
- **Ask:** turn a video's speech into translated subtitles burned into the
  video in a chosen Nigerian language (Yorùbá, Igbo, Hausa or natural Nigerian
  Pidgin), with editable subtitle lines, `.srt` + `.ass`, background job
  progress, and MP4/SRT downloads.
- **Pre-coding checks:** FFmpeg 6.1.1 with `--enable-libass`, `ass`/`subtitles`
  filters, libx264/AAC and ffprobe already installed; Noto Sans covers ẹ/ọ/ṣ
  (with tone marks), ị/ọ/ụ/ṅ and ɓ/ɗ/ƙ, copied into `assets/fonts/` with the
  OFL licence. No new pip/npm packages needed. Flagged up front that Tok234
  does not support French/arbitrary input languages and that serverless hosts
  fit poorly with multi-minute renders.
- **Timestamp finding:** the Mini path is streaming and its result is only a
  string; Large (`OfflineRecognizer.from_transducer` / `Tok234Live`) returns
  token-level `timestamps`. Smallest change: added `transcribe_timed()` using
  the cached Large recognizer to group tokens into timed phrases; Mini and the
  existing `transcribe()` path are untouched.
- **What changed:**
  - `src/subtitles.py`: media preflight with install hint, ffprobe probe,
    16 kHz mono extraction, batched context-aware LLM translation (exactly one
    translated line per segment, JSON + one retry), readability
    re-segmentation (≤2 lines, width-aware chars/line, ~1–6 s cues, split long
    segments), SRT/ASS writers, FFmpeg libass burn (H.264/AAC, original
    resolution, position + box style, fontsdir passed explicitly).
  - `src/video_jobs.py`: in-memory background jobs (extracting →
    transcribing → translating → review → rendering → done), size/duration
    validation, editable cue validation (non-overlap, bounds), per-job temp
    cleanup, old job cleanup on startup.
  - `app.py`: `/api/video/health`, job create/status/render, MP4 preview +
    MP4/SRT downloads, 413 handler, original filename in probe errors.
  - UI: `Content kit | Subtitled video` switch, video studio, progress card,
    editable subtitle list, final preview + downloads; `static/video.js` and
    `static/app.css` styles.
- **Fixes found while testing:**
  - First portrait render wrapped to 3 visual lines because 42 chars was too
    wide for the 720 px frame; added `layout_for()` (width-based font/margins/
    chars for portrait, height-based for landscape) so cues stay ≤2 lines.
  - `_clean_cues`/`readRows` flattened line breaks, losing manual newlines;
    both now preserve intentional line breaks.
  - Reject overlapping cues in the editor and server instead of drawing two
    lines at once.
  - Job status stayed `transcribing` while translating; now sets `translating`.
  - SRT response had a duplicated charset; fixed to `text/plain`.
- **Verified:** landscape 640×360 synthetic MP4 (Yorùbá audio → Hausa subtitles,
  edited cue, box on) and portrait 720×1280 MOV (Pidgin audio → Igbo outline
  bottom and Yorùbá top boxed) rendered as H.264/AAC at original resolution;
  extracted frames showed correct Yorùbá/Igbo/Hausa glyphs and tone marks with
  no missing-glyph boxes; SRT and MP4 downloads + range preview worked;
  error paths (bad extension, corrupt file, no audio, silent audio, bad
  language, bad edit, unknown job) returned clear errors; failed jobs cleaned
  their folders; browser UI flow edited/added/removed lines and reached the
  final preview with zero console errors.
- **Longer real test (exposed a multi-batch bug):** ran the user's
  `Blood-Flow-through-SnapYT.App.mp4` (131.5 s, 640×360, stereo English voice
  narration) → Nigerian Pidgin, bottom box. First attempt failed with
  `ValueError: too many values to unpack (expected 2)` during translation:
  the batch-context loop in `_translate_batch` did `for src, tr in context`
  but `translate_segments` was passing the list of translated dicts. All
  earlier clips had ≤1 batch, so the loop never ran with non-empty context.
  Fixed by passing an explicit `(source_text, translation)` context list and
  verified with a 7-segment/2-line batch live call.
  - Re-run result: detected `en`; transcription 90 s; translation 10 s → 33
    Pidgin cues; render 18 s → done (total ~120 s). Output H.264/AAC 640×360,
    stereo preserved, 131.5 s. SRT had 33 cues; frames at 3/60/120 s showed
    ≤2-line boxed Pidgin subtitles with safe bottom placement and no missing
    glyphs (sample: “Wetin valves dey do na to make sure blood dey move for
    correct direction…”). Job folder after completion contained only
    `output.mp4`; server log clean.
  - Added traceback logging for unexpected prepare/render exceptions so future
    failures leave a stack in the server log while the user sees a concise
    error.
- **Caveats:** no real phone-camera video tested; French/arbitrary input
  languages unsupported by Tok234; near-limit 200 MB/full 5 min and HD render
  times untested (131 s 640×360 took ~2 min end-to-end); jobs are in-memory
  and lost on restart; existing in-frame captions cannot be removed
  (position/box options only).

### Sat 19 Dec — Demo + submission
- **Goal:** record the ≤2 min demo video and submit.
- **To fill:** what broke on stage / just before, and how I recovered.

---

## Divider of useful one-liners (reuse these)

- "I asked the agent to X; it did Y; I verified Z."
- "The agent was confident but wrong about ___, so I checked ___ against ___."
- "I wrote the ___ myself because the agent kept ___."

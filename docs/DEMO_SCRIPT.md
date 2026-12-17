# 2-minute demo video — script

Total ≤ 120 s. Record on Saturday, but **rehearse the flow Friday night**.
Show a *working prototype*, not slides. Keep a `--mock` run ready in case of network.

Target pace: ~130 words/minute, so you have room for the demo itself.

---

### 0:00–0:15 — The hook (say the problem, fast)
> "Most speech AI doesn't understand Nigeria. Whisper supports no Igbo or Nupe,
> and gets Yoruba and Hausa wrong about nine times out of ten. So creators who
> want to post in our own languages have to type every caption by hand."
**On screen:** the Whisper-vs-Tok234 WER bar chart (one image, 2 s).

### 0:15–0:35 — What NaijaScribe is
> "NaijaScribe is an AI agent that turns a short voice note or video into
> accurate Yoruba captions, an English translation, ready-to-post captions and
> hashtags, and a week's posting plan. It's built on Tok234 — a Nigerian model
> that runs offline on a cheap phone."
**On screen:** your terminal / app, one clip loaded.

### 0:35–1:20 — The live demo (the part that wins)
1. Show the input clip (a short Yoruba/Pidgin voice note).
2. Run: `python -m src.pipeline data/sample/sample_yo.wav --lang yo`
3. Narrate what Tok234 produced (raw, messy) → then what the **agent** fixed
   (punctuation, names, tone marks).
4. Show the output: cleaned transcript, English translation, caption + hashtags,
   and the 7-day calendar.
> "The agent did the cleanup, translation and planning. I checked each step — and
> here's where the model got the name wrong, which I caught and corrected."
**On screen:** the `out/*.md` output.

### 1:20–1:40 — How I worked with the agent (they score this 25%)
> "I directed the agent to build the transcription wrapper, then tested it on
> real clips. It got matron/mama wrong and dropped tone marks, so I wrote the
> correction rules myself. My build log has every prompt and fix."
**On screen:** `docs/BUILD_LOG.md` scrolled briefly.

### 1:40–2:00 — The close
> "It works offline, runs on a phone most Nigerians own, and the same pipeline
> extends to Hausa, Igbo and Pidgin. The next step is Nupe, which no model covers
> yet. NaijaScribe — Tok am your way."
**On screen:** title card + repo link.

---

### Recording tips
- Screen-record, no webcam needed. 1080p, mono mic, quiet room.
- Zoom the terminal font so text is readable on a phone.
- If a model run is slow, **pre-run it and cut the wait** — but say clearly that
  it's the live output.
- Have the `--mock` run as a backup take.

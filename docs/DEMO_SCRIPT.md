# 2-minute demo video — script

Total ≤ 120 s. Record on Saturday, but **rehearse the flow Friday night**.
Show a *working prototype*, not slides. The UI's built-in sample buttons and the
CLI `--mock` mode are your backup if the network or mic fails.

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
> designed to run offline on budget phones, and it runs offline on this laptop."
**On screen:** your terminal / app, one clip loaded.

### 0:35–1:20 — The live demo (the part that wins)
1. Open `http://127.0.0.1:5000` (`python app.py` running in a terminal tab).
2. Best: upload **your own recorded Yorùbá/Pidgin voice note** (record one
   before Saturday — it proves the voice-note claim for real). Safe fallback:
   click **Yorùbá sample** — a public dataset clip, no microphone needed. The
   pipeline stepper lights up while Tok234 + the agent run.
3. Results scroll into view: play the clip, show the raw Tok234 transcript
   (no punctuation/tone marks) → the **cleaned** transcript → English translation
   → ready-to-post caption + hashtags → the 7-day posting plan.
4. Optional (5 s): click **Pidgin sample** to show a second language, or point
   at the model selector ("Mini runs offline; Large is one switch away").
> "Tok234 transcribed this locally in about two seconds. The agent cleaned it,
> translated it and wrote the caption and week plan. I checked each step — for
> example it kept the name 'Sanocy' instead of 'Sanusi', so I show that honestly
> instead of pretending it's perfect."
**On screen:** the UI results (see `docs/assets/ui_results.jpg`).

### 1:20–1:40 — How I worked with the agent (they score this 25%)
> "I directed the agent to build the wrapper, UI and cleanup stage, then tested
> every claim. It got the river.ai model ID wrong (404), missed a dependency, and
> Mini mis-tagged Hausa as English — I caught each one and we fixed it: model ID
> corrected, script fixed, auto-detect moved to the LLM, and a cache cut repeat
> requests from 10 s to 2 s. The build log has every prompt and fix."
**On screen:** `docs/BUILD_LOG.md` scrolled briefly.

### 1:40–2:00 — The close
> "It runs offline on this laptop, and Tok234 is designed to run offline on
> budget phones. The same pipeline covers Hausa, Igbo, Yorùbá and Pidgin. The
> next step is Nupe, which no model covers yet. NaijaScribe — speak Nigerian,
> post in one take."
**On screen:** title card + repo link.

---

### Recording tips
- Screen-record, no webcam needed. 1080p, mono mic, quiet room.
- Zoom the terminal font so text is readable on a phone.
- If a model run is slow, **pre-run it and cut the wait** — but say clearly that
  it's the live output.
- Have the `--mock` run as a backup take.

# NaijaScribe: write-up

**Track:** Create (AI for the Creative Economy)
**Repo:** https://github.com/normid291/NaijaScribe

## The problem

Nigerian creators make content in Yorùbá, Hausa, Igbo and Pidgin, often switching to English mid-sentence. The tools they rely on for captions don't handle this. Whisper has no Igbo or Nupe support and gets Yorùbá and Hausa mostly wrong. So creators either skip captions, type them by hand, or post in English and lose the audience they actually speak to.

Captions aren't the only chore. Creators also have to write platform-specific copy and hashtags and decide what to post and when. For a solo creator, that is hours of unpaid work every week.

## What I built

NaijaScribe takes a voice note or short video and returns, in about 10 seconds:

1. **An accurate local-language transcript.** Tok234 (Tala Labs) is a Nigerian speech model that covers Pidgin, Hausa, Yorùbá, Igbo and Nigerian English. It runs offline, and the Mini version is 141 MB.
2. **A corrected transcript.** An LLM agent adds punctuation, casing and tone marks, repairs code-switched fragments, and detects the language.
3. **Translation** local to English, or English to Yorùbá, Hausa, Igbo or Pidgin.
4. **Platform-ready captions and hashtags** for TikTok, Instagram, YouTube Shorts, X and WhatsApp Status.
5. **A 7-day posting plan** with a platform and format for each day.

It has a Flask web UI and a CLI. It accepts WAV, FLAC, MP3, M4A, OGG/Opus (the WhatsApp voice-note format), MP4 and MOV.

## How the AI agents are used

**Building.** I built this in OpenCode with DeepSeek-V4.1-Flash (via river.ai). I gave it tasks, then ran its code and checked the results myself. `docs/BUILD_LOG.md` records each step: what I asked, what it produced, what I tested and what I corrected. Examples:
- It first hand-rolled an ASR setup. I had it switch to the model authors' reference classes after they turned out to ship with the model.
- A real FLAC recording of mine crashed the audio loader. The agent diagnosed the missing length header and added an ffmpeg fallback.
- Language auto-detection from the ASR output guessed English on Hausa. We moved detection to the LLM, which reads the transcript.

**Running.** The same DeepSeek model is the correction and content agent inside the product. Tok234 outputs raw lower-case text with no punctuation. The agent turns that into usable captions, translations and a posting plan, and returns structured JSON.

## What makes it different

- **It works where Whisper doesn't**, for Yorùbá, Hausa, Igbo and Pidgin.
- **It runs offline.** Transcription happens on the device, so it works on poor connectivity and keeps creators' audio private. Only the text goes to the LLM.
- **It covers the whole creator workflow** from voice note to a week of scheduled posts, not just a transcript.
- **Pidgin and code-switching are handled as the normal case**, not as errors.

## Honest results and limits

- Tested on public read-speech clips in all four languages, plus one real unscripted Yorùbá/English recording.
- Pidgin clip: 11% WER, with the only miss being a name (`Sanusi` heard as `sanocy`). Yorùbá clip: content words correct, with differences in tone marks and word spacing.
- The LLM does not invent missing context. Disfluent fragments are only partly cleaned, and rare proper names can be wrong.
- Not yet tested: real phone-camera video and a live WhatsApp voice note.
- **Nupe has no speech recognition.** Tok234 doesn't cover it. Nupe text translation is experimental and not checked by a native speaker.
- **Licence:** Tok234 is CC BY-NC-SA 4.0, so this is a research prototype and pilot only. A commercial product needs a licence from Tala Labs (info@talaresearch.com). Credit: Tala Labs / Tok234, built on SBPN (Ogun et al.) and NVIDIA Parakeet-TDT.

## Impact and path to wealth creation

Creators who can caption and post in the language their audience speaks reach more people and sell more to them. The path is a licensed pilot with a small group of creators and a creator-agency tier, and then adding Nupe and other languages as models appear. No creator interviews have been done yet; the plan is a free pilot with a small group of Ilorin creators, and pricing will be decided after that pilot. Costs stay low because transcription runs on the device and only the text calls an LLM.

## Next steps

1. Run a pilot with real creators' phone videos and WhatsApp voice notes.
2. Burn captions into the exported video.
3. Add a WhatsApp bot input.
4. Get a native-speaker review of the Yorùbá, Igbo and Hausa output.
5. Secure a commercial Tok234 licence, or train on an open alternative, and add Nupe.

---

## Short version (≤600 characters, for the form)

NaijaScribe turns a Yorùbá, Hausa, Igbo or Pidgin voice note or video into clean captions, a translation (experimental Nupe text included), platform-specific captions and hashtags for TikTok, Instagram, YouTube Shorts, X and WhatsApp, and a 7-day posting plan. It uses Tok234 (Tala Labs), an offline Nigerian speech model where Whisper fails, plus a DeepSeek agent that corrects the transcript and writes the content. Built with an AI agent, with every step in the build log.

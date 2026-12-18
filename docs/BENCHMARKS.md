# Benchmarks — the "Whisper can't do this" slide

All numbers below are **word error rate (WER, %), lower is better**, from the
Tok234 model card and Tala Labs technical report (Dec 2026). WER counts every
wrong, missing or extra word. Anything ≥ 100% means the model is worse than
useless.

> ⚠️ These are **vendor-reported** on Tala Labs' own held-out sets. They publish
> methodology, confidence intervals and a per-clip comparison set, which is
> unusually rigorous — but the set is small (~75 clips/language) and mostly read
> speech. Say "reported" on stage, and if you have time, reproduce one row
> yourself on your own clip. That's a strong flex.

## Comparison set — 299 held-out clips (Pidgin, Hausa, Yoruba, Igbo), averaged

| System | Size | Clean | Noisy phone call |
|---|---|---|---|
| **Tok234 (Large, greedy)** | 2.5 GB | **19.9** | **37.4** |
| Tok234 8-bit (live text) | 922 MB | 21.0 | 39.9 |
| Tok234 Mini (this repo's default) | 141 MB | 28.7 | 50.9 |
| ElevenLabs Scribe v2 | cloud | 25.9 | 63.4 |
| SBPN-Large (upstream of Tok234) | 2.5 GB | 23.9 | 46.2 |
| Meta MMS 1B-all | 3.9 GB | 42.4 | 70.6 |
| Meta Omnilingual ASR 1B | 3.9 GB | 43.3 | 72.8 |
| OpenAI Whisper large-v3 | 3.1 GB | 89.1 | 122.0 |

**Headline:** on noisy phone calls, Tok234 makes **41% fewer errors than
ElevenLabs Scribe v2**, and beats every open multilingual model — while being up
to **28× smaller**.

## Per-language, Tok234 vs ElevenLabs (clean / noisy call)

| Language | Tok234 | ElevenLabs | Tok234 advantage (noisy) |
|---|---|---|---|
| Nigerian Pidgin | 16.1 / 33.0 | 34.3 / 62.4 | −29.4 pts |
| Hausa | 13.9 / 28.5 | 14.9 / 54.4 | −25.9 pts |
| Yoruba | 22.8 / 45.8 | 25.1 / 73.2 | −27.4 pts |
| Igbo | 27.0 / 42.3 | 29.1 / 63.8 | −21.5 pts |

On clean audio the Hausa/Igbo/Yoruba gaps are **not statistically significant**;
the real, reliable win is on **noisy calls** and in **Pidgin**.

## Whisper's actual language list (the point of the whole pitch)

- Whisper large-v3 supports **Yoruba and Hausa only** among these.
- **Igbo: not supported.** **Nupe: not supported.**
- And on the languages it *does* claim, its WER is **~89% (clean)** and **~122%
  (noisy)** — i.e. unusable.

## Local reproduction (Tok234 Mini, one clip per language)

Measured on this machine (2 threads, cached recognizer), using **public
read-speech dataset clips** in `data/sample/`. These are read speech, not
spontaneous phone voice notes, and it is one clip per language — directional
only, not statistically meaningful.

| Clip | Reference | Tok234 Mini | Notes |
|---|---|---|---|
| Pidgin (`sample_pcm.wav`, 4.1 s) | `sanusi reveal am for one interview with financial times` | `sanocy reveal am for one interview with financial times` | 1/9 word substitution = **11.1% WER** (a name) |
| Yoruba (`sample_yo.wav`, ~8 s) | `pàtàkì ni igba ọgbẹlẹ nígbàtí iṣẹ oko din kù` | `pàtàkì nígbà ọ̀gbẹlẹ̀ nígbà tí iṣẹ́ oko dínkù` | content words all correct; token spacing/merging and tone marks differ (raw normalized token WER 66.7%) |
| Hausa (`sample_ha.wav`, 5.9 s) | `Welsh AMs ta damu game da 'yadda ake zama kamar wawaye'` | `well says tadamu gameda ake zama wawaye` | misses English loanwords + contractions; language tag mis-guessed `en` (LLM auto-detect fixes it) |
| Igbo (`sample_ig.wav`, 11.6 s) | `Ụfọdụ ndị agbataobi bi na mpụga Bujumbura, bụ isi obodo Burundi, iju mmiri na-abaịakarị ebe ahụ mana ndị gọọmenti anaghị achọ ụzọ a ga-esi gbochie ya gbam gbam.` | `ụfọdụ ndị agbata obibi na mpụga bụ jumbari bụ isi obodo burundi iji meri na-abịakarị ebe ahụ mana ndị gọọmenti anaghị achụ ụzọ ga esi gbochie ya gbaa mgba` | content largely correct; proper nouns/segmentation differ (`Bujumbura` → `jumbari`) |

Other checks:
- 25.8 s clip concatenating Yorùbá + Hausa + Igbo transcribed in **6.6 s**
  (all three segments returned, language tag `yo`).
- Cross-checked the reported vendor table against the raw per-clip outputs in
  `comparison_set/` using its `score.py` (clean condition, per-language WER):

  | System | Hausa | Igbo | Pidgin | Yorùbá | Mean of 4 |
  |---|---|---|---|---|---|
  | Whisper large-v3 | 97.3 | 100.0 | 52.3 | 106.6 | **89.1** |
  | Tok234 Mini (8-bit live) | 20.2 | 34.6 | 31.2 | 28.9 | **28.7** |
  | Tok234 full precision | 13.9 | 27.0 | 16.1 | 22.8 | **20.0** |

  The headline numbers in the table above are the mean of the four per-language
  WERs (as in the paper). Note Igbo at 100% for Whisper means it produced no
  usable words; it is not a supported language.
- MP3 and MP4 uploads work via ffmpeg; `auto` language mode uses the LLM on the
  transcript (the ASR tag alone mislabelled Hausa as `en`).

Timing: first request ~10 s (model load ~7.5 s + decode ~2.2 s); repeat
requests ~2 s after recognizer caching. The LLM cleanup stage adds ~3–8 s.

## If you want to reproduce a number yourself

Run both on the same clip and compare against your ground-truth transcript:

```bash
# Tok234
python -m src.pipeline data/sample/sample_yo.wav --lang yo

# Whisper (via any API or the whisper CLI), then compute WER with jiwer:
pip install jiwer
python - <<'PY'
import jiwer
ref = open("data/sample/sample_yo.txt").read()
hyp = open("out/whisper_hyp.txt").read()
print(jiwer.wer(ref, hyp))
PY
```

Cite: Wuyep, R. (2026). *Tok234: pocket-sized Nigerian-language speech
recognition.* Tala Labs technical report. Plus upstream SBPN (Ogun et al.) and
NVIDIA Parakeet-TDT-0.6B-v3.

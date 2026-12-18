# Sample data

Short public clips used to validate NaijaScribe and to keep the demo safe
(no microphone or upload needed — the UI's sample buttons use these). Each
`.wav` has a `.txt` ground-truth transcript beside it.

| Clip | Language | Duration | Source (Hugging Face) |
|---|---|---|---|
| `sample_yo.wav` | Yorùbá | ~8 s | `thisniyi/yoruba-speech-project-v2`, train row 0 |
| `sample_pcm.wav` | Nigerian Pidgin | 4.1 s | `asr-nigerian-pidgin/nigerian-pidgin-1.0`, validation row 0 |
| `sample_ha.wav` | Hausa | 5.9 s | `McGill-NLP/NaijaS2ST`, hausa split row 0 |
| `sample_ig.wav` | Igbo | 11.6 s | `McGill-NLP/NaijaS2ST`, igbo split row 0 |

Notes:
- Fetched via the Hugging Face datasets-server row API (single row, no large
  parquet download). Check each source dataset's licence before redistributing.
- `_smoketest.wav` is a synthetic tone used to prove the model loads; not speech.
- `transcript_yo.txt` is a generic fallback used by `--mock` when a clip has no
  `.txt` beside it.
- Keep clips small (< 1 MB each). To make your own demo clip:
  `ffmpeg -i input.m4a -ac 1 -ar 16000 -t 30 data/sample/my_clip.wav`.

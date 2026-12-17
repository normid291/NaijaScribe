# Sample data

Put a couple of short test clips here so you always have something to demo,
even with no network and no model loaded.

Recommended:
- `sample_yo.wav` — 20–30 s of Yoruba voice-note speech
- `sample_pcm.wav` — Nigerian Pidgin (great for a code-switching demo)
- `sample_yo.txt` — the **correct** transcript of `sample_yo.wav`
  (used by `--mock`, and as your ground truth when you measure WER)
- `transcript_yo.txt` — generic fallback transcript

Rules of the road:
- **Only use speech you have permission to use.** Record yourself, or use a
  willing friend. Do not put other people's voices into a public repo.
- Keep clips small (< 1 MB each) so the repo stays light.

To make a demo clip from your phone: record a voice note, then
`ffmpeg -i input.m4a -ac 1 -ar 16000 -t 30 sample_yo.wav`.

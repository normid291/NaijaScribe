# Running Tok234 and Tok234 Mini

Input is 16 kHz mono audio.

**Tok234 at full precision** (`tok234/tok234.nemo`, 2.5 GB) runs with [NVIDIA NeMo](https://github.com/NVIDIA/NeMo). Recordings longer than 20 s are cut at pauses into pieces of at most 20 s, the length of the training clips; decoded in one piece, recordings of a minute or more can lose whole sentences. It decodes with beam search (4 paths) and the language model `tok234/tok234_lm.nemo` (1.4 GB) at weight 0.15. This is the setup behind the headline results.

```
pip install "nemo_toolkit[asr]"
python tok234_nemo.py tok234/tok234.nemo speech.wav [more.wav ...]
python tok234_nemo.py --greedy tok234/tok234.nemo speech.wav     # faster, no language model, about 0.7 WER more
```

**The 8-bit editions** are ONNX transducers for [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx). They run on phones and laptops, with live text.

| | Tok234 8-bit | Tok234 Mini |
|---|---|---|
| Files | `tok234-int8/` (922 MB) | `tok234-mini-int8/` (141 MB) |
| Kind | whole-phrase model, run on sliding windows for live text | streaming model |
| Live text | words shown at most 5 s after they are spoken; each phrase decoded again at the pause | text updates every 1.12 s |
| Memory while running | about 1.2 GB | about 240 MB |
| Runs on | laptops and desktops; phones with 6 GB of RAM or more | phones, laptops, browsers |

## Python

```
pip install sherpa-onnx soundfile numpy
python tok234_live.py large tok234-int8 speech.wav
python tok234_live.py mini tok234-mini-int8 speech.wav
```

`tok234_live.py` has two classes, `Tok234Live` and `Tok234MiniLive`. Each one has `accept(samples)`, `text` and `finish()`; `Tok234Live` also has `end_phrase()`. Use them as they are, or copy the details below into your own code. Without these details the models give worse results:

- **Tok234 (sliding windows).** Every 4 s of new audio, decode a window that starts 2 s earlier and ends 1 s later. Keep only the words that *start* inside those 4 s; use the token timestamps to tell. Where two windows meet, both may see the same word, with start times a frame or two apart. If a word starts less than 0.2 s after the last kept word from the previous window, it is the same word, so skip it. We tested shorter windows: 3 s and 2 s chunks cost 2–3 WER points on phone audio.
- **Tok234 (each pause).** When your voice activity detector (for example sherpa-onnx's Silero VAD) reports a pause, call `end_phrase()`. It decodes the whole phrase since the last pause again and replaces its live text: about 1 WER point better than the live text on clean audio, and 1.7 points on noisy calls. Phrases of up to 25 s were tested; longer ones keep their live text.
- **Tok234 (beam search).** `Tok234Live(beam=4)`, the default, uses beam search with 4 paths. It is about 0.4 points better than greedy, but costs about 3 times the compute. On phones, use `beam=1` (greedy). Beam search for this model needs a recent sherpa-onnx; we used 2.0.1, and 1.13.8 does not support it.
- **Tok234 Mini (streaming).** Feed 160 ms of silence before the audio. The model's first chunk is cut differently from the way it was trained, and without the silence, WER on phone audio is about 5 points worse. At the end of the audio, feed 1.5 s of silence, then call `input_finished()`.
- **All editions: digits.** The tokenizer has no pieces for the digits 6 and 8, so the models write them as `ب` (6) and `к` (8). Map them back.
- **All editions: language tag.** The models write a language tag first: `<|en|>`, `<|ha|>`, `<|ig|>`, `<|yo|>` or `<|pd|>` (Pidgin). Remove it from the text you show. You can use it as a guess of the language. In streaming results it can appear as `|en|>` without the `<`.

## Browser (Tok234 Mini)

`web/` is a demo page: it transcribes from the microphone or from a file, entirely in the browser. It uses
[onnxruntime-web](https://www.npmjs.com/package/onnxruntime-web) (tested with 1.31.1). `web/mini_stream.js` is a JavaScript
port of sherpa-onnx's streaming recogniser for this model. On our test clips its features match sherpa-onnx's to within 0.0002, and its WER matches the native build.

1. Copy into `web/`:
   - `ort/`: `ort.wasm.min.mjs`, `ort-wasm-simd-threaded.mjs` and `ort-wasm-simd-threaded.wasm` from `onnxruntime-web/dist/`
   - `model/`: the four files of `tok234-mini-int8/`
2. Serve the folder with these two headers:
   ```
   Cross-Origin-Opener-Policy: same-origin
   Cross-Origin-Embedder-Policy: require-corp
   ```
   Without them the page still works, but on one thread only. `python serve.py web` serves the folder with both headers on http://localhost:8000.

Measured speed, as compute time per second of audio (lower is better):

| Device | Native (sherpa-onnx) | Browser, best thread count | Browser, 1 thread |
|---|---|---|---|
| Laptop (Intel Core Ultra 9 275HX), Chrome | 0.03 | 0.04 (4 threads) | 0.09 |
| Tecno Camon 19 (Helio G85, 6 GB), Chrome | 0.25 | 0.62 (2 threads) | 1.1 (sherpa-onnx's own WebAssembly build) |

On that phone, 2 threads ran faster than 4 (0.62 vs 0.90). The demo uses 2 threads on phones and 4 elsewhere; `?threads=N` overrides that. In a phone browser the model keeps up with live speech, but the slowest step took 1.7 s for 1.12 s of audio, so the text sometimes lags. For live use on phones, the native build is smoother.

## Licence

The models are CC BY-NC-SA 4.0, free for research and other non-commercial use. For commercial use, email info@talaresearch.com about a separately trained, commercially licensed version. See the model cards.

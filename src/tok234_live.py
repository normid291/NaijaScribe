"""VENDORED reference implementation from Tala Labs (Tok234).
Source: https://huggingface.co/Ray-Tala/Tok234-Mini  (models/code/tok234_live.py)
Licence: CC BY-NC-SA 4.0 — non-commercial research use only. Do not edit; keep in sync.
"""
"""Live transcription with Tok234 and Tok234 Mini on sherpa-onnx (pip install sherpa-onnx soundfile numpy).

Tok234 is a whole-phrase model. For live text it is run on overlapping windows: every 4 s it reads 2 s before and 1 s
after, and keeps the words that start inside those 4 s. A word is shown at most 5 s after it is spoken. At each pause,
call end_phrase(): the phrase is decoded again as a whole and its live text is replaced, which is more accurate
(finish() does the same at the end). Both use beam search with 4 paths.
Tok234 Mini is a streaming model: text updates every 1.12 s of audio.

    python tok234_live.py large MODEL_DIR audio.wav          # 16 kHz mono
    python tok234_live.py mini  MODEL_DIR audio.wav

In code:
    t = Tok234Live("tok234-int8")            or  Tok234MiniLive("tok234-mini-int8")
    for piece in pieces_of_16k_float32_audio:
        t.accept(piece)
        print(t.text)
        # Tok234Live: call t.end_phrase() when your voice activity detector reports a pause
    print(t.finish())

Both drop the language tag the models write first (<|en|>, <|ha|>, <|ig|>, <|yo|>, <|pd|>); `language` keeps it.
Both turn the stand-ins the models write for the digits 6 and 8 back into digits.
"""
import math
import re
import sys

import numpy as np
import sherpa_onnx

SAMPLE_RATE = 16000
LANG = re.compile(r"<?\s*\|([a-z]{2,3})\|>")       # the streaming text can carry "|en|>" without its "<"
TAGS = re.compile(r"<?\s*\|[a-z]{2,3}\|>|<[^>]*>")
# The tokenizer has no pieces for the digits 6 and 8; the models write them as these two stand-ins.
DIGITS = str.maketrans({"ب": "6", "к": "8"})


class Tok234Live:
    """Tok234 on sliding windows: CHUNK new seconds per window, LEFT before, RIGHT after, each rounded up to whole
    80 ms frames (the tested setting: 50, 25 and 13 frames, i.e. 4 s, 2 s and 1.04 s). end_phrase() at a pause
    decodes the phrase again whole; phrases longer than MAX_PHRASE_S keep their live text (whole-phrase decoding was
    tested on phrases of up to 25 s)."""

    HOP = 1280                                     # one encoder frame = 80 ms = 1,280 samples
    SAME_WORD_S = 0.2                              # word starts this close across a seam: the same word
    MAX_PHRASE_S = 25.0

    def __init__(self, model_dir, num_threads=4, chunk_s=4.0, left_s=2.0, right_s=1.0, beam=4):
        search = dict(decoding_method="modified_beam_search", max_active_paths=beam) if beam > 1 else \
            dict(decoding_method="greedy_search")
        self.rec = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=f"{model_dir}/encoder.onnx", decoder=f"{model_dir}/decoder.onnx",
            joiner=f"{model_dir}/joiner.onnx", tokens=f"{model_dir}/tokens.txt", num_threads=num_threads,
            model_type="nemo_transducer", **search)
        self.chunk, self.left, self.right = (math.ceil(round(s * SAMPLE_RATE / self.HOP, 6))
                                             for s in (chunk_s, left_s, right_s))
        self.done = []                             # text of the phrases already ended
        self.language = None
        self._new_phrase()

    def _new_phrase(self):
        self.audio = np.zeros(0, np.float32)       # this phrase's audio
        self.next = 0                              # first frame of the next chunk
        self.kept = []                             # (start in seconds, word, window start)

    def accept(self, samples):
        """Add audio (16 kHz mono float32 in [-1, 1]); decodes every window that is complete."""
        self.audio = np.concatenate([self.audio, np.asarray(samples, np.float32)])
        while (self.next + self.chunk + self.right) * self.HOP <= len(self.audio):
            self._window(self.next, self.next + self.chunk + self.right)
            self.next += self.chunk

    def end_phrase(self):
        """A pause: the phrase so far is decoded again as a whole and replaces its live text."""
        if not len(self.audio):
            return
        if len(self.audio) <= self.MAX_PHRASE_S * SAMPLE_RATE:
            st = self.rec.create_stream()
            st.accept_waveform(SAMPLE_RATE, self.audio)
            self.rec.decode_stream(st)
            m = LANG.search(st.result.text)
            if m and not self.language:
                self.language = m.group(1)
            text = " ".join(TAGS.sub(" ", st.result.text).split())
        else:
            self._rest()
            text = " ".join(w for _, w, _ in self.kept)
        if text:
            self.done.append(text)
        self._new_phrase()

    def finish(self):
        """End of audio: ends the last phrase and returns the full text."""
        self.end_phrase()
        return self.text

    @property
    def text(self):
        return " ".join(self.done + [w for _, w, _ in self.kept]).translate(DIGITS)

    def _rest(self):
        """The windows left in this phrase, up to its last frame."""
        total = -(-len(self.audio) // self.HOP)
        while self.next < total:
            self._window(self.next, min(total, self.next + self.chunk + self.right))
            self.next += self.chunk

    def _window(self, s, end):
        ws = max(0, s - self.left)
        st = self.rec.create_stream()
        st.accept_waveform(SAMPLE_RATE, self.audio[ws * self.HOP:end * self.HOP])
        self.rec.decode_stream(st)
        t0, lo = ws * self.HOP / SAMPLE_RATE, s * self.HOP / SAMPLE_RATE
        hi = min(s + self.chunk, end) * self.HOP / SAMPLE_RATE
        words = []
        for tok, ts in zip(st.result.tokens, st.result.timestamps):
            m = LANG.fullmatch(tok.strip())
            if m:
                self.language = self.language or m.group(1)
                continue
            if tok.startswith((" ", "▁")) or not words:
                words.append([t0 + ts, tok.strip(" ▁")])
            else:
                words[-1][1] += tok
        for start, w in words:
            if not w or not lo <= start < hi:      # keep a word only in the window whose chunk it starts in
                continue
            if self.kept and self.kept[-1][2] != ws and start - self.kept[-1][0] < self.SAME_WORD_S:
                continue                           # the same word, seen by both windows at a seam
            self.kept.append((start, w, ws))


class Tok234MiniLive:
    """Tok234 Mini, streaming. Starts every stream with 160 ms of silence (the model was trained on audio whose
    first chunk is cut differently; without it phone-call WER is about 5 points worse) and ends with 1.5 s."""

    def __init__(self, model_dir, num_threads=2):
        self.rec = sherpa_onnx.OnlineRecognizer.from_transducer(
            tokens=f"{model_dir}/tokens.txt", encoder=f"{model_dir}/encoder.onnx",
            decoder=f"{model_dir}/decoder.onnx", joiner=f"{model_dir}/joiner.onnx", num_threads=num_threads,
            sample_rate=SAMPLE_RATE, feature_dim=80, decoding_method="greedy_search",
            enable_endpoint_detection=False)
        self.stream = self.rec.create_stream()
        self.accept(np.zeros(int(0.16 * SAMPLE_RATE), np.float32))
        self.language = None

    def accept(self, samples):
        self.stream.accept_waveform(SAMPLE_RATE, np.asarray(samples, np.float32))
        while self.rec.is_ready(self.stream):
            self.rec.decode_stream(self.stream)

    def finish(self):
        self.accept(np.zeros(int(1.5 * SAMPLE_RATE), np.float32))
        self.stream.input_finished()
        while self.rec.is_ready(self.stream):
            self.rec.decode_stream(self.stream)
        return self.text

    @property
    def text(self):
        raw = self.rec.get_result(self.stream)
        m = LANG.search(raw)
        if m and not self.language:
            self.language = m.group(1)
        return " ".join(LANG.sub(" ", raw).split()).translate(DIGITS)


def main():
    import soundfile as sf
    kind, model_dir, path = sys.argv[1:4]
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    assert sr == SAMPLE_RATE, f"need {SAMPLE_RATE} Hz audio, got {sr}"
    t = Tok234Live(model_dir) if kind == "large" else Tok234MiniLive(model_dir)
    shown = ""
    for i in range(0, len(x), SAMPLE_RATE // 10):          # 100 ms pieces, as from a microphone
        t.accept(x[i:i + SAMPLE_RATE // 10, 0])
        if t.text != shown:
            shown = t.text
            print(f"[{(i + SAMPLE_RATE // 10) / SAMPLE_RATE:6.1f} s] {shown}", flush=True)
    print(f"final ({t.language}): {t.finish()}")


if __name__ == "__main__":
    main()

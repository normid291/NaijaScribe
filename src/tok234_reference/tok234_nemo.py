"""Transcribe recordings with Tok234 at full precision (NVIDIA NeMo; pip install "nemo_toolkit[asr]").
Beam search with 4 paths and the token language model (tok234_lm.nemo, next to the model) at weight 0.15,
as in the model card's headline results. A GPU is used if there is one.

    python tok234_nemo.py tok234/tok234.nemo speech.wav [more.wav ...]
    python tok234_nemo.py --greedy tok234/tok234.nemo speech.wav      # faster, no language model, about 0.7 WER more

Each line printed: file, language (en, ha, ig, yo, pd), text. Audio: 16 kHz mono.

Long recordings are cut at pauses into pieces of at most 20 s, and each piece is decoded on its own. Tok234 was
trained on clips of up to 20 s; decoded in one pass, a recording of a minute or more can lose whole sentences.
"""
import argparse
import copy
import os
import re
import tempfile

import numpy as np
import soundfile as sf
import torch
import nemo.collections.asr as nemo_asr
from omegaconf import open_dict

LANG = re.compile(r"<\|([a-z]{2,3})\|>")
# The tokenizer has no pieces for the digits 6 and 8; the model writes them as these two stand-ins.
DIGITS = str.maketrans({"ب": "6", "к": "8"})
MAX_PIECE_S = 20.0


def clean(raw):
    """Model output -> (language, text): language tags removed, digit stand-ins mapped back."""
    m = LANG.search(raw)
    return (m.group(1) if m else None), " ".join(LANG.sub(" ", raw).translate(DIGITS).split())


def split_at_pauses(audio, sr=16000, max_s=MAX_PIECE_S, min_s=4.0, frame_s=0.025, quiet_s=0.3):
    """Cut a recording into pieces of at most MAX_S seconds. Each cut goes in the middle of the quietest
    QUIET_S stretch between MIN_S and MAX_S after the previous cut. Returns (start, end) sample pairs."""
    n = len(audio)
    if n <= max_s * sr:
        return [(0, n)]
    hop = int(frame_s * sr)
    nf = n // hop
    energy = np.sqrt(np.mean(audio[: nf * hop].reshape(nf, hop) ** 2, axis=1) + 1e-12)
    k = max(1, int(round(quiet_s / frame_s)))
    smooth = np.convolve(energy, np.ones(k) / k, mode="same")
    cuts, start = [], 0
    while n - start > max_s * sr:
        lo = (start + int(min_s * sr)) // hop
        hi = min(nf, (start + int(max_s * sr)) // hop)
        cut = (lo + int(np.argmin(smooth[lo:hi]))) * hop + hop // 2
        cuts.append(cut)
        start = cut
    edges = [0] + cuts + [n]
    return list(zip(edges[:-1], edges[1:]))


def set_decoding(model, lm, beam=4, alpha=0.15):
    """Beam search (NeMo's malsd_batch) with the language model fused at weight ALPHA; greedy if LM is None."""
    cfg = copy.deepcopy(model.cfg.decoding)
    with open_dict(cfg):
        if lm is None:
            cfg.strategy = "greedy_batch"
        else:
            cfg.strategy = "malsd_batch"
            cfg.beam.beam_size = beam
            cfg.beam.return_best_hypothesis = True
            cfg.beam.ngram_lm_model = lm
            cfg.beam.ngram_lm_alpha = alpha
    model.change_decoding_strategy(cfg, decoder_type="rnnt", verbose=False)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("wavs", nargs="+")
    p.add_argument("--lm", help="language model (default: tok234_lm.nemo next to the model)")
    p.add_argument("--greedy", action="store_true", help="greedy decoding, no language model")
    a = p.parse_args()
    lm = None if a.greedy else a.lm or os.path.join(os.path.dirname(a.model), "tok234_lm.nemo")
    if lm is not None and not os.path.exists(lm):
        raise SystemExit(f"language model not found: {lm} (or use --greedy)")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = nemo_asr.models.ASRModel.restore_from(a.model, map_location=device).eval()
    set_decoding(model, lm)

    with tempfile.TemporaryDirectory() as tmp:
        pieces, owner = [], []
        for i, w in enumerate(a.wavs):
            audio, sr = sf.read(w, dtype="float32")
            if audio.ndim > 1:
                audio = audio.mean(axis=1)
            if sr != 16000:
                raise SystemExit(f"{w}: {sr} Hz; Tok234 needs 16 kHz mono audio")
            spans = split_at_pauses(audio, sr)
            if len(spans) == 1:
                pieces.append(w)
            else:
                for j, (s, e) in enumerate(spans):
                    f = os.path.join(tmp, f"{i}_{j}.wav")
                    sf.write(f, audio[s:e], sr)
                    pieces.append(f)
            owner += [i] * len(spans)
        with torch.inference_mode():
            out = model.transcribe(pieces, batch_size=8, verbose=False)
    out = out[0] if isinstance(out, tuple) else out

    langs, texts = [None] * len(a.wavs), [[] for _ in a.wavs]
    for i, h in zip(owner, out):
        lang, text = clean(h.text if hasattr(h, "text") else str(h))
        langs[i] = langs[i] or lang
        if text:
            texts[i].append(text)
    for w, lang, t in zip(a.wavs, langs, texts):
        print(f"{w}\t{lang}\t{' '.join(t)}")


if __name__ == "__main__":
    main()

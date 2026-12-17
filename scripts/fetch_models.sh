#!/usr/bin/env bash
# Download Tok234 models from Hugging Face.
# RUN THIS BEFORE THE HACKATHON — the repo is large and the lab network may be slow.
#
# Requires: pip install "huggingface_hub[cli]"
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p models

echo "==> Tok234 Mini (141 MB, streaming, on-device)"
huggingface-cli download Ray-Tala/Tok234-Mini --local-dir models/tok234-mini-int8

echo "==> Tok234 Large, 8-bit ONNX (~922 MB, offline)"
# Files live under tok234-int8/ in the repo. Adjust --include if names differ.
huggingface-cli download Ray-Tala/Tok234 --local-dir models/tok234-large \
  --include "tok234-int8/*"

echo
echo "Done. Now check the ACTUAL file names against src/config.py:"
find models -maxdepth 3 -name "*.onnx" -o -name "tokens.txt" | sort
echo
echo "If names differ from src/config.py, update MINI_FILES / LARGE_ONNX_FILES."

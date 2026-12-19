#!/usr/bin/env bash
# Download Tok234 models from Hugging Face.
# RUN THIS BEFORE THE HACKATHON — the repo is large and the lab network may be slow.
#
# Uses the Python library directly (no separate CLI needed), and installs it if missing.
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p models

# Prefer the project venv if present.
PY="python3"
if [ -x ".venv/bin/python" ]; then PY=".venv/bin/python"; fi

# Make sure huggingface_hub is available.
if ! "$PY" -c "import huggingface_hub" >/dev/null 2>&1; then
  echo "==> installing huggingface_hub (one-time)"
  "$PY" -m pip install -q "huggingface_hub>=0.23"
fi

download_dir () {
  # $1 = HF repo id   $2 = local dir   $3 = optional include glob
  local repo="$1" dest="$2" include="${3:-}"
  echo "==> Downloading $repo -> $dest"
  if [ -n "$include" ]; then
    "$PY" - "$repo" "$dest" "$include" <<'PY'
import sys
from huggingface_hub import snapshot_download
repo, dest, include = sys.argv[1], sys.argv[2], sys.argv[3]
snapshot_download(repo_id=repo, local_dir=dest, allow_patterns=[include])
print("ok")
PY
  else
    "$PY" - "$repo" "$dest" <<'PY'
import sys
from huggingface_hub import snapshot_download
repo, dest = sys.argv[1], sys.argv[2]
snapshot_download(repo_id=repo, local_dir=dest)
print("ok")
PY
  fi
}

echo "==> Tok234 Mini (141 MB, streaming, on-device)"
download_dir "Ray-Tala/Tok234-Mini" "models" "tok234-mini-int8/*"

echo "==> Tok234 Large, 8-bit ONNX (~922 MB, offline)"
download_dir "Ray-Tala/Tok234" "models" "tok234-int8/*"

echo
echo "Done. Now check the ACTUAL file names against src/config.py:"
find models -maxdepth 3 \( -name "*.onnx" -o -name "tokens.txt" \) | sort
echo
echo "If names differ from src/config.py, update MINI_FILES / LARGE_ONNX_FILES."

#!/usr/bin/env bash
# Container entrypoint: download Tok234 models into the EBS-mounted models/
# directory on first start, then run the single gunicorn worker.
set -euo pipefail
cd /app

models_missing() {
  local dir file
  for dir in models/tok234-mini-int8 models/tok234-int8; do
    for file in encoder.onnx decoder.onnx joiner.onnx tokens.txt; do
      [ -f "$dir/$file" ] || return 0
    done
  done
  return 1
}

if models_missing; then
  echo "==> Tok234 model files missing; downloading on first start (stored on EBS)"
  ok=0
  for attempt in 1 2 3; do
    if bash scripts/fetch_models.sh; then
      ok=1
      break
    fi
    echo "Model download attempt ${attempt} failed; retrying in 5s..." >&2
    sleep 5
  done
  if [ "$ok" != "1" ] || models_missing; then
    echo "Model download failed; refusing to start." >&2
    exit 1
  fi
fi

exec gunicorn \
  --bind 0.0.0.0:5000 \
  --workers 1 \
  --worker-class gthread \
  --threads 4 \
  --timeout 900 \
  --graceful-timeout 30 \
  --access-logfile - \
  --error-logfile - \
  app:app

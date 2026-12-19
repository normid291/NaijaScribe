#!/usr/bin/env bash
# Fetch NaijaScribe's LLM settings from SSM Parameter Store into a root-only
# env file consumed by docker compose. Never logs the parameter value.
set -euo pipefail

REGION="eu-west-2"
PARAM_NAME="/naijascribe/prod/app-env"
OUT="/opt/naijascribe/app.env"
ERR="/tmp/naijascribe-sync-env.err"

mkdir -p /opt/naijascribe
tmp="$(mktemp /opt/naijascribe/.app.env.XXXXXX)"
trap 'rm -f "$tmp"' EXIT

if aws ssm get-parameter \
    --region "$REGION" \
    --name "$PARAM_NAME" \
    --with-decryption \
    --query 'Parameter.Value' \
    --output text > "$tmp" 2>"$ERR"; then
  install -m 600 -o root -g root "$tmp" "$OUT"
  echo "Synced $PARAM_NAME -> $OUT (mode 600)"
else
  echo "WARN: could not read $PARAM_NAME; continuing without refreshing env: $(cat "$ERR")" >&2
  if [ ! -f "$OUT" ]; then
    install -m 600 -o root -g root /dev/null "$OUT"
  fi
fi

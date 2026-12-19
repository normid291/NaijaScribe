#!/usr/bin/env bash
# Sample host memory, app container RSS and data-disk usage once per minute.
# Appends a line for leak diagnosis and publishes CloudWatch custom metrics.
set -uo pipefail

REGION="eu-west-2"
NAMESPACE="NaijaScribe/Prod"
LOG_FILE="/var/log/naijascribe-memory.log"
DATA_DIR="/opt/naijascribe/data"
APP_CONTAINER="naijascribe-app-1"

TOKEN="$(curl -fsS -X PUT "http://169.254.169.254/latest/api/token" \
  -H "X-aws-ec2-metadata-token-ttl-seconds: 60" 2>/dev/null || true)"
INSTANCE_ID="$(curl -fsS -H "X-aws-ec2-metadata-token: $TOKEN" \
  "http://169.254.169.254/latest/meta-data/instance-id" 2>/dev/null || echo unknown)"

MEM_TOTAL="$(awk '/^MemTotal:/{print $2}' /proc/meminfo)"
MEM_AVAIL="$(awk '/^MemAvailable:/{print $2}' /proc/meminfo)"
MEM_PCT="$(awk -v t="$MEM_TOTAL" -v a="$MEM_AVAIL" \
  'BEGIN { if (t > 0) printf "%.1f", (1 - a / t) * 100; else print 0 }')"

DISK_PCT="$(df --output=pcent "$DATA_DIR" 2>/dev/null | tail -1 | tr -dc '0-9')"
[ -n "$DISK_PCT" ] || DISK_PCT=0

APP_MB="$(docker stats --no-stream --format '{{.MemUsage}}' "$APP_CONTAINER" 2>/dev/null \
  | awk '{ v=$1; if (v ~ /GiB/) { sub(/GiB/,"",v); v=v*1024 }
           else if (v ~ /MiB/) { sub(/MiB/,"",v) }
           else if (v ~ /KiB/) { sub(/KiB/,"",v); v=v/1024 }
           printf "%.0f", v }')"
[ -n "$APP_MB" ] || APP_MB=0

printf '%s mem_pct=%s disk_pct=%s app_mb=%s\n' \
  "$(date -Is)" "$MEM_PCT" "$DISK_PCT" "$APP_MB" >> "$LOG_FILE"

METRICS="$(printf '[{"MetricName":"MemoryUsedPercent","Dimensions":[{"Name":"InstanceId","Value":"%s"}],"Value":%s,"Unit":"Percent"},{"MetricName":"DataDiskUsedPercent","Dimensions":[{"Name":"InstanceId","Value":"%s"}],"Value":%s,"Unit":"Percent"},{"MetricName":"AppRssMB","Dimensions":[{"Name":"InstanceId","Value":"%s"}],"Value":%s,"Unit":"Megabytes"}]' \
  "$INSTANCE_ID" "$MEM_PCT" "$INSTANCE_ID" "$DISK_PCT" "$INSTANCE_ID" "$APP_MB")"

aws cloudwatch put-metric-data \
  --region "$REGION" \
  --namespace "$NAMESPACE" \
  --metric-data "$METRICS" >/dev/null 2>&1 || true

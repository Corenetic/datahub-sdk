#!/usr/bin/env bash
# Model: ai_skill_finetune_platform@v1
# Expires: 2026-11-20T01:47:58.11838221+08:00
set -euo pipefail

BASE="ai_skill_finetune_platform/v1"
TOTAL_FILES="3"
TOTAL_SIZE="37746149"
DOWNLOADED_BYTES=0
START_TS=$(date +%s)
FAILED_COUNT=0
FAILED_FILES=()
MAX_ATTEMPTS=3

human_bytes() {
  local bytes="$1"
  local units=("B" "KB" "MB" "GB" "TB")
  local unit=0
  local value="$bytes"
  while [ "$value" -ge 1024 ] && [ "$unit" -lt 4 ]; do
    value=$((value / 1024))
    unit=$((unit + 1))
  done
  echo "${value}${units[$unit]}"
}

download() {
  local idx="$1"
  local total="$2"
  local size="$3"
  local rel="$4"
  local url="$5"
  local file_start_ts
  file_start_ts=$(date +%s)
  local attempt=1

  mkdir -p "$(dirname "$BASE/$rel")"
  echo "[$idx/$total] Downloading: $rel ($(human_bytes "$size"), $size bytes)"
  while true; do
    if curl -fL "$url" -o "$BASE/$rel"; then
      break
    fi
    if [ "$attempt" -ge "$MAX_ATTEMPTS" ]; then
      FAILED_COUNT=$((FAILED_COUNT + 1))
      FAILED_FILES+=("$rel")
      echo "[$idx/$total] FAILED after ${MAX_ATTEMPTS} attempts: $rel"
      return 0
    fi
    local sleep_seconds
    sleep_seconds=$((attempt * 2))
    echo "[$idx/$total] Retry ${attempt}/${MAX_ATTEMPTS} in ${sleep_seconds}s: $rel"
    sleep "$sleep_seconds"
    attempt=$((attempt + 1))
  done

  local file_elapsed
  file_elapsed=$(( $(date +%s) - file_start_ts ))
  DOWNLOADED_BYTES=$((DOWNLOADED_BYTES + size))

  local percent=100
  if [ "$TOTAL_SIZE" -gt 0 ]; then
    percent=$(( DOWNLOADED_BYTES * 100 / TOTAL_SIZE ))
  fi
  echo "[$idx/$total] Completed in ${file_elapsed}s | total progress: ${percent}% ($(human_bytes "$DOWNLOADED_BYTES")/$(human_bytes "$TOTAL_SIZE"))"
}

echo "Start downloading model artifacts..."
echo "Target dir: ./$BASE"
echo "Total files: $TOTAL_FILES, total size: $(human_bytes "$TOTAL_SIZE") (${TOTAL_SIZE} bytes)"

download 1 3 2292114 'abc/lyra-track-video.mp4' 'https://mlops-model-prod.oss-cn-beijing.aliyuncs.com/wsp-1zgfsgkrvcw5l/ai_skill_finetune_platform/v1/abc/lyra-track-video.mp4?x-oss-date=20261119T054758Z&x-oss-expires=43200&x-oss-signature-version=OSS4-HMAC-SHA256&x-oss-credential=LTAI5t8eiUu5J6a2UtcmataH%2F20261119%2Fcn-beijing%2Foss%2Faliyun_v4_request&x-oss-signature=5f191bd8089c678c489dc2e20c51f6e1a26372b30701692999217911d47d0586'
download 2 3 17524182 'ffmpeg-7.1.1.7z' 'https://mlops-model-prod.oss-cn-beijing.aliyuncs.com/wsp-1zgfsgkrvcw5l/ai_skill_finetune_platform/v1/ffmpeg-7.1.1.7z?x-oss-date=20261119T054758Z&x-oss-expires=43200&x-oss-signature-version=OSS4-HMAC-SHA256&x-oss-credential=LTAI5t8eiUu5J6a2UtcmataH%2F20261119%2Fcn-beijing%2Foss%2Faliyun_v4_request&x-oss-signature=f7770f54010c15678d5474a22b4daf13a5d2b07e8b92c5eb8f63626963c6f8dc'
download 3 3 17929853 'ffplay-7.1.1.7z' 'https://mlops-model-prod.oss-cn-beijing.aliyuncs.com/wsp-1zgfsgkrvcw5l/ai_skill_finetune_platform/v1/ffplay-7.1.1.7z?x-oss-date=20261119T054758Z&x-oss-expires=43200&x-oss-signature-version=OSS4-HMAC-SHA256&x-oss-credential=LTAI5t8eiUu5J6a2UtcmataH%2F20261119%2Fcn-beijing%2Foss%2Faliyun_v4_request&x-oss-signature=6562484a9a93d34051cb316de1ab0e352205af1b637fddebfcc8fdbc16d3f170'

TOTAL_ELAPSED=$(( $(date +%s) - START_TS ))
if [ "$TOTAL_ELAPSED" -le 0 ]; then
  TOTAL_ELAPSED=1
fi
AVG_SPEED=$(( DOWNLOADED_BYTES / TOTAL_ELAPSED ))
echo "Done in ${TOTAL_ELAPSED}s. Avg speed: $(human_bytes "$AVG_SPEED")/s"
if [ "$FAILED_COUNT" -gt 0 ]; then
  echo "Failed files (${FAILED_COUNT}):"
  for failed in "${FAILED_FILES[@]}"; do
    echo "  - $failed"
  done
  echo "Files saved under ./$BASE/ (partial success)"
  exit 1
fi
echo "Files saved under ./$BASE/"

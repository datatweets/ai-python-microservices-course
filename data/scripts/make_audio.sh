#!/usr/bin/env bash
# Make the six technician voice questions in data/audio/ (macOS only: uses `say` and `afconvert`).
#
#   bash data/scripts/make_audio.sh
#
# Each clip is spoken by a macOS voice, converted to 16 kHz mono PCM16 WAV, then
# finished by audio_clips.py (standard 44-byte WAV header, the noisy clip's noise,
# transcripts.json). Only Python 3.12's standard library is needed.
#
# The shipped WAVs are the reference: the recorded speech-to-text answers are keyed by
# the sha256 of their PCM samples. Another macOS version may speak slightly differently,
# which gives new hashes; then the trainer re-records them (`make record-multimodal`).
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/../audio"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$OUT"

# id | voice | text   (only voices that speak the same bytes every run; the model and kind of each clip live in audio_clips.py)
while IFS='|' read -r id voice text; do
  [ -z "$id" ] && continue
  say -v "$voice" -r 170 -o "$TMP/$id.aiff" "$text"
  afconvert -f WAVE -d LEI16@16000 -c 1 "$TMP/$id.aiff" "$TMP/$id.wav"
  echo "spoke $id ($voice)"
done <<'CLIPS'
q01-fan-seated|Samantha|I'm fitting a new fan module in the repeater. How do I know it's seated properly?
q02-ref-signal|Daniel|What kind of reference signal can I feed into the REF jack, and at what level?
q03-hot-cabinet|Karen|Three repeaters share one cabinet, and the middle one runs hot. How should they be spaced?
q04-sensitivity|Reed (English (US))|What is the receiver sensitivity of the SLR 5500?
q05-storm-noisy|Samantha|After a lightning storm, the Reference light is off. What fixed it at other sites?
q06-price-out-of-scope|Rishi|How much does a replacement power supply module cost?
CLIPS

python3 "$HERE/audio_clips.py" "$TMP" "$OUT"

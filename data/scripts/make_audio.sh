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
q01-fan-alarm|Samantha|The cooling fan on the amplifier stopped, and the fan light is blinking red. What should I check first?
q02-gps-holdover|Daniel|The RX-300 lost its GPS reference. How long will it keep transmitting on its own?
q03-hot-module|Karen|The amplifier shelf is running hot, and only one module is affected. What should I do?
q04-fan-torque|Reed (English (US))|What torque should I use on the fan mounting screws when I replace the PA fan?
q05-storm-noisy|Samantha|Coverage dropped after a lightning storm, and the TX light is amber. What could cause it?
q06-warranty-out-of-scope|Rishi|What is the warranty period on an RX-300?
CLIPS

python3 "$HERE/audio_clips.py" "$TMP" "$OUT"

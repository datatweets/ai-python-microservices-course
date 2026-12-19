#!/usr/bin/env bash
# Your progress across the days: every lab, done or still to do.
#
# Usage, from the repo root (in the Dev Container):
#   bash scripts/progress.sh            Days 3, 4 and 5
#   bash scripts/progress.sh 1 2 3 4 5  any days you name
#
# It runs each day's tests in that day's start/ folder (recordings only: it never calls the
# live model and costs nothing), and prints the day's own labs. About 15 seconds a day.
set -u
cd "$(dirname "$0")/.." || exit 1

days=("$@")
[ ${#days[@]} -eq 0 ] && days=(3 4 5)

done_labs=0
all_labs=0
for day in "${days[@]}"; do
  start=""
  for dir in classes/"$day"-*/start; do
    [ -d "$dir" ] && start="$dir"
  done
  if [ -z "$start" ]; then
    echo "Day $day: no folder classes/$day-*/start"
    continue
  fi
  title=$(head -1 "$(dirname "$start")/README.md" | sed 's/^# //')
  echo
  echo "$title   ($start)"
  if [ ! -d "$start/.venv" ]; then
    echo "  · not started yet: cd $start && make setup"
    continue
  fi
  results=$(cd "$start" && uv run --quiet pytest -q -p no:cacheprovider -m "not webrtc and not live" 2>&1 \
    | grep -E "^  [✔✘·] Lab $day\.")
  if [ -z "$results" ]; then
    echo "  ! no results: run make check in $start to see why"
    continue
  fi
  echo "$results"
  # Optional practice ("·") doesn't count; a lab is done when its line has a ✔.
  labs=$(echo "$results" | grep -cE "^  [✔✘] ")
  ticked=$(echo "$results" | grep -cE "^  ✔ ")
  done_labs=$((done_labs + ticked))
  all_labs=$((all_labs + labs))
done

echo
echo "Labs done: $done_labs of $all_labs."
if [ "$all_labs" -gt 0 ] && [ "$done_labs" -lt "$all_labs" ]; then
  echo "Behind on a lab? Its day's README has a \"Catch up\" section, and the solution appears in classes/<day>/solution/ at 17:00 that day."
fi
if printf '%s\n' "${days[@]}" | grep -qx 5; then
  echo "Day 5 reuses your Day 1, 3 and 4 code: see \"Where each piece comes from\" in classes/5-capstone-v2/WORKBOOK.md."
fi

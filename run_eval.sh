#!/usr/bin/env bash
# Grade every .txt in a folder with a rubric, append rows to results.csv, then calibrate if labels.csv is in that folder.
# Usage: ./run_eval.sh PROMPT_VERSION TEST_SET [FOLDER] [RUBRIC_JSON]
set -u
BASE="$(cd "$(dirname "$0")" && pwd)"
PV="${1:?usage: run_eval.sh PROMPT_VERSION TEST_SET [FOLDER] [RUBRIC_JSON]}"
TSET="${2:?usage: run_eval.sh PROMPT_VERSION TEST_SET [FOLDER] [RUBRIC_JSON]}"
DIR="${3:-$BASE/responses}"
RUBRIC="${4:-$BASE/rubrics/default.json}"
GRADER="$BASE/grade.py"
OUT="$BASE/results.csv"
ts() { date '+%Y-%m-%d %H:%M:%S'; }
say() { echo "[$(ts)] $*"; }

if [ ! -f "$OUT" ]; then
  echo "run_at,prompt_version,test_set,rubric_name,rubric_version,file,gates_failed,code_score,human_mean,result" > "$OUT"
fi
say "START prompt=$PV test_set=$TSET folder=$DIR rubric=$(basename "$RUBRIC")"
shopt -s nullglob
files=("$DIR"/*.txt)
if [ ${#files[@]} -eq 0 ]; then
  say "no .txt files in $DIR"
  exit 2
fi

for f in "${files[@]}"; do
  say "grading $(basename "$f")"
  row=$(python3 "$GRADER" "$f" --row --rubric "$RUBRIC" --prompt-version "$PV" --test-set "$TSET" 2>>"$BASE/grader.log")
  if [ -n "$row" ]; then
    echo "$row" >> "$OUT"
    say "row: $row"
  else
    say "FAILED to grade $(basename "$f"); see $BASE/grader.log"
  fi
done

if [ -f "$DIR/labels.csv" ]; then
  say "calibration against $DIR/labels.csv"
  python3 "$GRADER" --calibrate "$DIR/labels.csv" --rubric "$RUBRIC" 2>&1 | while IFS= read -r line; do say "$line"; done
fi
say "DONE: ${#files[@]} response(s) graded. Results: $OUT"

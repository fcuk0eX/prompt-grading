# Build log: prompt-grading

A dated record of how this project was built, step by step. Every entry says what was done and why. Times are SAST (UTC+2) unless marked UTC.

## 2026-11-19 (SAST)

### 1. Project set-up (01:17)
- Created the project from three prompt-engineering guides (prompt evaluation, prompt engineering tutorial, failure patterns). The first draft was never written to disk, so nothing was moved.
- Reason: the goal was a repeatable grader for prompt output, with checks that can be run and a human score for what code cannot judge.

### 2. First grader and rubric v2.1 (01:24)
- Built the check-based grader with numbered stage checks.
- Found a bug: an intro sentence was counted as an early stage. Fixed so that only numbered entries count.
- Calibration before the fix scored a known-good example at 80. After the fix it scored 100.
- Lesson: check the grader against known good and known bad examples before trusting its score.

### 3. Results file cleanup (01:27)
- The runner added a second timestamp column to each row. Removed the duplicate. Earlier rows were kept as history.

### 4. Domain-neutral rebuild (05:10)
- The first version had cybersecurity rules hard-coded. This was wrong: the grader needed to work for any prompt in any field.
- Split the code into a neutral core (`grade.py`) and rubric files (`rubrics/default.json` for any field, `rubrics/cyber-resources.json` for one task type).
- Added rubric selection to the interactive app and a rubric argument to the batch runner.
- Added rubric name and version columns to the results file, so scores are only compared within the same rubric.

### 5. Placeholder gate (05:12)
- The generic rubric missed template slots such as `[Resource name]`. Widened the gate to catch bracketed slots, while still ignoring markdown links.

### 6. Second domain test (05:13)
- Added `fixtures/other-domain/` (two client emails with labels) to show the default rubric works outside cybersecurity.
- Results: cyber-resources 3 of 3 agreed with human labels; default rubric 2 of 2 agreed on the other-domain set.

## Verification for the public copy (2026-12-30 SAST)
- Copied the project to a public staging folder. Removed internal change markers, machine-specific paths and a desktop launcher note. The original project is unchanged.
- Ran `python3 -B grade.py --calibrate fixtures/labels.csv --rubric rubrics/cyber-resources.json`: 3 of 3 agree (100%).
- Ran `python3 -B grade.py fixtures/good_01.txt`: PASS.
- Both source files parse with Python's `ast` module.
- Files written in the staging folder are owned by the user account (checked with `find ... ! -user`, count 0).

## Not yet done
- Scoring of real model output with the human review sheets.
- Calibration on 100 or more labelled examples (the guidance asks for this; current sets have 3 and 2).
- Model-graded checks. They are described in the guide but not built, because they need an API call.


# prompt-grading

Grades the output of any prompt, in any field. The grader core knows nothing about a subject. Every task-specific rule lives in a rubric JSON file in `rubrics/`.

## Files
| Path | What it is |
|---|---|
| `grade.py` | Domain-neutral grader core and CLI: gates, weighted code checks, human sheet, calibration. |
| `grader_app.py` | Interactive terminal menu. Grade, paste and grade, batch, calibrate, fill review sheets, pick a rubric, view results. |
| `run_eval.sh` | Batch runner with timestamped output. Usage: `run_eval.sh PROMPT_VERSION TEST_SET [FOLDER] [RUBRIC_JSON]`. |
| `rubrics/default.json` | Generic rubric for any prompt in any field. |
| `rubrics/cyber-resources.json` | Task profile for an ordered list of pentest and red team learning resources. |
| `fixtures/` | Cybersecurity calibration set (`good_01`, `weak_01`, `fabricated_01`) with `labels.csv`. |
| `fixtures/other-domain/` | Non-cybersecurity calibration set (two client emails) with `labels.csv`. |
| `responses/` | Responses to grade. Pasted responses are saved here too. |
| `review/` | Created beside each response. One `.review.csv` per response for 1 to 5 human scores. |
| `backups/` | Every changed file is copied here first with a UTC timestamp, then checked byte for byte. |
| `results.csv` | One row per graded response: run time, prompt version, test set, rubric name and version, gates, code score, human mean, result. |
| `grader.log` | Stderr from `run_eval.sh`. |

## Run the app
```bash
python3 grader_app.py
```
Choose option 8 to pick a rubric before grading.

## Run a batch with calibration
```bash
./run_eval.sh PROMPT_VERSION TEST_SET FOLDER RUBRIC_JSON
```

## Add a rubric for a new field
Copy `rubrics/default.json`, give it a new `name`, and set the optional keys you need:
- `list_expected`, `entry_min`, `entry_max`: the output is a numbered list of a set size.
- `entry_topic_pattern`, `entry_reason_pattern`, `entry_label_pattern`: what each list entry must contain.
- `stages`: named regex patterns that must appear across entries in the given order.
- `required_patterns`, `forbidden_patterns`: content that must appear, or must not (forbidden hits are gates).
- `require_uncertainty`, `uncertainty_pattern`: the output must say what it did not verify.
- `guess_pattern`: unhedged claims presented as fact.
- `human_criteria`: the 1 to 5 questions a person scores.

Patterns are Python regular expressions, matched case-insensitively. In JSON, every backslash must be doubled.

## Method
- Gates fail a response outright: template slots left in the output, claims that a check was run when it was not, and any forbidden pattern in the rubric.
- Code checks are weighted and normalised to 0 to 100 over the checks that apply to the rubric.
- Human scores cover what code cannot judge. A pass needs a human mean at or above the rubric's minimum once the sheet is filled.
- Calibration compares the grader's pass or fail with human labels. Trust a rubric at 80% agreement or more, and extend its labels with real graded outputs.

## Limits
- Calibration sets are small (three and two examples). The guidance calls for 100 or more labelled examples before the grader is trusted.
- Keyword and regex checks are heuristics. They can miss meaning or misfire on unusual wording.
- Model-graded checks are not built in.
- Compare scores only within the same rubric name and version.

Changes are logged in `CHANGELOG.md`.

## Documentation
- `docs/BUILD-LOG.md`: every build step, with the date and reason.
- `docs/DECISIONS.md`: each design choice, what was rejected, and why.
- `docs/LESSONS.md`: what went wrong, the fix, and what is still open.

## Licence
MIT. See LICENSE.

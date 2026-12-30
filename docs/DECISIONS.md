# Decisions: prompt-grading

Each decision records what was chosen, what was rejected, and why.

## D1. Standard library only
- Chosen: Python 3 standard library. No packages to install.
- Rejected: a dependency on an LLM API or a third-party grading library.
- Why: the grader must run offline, on any machine, and be easy to audit. Anyone can read it.

## D2. Checks are split into gates, code checks, a human sheet and calibration
- Gates: any hit fails the response outright (template slots left in, forbidden content, claims that a check was run when it was not).
- Code checks: weighted and normalised to 0 to 100, over only the checks that apply to the rubric.
- Human sheet: 1 to 5 scores on what code cannot judge.
- Calibration: agreement between the grader and human labels.
- Why: code can catch form, not meaning. Each layer is honest about what it can and cannot judge.

## D3. Domain-neutral core, task rules in rubric files
- Chosen: `grade.py` knows nothing about a subject. Every subject rule lives in `rubrics/*.json`.
- Rejected: hard-coding one domain into the core (the first version did this, and it was replaced).
- Why: the goal was a grader for any prompt in any field.

## D4. Scores are only compared within one rubric
- Each results row records the rubric name and version.
- Why: a score from one rubric means nothing against another rubric's scale.

## D5. Keyword and regex checks, with no model-graded checks yet
- Chosen: regular-expression checks, documented as heuristics.
- Deferred: model-graded checks. They need an API call and a reviewed rubric first.
- Why: heuristics are cheap, repeatable and can be audited. Model graders can be wrong in ways that are hard to see, so they wait until calibration shows they are needed.

## D6. Backups before every change
- Every replaced file was copied to a `backups/` folder with a UTC timestamp and checked byte for byte.
- Why: the project was edited many times, and the history had to be recoverable.
- Not published: the backups folder is not part of the public repository.

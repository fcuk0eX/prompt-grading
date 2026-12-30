# CHANGELOG

- 2026-11-19 01:17 SAST (2026-11-18 23:17 UTC): project created at projects_local/prompt-grading. Grader v2 built from prompt-evaluation-course-guide, prompt-engineering-tutorial-guide and prompt-procedures-and-failure-patterns. Earlier draft files in (earlier drafts) were never written to disk, so nothing needed moving.
- 2026-11-19 01:24 SAST: stage-order check changed to use numbered entries only, because the intro sentence broke it. Rubric v2.1. Results before this point scored good_01 at 80; after it, 100.
- 2026-11-19 01:27 SAST: removed a duplicate run_at column that the runner added to each row. Earlier rows in results.csv (v2.0 and v2.1 runs) are kept in backups/.
- 2026-11-19 05:10 SAST: domain-neutral rebuild. Cyber-specific gates, stages, labels and roadmap check moved out of the core into rubrics/cyber-resources.json. The core is now grade.py with rubrics/default.json, usable for any prompt in any field. The app gained rubric selection (option 8). run_eval.sh takes a rubric argument. results.csv gained rubric_name and rubric_version columns. Replaced grade_v2.py and the earlier grader_app.py and run_eval.sh; the old versions are in backups/.
- 2026-11-19 05:12 SAST: widened the generic placeholder gate to bracketed template slots such as [Resource name], while ignoring markdown links. Before this, the generic rubric missed slot-style placeholders.
- 2026-11-19 05:13 SAST: added fixtures/other-domain/ (two client emails with labels) to show the default rubric works outside cybersecurity. Calibration: cyber-resources 3/3, default on other-domain 2/2.
- Note: the 05:08 runs are the post-fix runs; earlier rows in results.csv that used the old placeholder gate are kept as history.

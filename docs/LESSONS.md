# Lessons learned: prompt-grading

## What went wrong, and the fix

1. **A bug in the stage-order check scored good output at 80.** An intro sentence was counted as a stage. Fix: only numbered entries count. Lesson: test a checker against a known good example before trusting it.

2. **Domain rules were hard-coded into the core.** The grader only worked for one field. Fix: split the core from rubric files. Lesson: decide what must be general before writing the first rule. Changing it later costs a rebuild.

3. **A generic gate missed template slots.** Placeholders such as `[Resource name]` passed as real output. Fix: widened the gate to bracketed slots, while ignoring markdown links. Lesson: a gate needs its own test cases, including the cases it should not catch.

4. **The results file grew a duplicate column.** The runner wrote a timestamp twice. Fix: removed the duplicate. Lesson: check the header of every output file after a change.

5. **Scores from different rubrics were mixed.** Fix: each row records the rubric name and version. Lesson: store the version of the measuring tool with every result.

## Process lessons

- **Keep history, do not overwrite it.** Earlier rows and files were kept, so a fix can be compared against the old behaviour.
- **Calibrate before trusting.** Three examples are not enough to trust a grader. The guidance calls for 100 or more. This is the main open gap.
- **Separate what code can judge from what needs a person.** Code checks catch form. Accuracy and judgement need a human score.

## Still open
- Calibration sets are too small (3 and 2 examples).
- The stage-order check is a keyword heuristic. Review it when a score looks wrong.
- The cybersecurity rubric has not yet been used on real, saved model output.

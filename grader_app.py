#!/usr/bin/env python3
"""Interactive terminal app for the domain-neutral grader. Standard library only.

Run from a terminal:  python3 grader_app.py
Pick a rubric (option 8) before grading. Any rubric file in rubrics/ works.
A review sheet is backed up to backups/ before it is changed, and the backup is checked byte for byte.
"""
import csv
import datetime
import filecmp
import glob
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import grade as g  # noqa: E402

RESPONSES = os.path.join(HERE, "responses")
RUBRICS = os.path.join(HERE, "rubrics")
FIXTURES = os.path.join(HERE, "fixtures")
RESULTS = os.path.join(HERE, "results.csv")
BACKUPS = os.path.join(HERE, "backups")

MENU = """
  1) Grade a response file
  2) Paste a response and grade it
  3) Grade every .txt in a folder (batch)
  4) Calibrate the current rubric against a labels file
  5) Fill in the human review sheet for a response
  6) Show last 10 results
  7) Show the current rubric
  8) Choose a rubric (current: {current})
  0) Quit
"""


def ts():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def utc_stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def say(msg):
    print(f"[{ts()}] {msg}")


def ask(prompt, default=""):
    try:
        v = input(prompt).strip()
    except EOFError:
        raise SystemExit(0)
    return v or default


def ask_yes(prompt):
    return ask(prompt + " [y/N]: ", "n").lower().startswith("y")


def versions():
    pv = ask("Prompt version label [prompt-v1]: ", "prompt-v1")
    tset = ask("Test set name [adhoc]: ", "adhoc")
    return pv, tset


def append_results(rows):
    new = not os.path.exists(RESULTS)
    with open(RESULTS, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(g.RESULT_HEADER)
        for row in rows:
            w.writerow(row)
    say(f"appended {len(rows)} row(s) to {RESULTS}")


def backup(path):
    os.makedirs(BACKUPS, exist_ok=True)
    dst = os.path.join(BACKUPS, f"{os.path.basename(path)}.{utc_stamp()}.bak")
    shutil.copy2(path, dst)
    if not filecmp.cmp(path, dst, shallow=False):
        raise SystemExit(f"backup verification failed for {path}; nothing was changed")
    say(f"backup verified: {dst}")
    return dst


def rubric_list():
    return sorted(glob.glob(os.path.join(RUBRICS, "*.json")))


def grade_and_record(path, rub, pv, tset):
    if not os.path.isfile(path):
        say(f"no such file: {path}")
        return
    r = g.grade_file(path, rub, check_urls=ask_yes("Check URLs over the network?"))
    g.report(r)
    append_results([g.result_row(r, pv, tset)])


def grade_one(state):
    path = ask("Path to response file: ")
    pv, tset = versions()
    grade_and_record(path, state["rub"], pv, tset)


def paste_and_grade(state):
    os.makedirs(RESPONSES, exist_ok=True)
    say("Paste the response. Finish with a line that contains only END")
    lines = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip() == "END":
            break
        lines.append(line)
    path = os.path.join(RESPONSES, f"pasted-{utc_stamp()}.txt")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    say(f"saved pasted response to {path}")
    pv, tset = versions()
    grade_and_record(path, state["rub"], pv, tset)


def batch(state):
    folder = ask(f"Folder [{RESPONSES}]: ", RESPONSES)
    files = sorted(glob.glob(os.path.join(folder, "*.txt")))
    if not files:
        say(f"no .txt files in {folder}")
        return
    pv, tset = versions()
    check = ask_yes("Check URLs over the network?")
    rows, passed = [], 0
    say(f"START batch: {len(files)} file(s), rubric={state['rub']['name']}, prompt={pv}, test set={tset}")
    for f in files:
        say(f"grading {os.path.basename(f)}")
        r = g.grade_file(f, state["rub"], check_urls=check)
        rows.append(g.result_row(r, pv, tset))
        passed += 1 if r["pass"] else 0
        say(f"  {'PASS' if r['pass'] else 'FAIL'} code={r['code']} gates={r['gates'] or 'none'}")
    append_results(rows)
    say(f"DONE: {passed}/{len(files)} passed")


def calibrate(state):
    default_labels = os.path.join(FIXTURES, "labels.csv")
    labels = ask(f"Labels file [{default_labels}]: ", default_labels)
    if not os.path.isfile(labels):
        say(f"no labels file at {labels}")
        return
    say(f"calibrating rubric {state['rub']['name']}")
    g.calibrate(labels, state["rub"])


def fill_review(state):
    path = ask("Path to the response the sheet belongs to: ")
    if not os.path.isfile(path):
        say(f"no such file: {path}")
        return
    g.read_or_create_review(path, state["rub"])
    rp = g.review_path(path)
    with open(rp, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    say(f"review sheet: {rp}. Press Enter to keep a value.")
    for row in rows:
        current = row.get("score_1_to_5") or "empty"
        v = ask(f"  {row['criterion']} (1-5, currently {current}): ")
        if v.isdigit() and 1 <= int(v) <= 5:
            row["score_1_to_5"] = v
        n = ask("    notes: ")
        if n:
            row["notes"] = n
    backup(rp)
    with open(rp, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["criterion", "question", "score_1_to_5", "notes"])
        w.writeheader()
        w.writerows(rows)
    say("written. Read back:")
    with open(rp, encoding="utf-8") as fh:
        print(fh.read())


def show_results():
    if not os.path.isfile(RESULTS):
        say("no results yet")
        return
    with open(RESULTS, encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    header, body = rows[0], rows[1:]
    say(f"last {min(10, len(body))} of {len(body)} result(s):")
    print(",".join(header))
    for row in body[-10:]:
        print(",".join(row))


def show_rubric(state):
    rub = state["rub"]
    print(f"Rubric: {rub['name']}  ({os.path.basename(rub['_path'])})")
    print(f"  {rub.get('description', '')}")
    print(f"  pass threshold {rub['threshold']}, human mean minimum {rub['human_min']}")
    print("  Generic gates: placeholder left, unrun verification claim")
    for item in rub.get("forbidden_patterns", []):
        print(f"  Rubric gate: {item['name']}")
    print("  Human criteria (1-5):")
    for key, q in rub["human_criteria"]:
        print(f"    - {key}: {q}")


def choose_rubric(state):
    files = rubric_list()
    if not files:
        say("no rubric files in rubrics/")
        return
    for i, f in enumerate(files, 1):
        print(f"  {i}) {os.path.basename(f)}")
    choice = ask("Rubric number: ", "")
    if not (choice.isdigit() and 1 <= int(choice) <= len(files)):
        say("no change")
        return
    state["rub"] = g.load_rubric(files[int(choice) - 1])
    say(f"rubric set to {state['rub']['name']}")


def main():
    os.makedirs(RESPONSES, exist_ok=True)
    state = {"rub": g.load_rubric(g.DEFAULT_RUBRIC)}
    say(f"Prompt grader app. Project folder: {HERE}")
    actions = {"1": grade_one, "2": paste_and_grade, "3": batch, "4": calibrate,
               "5": fill_review, "6": lambda s: show_results(), "7": show_rubric,
               "8": choose_rubric}
    while True:
        print(MENU.format(current=state["rub"]["name"]))
        choice = ask("Choose: ", "")
        if choice == "0":
            say("bye")
            return 0
        action = actions.get(choice)
        if action is None:
            print("Not an option. Enter a number from the menu.")
            continue
        try:
            action(state)
        except KeyboardInterrupt:
            print()
            say("cancelled this action; back to the menu")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print()
        sys.exit(0)

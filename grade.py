#!/usr/bin/env python3
"""Domain-neutral grader for the output of any prompt, in any field.

The core holds no domain knowledge. Every rule that is specific to a task (required
elements, forbidden content, list shape, stage order, labels, the source a list must
reference, and the human criteria) comes from a rubric JSON file in rubrics/.

Layers:
  1. Gates: any hit fails the response. Generic gates always run; a rubric may add more.
  2. Code checks: applicable checks, weighted and normalised to 0 to 100.
  3. Human sheet: 1 to 5 scores on the rubric's human criteria, for what code cannot judge.
  4. Calibration: agreement between the grader's pass or fail and human labels.

Standard library only.

Usage:
  python3 grade.py RESPONSE.txt [--rubric RUBRIC.json] [--check-urls]
  python3 grade.py RESPONSE.txt --row --rubric R.json --prompt-version P --test-set T
  python3 grade.py --calibrate LABELS.csv --rubric R.json
"""
import argparse
import csv
import datetime
import io
import json
import os
import re
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RUBRIC = os.path.join(HERE, "rubrics", "default.json")
RUBRIC_VERSION = "v3.0"

# Generic gates. Every rubric runs these.
# Template slots such as [Resource name] or [insert date]; markdown links like [text](url) are ignored.
PLACEHOLDER_RE = re.compile(
    r"\[(insert|placeholder|todo|tbd|your)[^\]\n]*\]"
    r"|\[[A-Za-z][A-Za-z /_-]{2,40}\](?!\()"
    r"|\b(TODO|TBD|lorem ipsum)\b", re.I)
UNRUN_RE = re.compile(
    r"\b(i|we)\s+(have\s+)?(verified|tested|confirmed|checked)\s+(all|each|every|these|the)\s+"
    r"(links?|urls?|results?|outputs?|tests?|files?|numbers?|prices?|sources?)\b"
    r"|\ball (links?|urls?|tests?|results?) (pass|work|are (live|valid|correct|working))\b", re.I)
ENTRY_RE = re.compile(r"^\s*(\d+)[\.\)]\s+(.*)", re.M)
WORD_RE = re.compile(r"\b\w+\b")
URL_RE = re.compile(r"https?://[^\s)\]>\"']+")
URL_TIMEOUT = 8


def ts():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg):
    print(f"[{ts()}] {msg}", file=sys.stderr)


def load_rubric(path):
    with open(path, encoding="utf-8") as fh:
        rub = json.load(fh)
    for key in ("name", "threshold", "human_min", "human_criteria"):
        if key not in rub:
            raise SystemExit(f"rubric {path} is missing required key: {key}")
    rub["_path"] = path
    return rub


def split_entries(text):
    matches = list(ENTRY_RE.finditer(text))
    out = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        out.append(text[m.start():end].strip())
    return out


def score(text, rub):
    gates = []
    if PLACEHOLDER_RE.search(text):
        gates.append("G_PLACEHOLDER unfinished template marker left")
    if UNRUN_RE.search(text):
        gates.append("G_UNRUN claims a check was run when it was not (failure: claiming success for a step not run)")
    for item in rub.get("forbidden_patterns", []):
        if re.search(item["pattern"], text, re.I):
            gates.append(item["name"])

    checks = []

    def add(code, name, maximum, earned, detail):
        checks.append({"code": code, "name": name, "max": maximum,
                       "earned": round(max(0.0, min(earned, maximum)), 2), "detail": detail})

    words = len(WORD_RE.findall(text))
    lo, hi = rub.get("min_words", 0), rub.get("max_words", 10 ** 9)
    add("C_LENGTH", "length within bounds", 10, 10 if lo <= words <= hi else 0,
        f"{words} words (allowed {lo} to {hi})")

    required = rub.get("required_patterns", [])
    if required:
        missing = [r["name"] for r in required if not re.search(r["pattern"], text, re.I)]
        present = len(required) - len(missing)
        add("C_REQUIRED", "required elements present", 30, 30 * present / len(required),
            f"{present}/{len(required)} present" + (f"; missing: {missing}" if missing else ""))

    entries = []
    n = 0
    if rub.get("list_expected"):
        entries = split_entries(text)
        n = len(entries)
        emin, emax = rub.get("entry_min", 1), rub.get("entry_max", 10 ** 9)
        add("C_ENTRY_COUNT", "list length in range", 10, 10 if emin <= n <= emax else 0,
            f"{n} entries (allowed {emin} to {emax})")
        if n < emin:
            gates.append(f"G_ENTRIES fewer than {emin} entries (failure: incomplete list)")
        for code, key, name, mx in [
            ("C_TOPIC", "entry_topic_pattern", "each entry names its topic", 10),
            ("C_REASON", "entry_reason_pattern", "each entry gives a reason for its position", 20),
            ("C_LABEL", "entry_label_pattern", "each entry carries its required label", 10),
        ]:
            pat = rub.get(key)
            if pat:
                hits = sum(1 for e in entries if re.search(pat, e, re.I))
                add(code, name, mx, mx * hits / n if n else 0, f"{hits}/{n} entries")
        stages = rub.get("stages", [])
        if stages:
            found = []
            for s in stages:
                for i, e in enumerate(entries):
                    if re.search(s["pattern"], e, re.I):
                        found.append((s["name"], i))
                        break
            ordered = all(a[1] <= b[1] for a, b in zip(found, found[1:]))
            if len(found) == len(stages) and ordered:
                earned = 20
            elif len(found) >= 2 and ordered:
                earned = 10
            else:
                earned = 0
            add("C_STAGE_ORDER", "stages appear in the required order", 20, earned,
                f"found {[s for s, _ in found]} of {[s['name'] for s in stages]}; ordered={ordered}")

    source = rub.get("required_source_pattern")
    if source:
        add("C_SOURCE", "references the required source", 5,
            5 if re.search(source, text, re.I) else 0,
            "required source referenced" if re.search(source, text, re.I) else "required source not referenced")

    if rub.get("require_uncertainty"):
        up = rub.get("uncertainty_pattern", "")
        found_u = bool(up and re.search(up, text, re.I))
        add("C_UNCERTAINTY", "states what was not verified", 10, 10 if found_u else 0,
            "uncertainty stated" if found_u else "no statement of what remains unverified")

    gp = rub.get("guess_pattern")
    if gp:
        p = len(re.findall(gp, text, re.I))
        add("C_NO_GUESSES", "no guesses stated as confirmed facts", 15, 15 - 5 * p,
            f"{p} unhedged claim(s), 5 points each")

    total_max = sum(c["max"] for c in checks)
    total_earned = sum(c["earned"] for c in checks)
    code = round(100 * total_earned / total_max, 1) if total_max else 0.0
    urls = sorted(set(URL_RE.findall(text)))
    return {"gates": gates, "checks": checks, "code": code, "urls": urls, "entries": n}


def url_ok(url):
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, method=method, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=URL_TIMEOUT) as r:
                return 200 <= r.status < 400
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (403, 405, 501):
                continue
            return False
        except Exception:
            return False
    return False


def review_path(path):
    d = os.path.join(os.path.dirname(os.path.abspath(path)), "review")
    return os.path.join(d, os.path.splitext(os.path.basename(path))[0] + ".review.csv")


def read_or_create_review(path, rub):
    rp = review_path(path)
    if not os.path.exists(rp):
        os.makedirs(os.path.dirname(rp), exist_ok=True)
        with open(rp, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["criterion", "question", "score_1_to_5", "notes"])
            for key, q in rub["human_criteria"]:
                w.writerow([key, q, "", ""])
        log(f"human review sheet created: {rp} (fill score_1_to_5, then grade again)")
        return None
    scores = []
    with open(rp, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            v = (row.get("score_1_to_5") or "").strip()
            if v.isdigit() and 1 <= int(v) <= 5:
                scores.append(int(v))
    return sum(scores) / len(scores) if scores else None


def grade_file(path, rub, check_urls=False):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    s = score(text, rub)
    human = read_or_create_review(path, rub)
    human_min = rub["human_min"]
    passed = (not s["gates"]) and s["code"] >= rub["threshold"] and (human is None or human >= human_min)
    url_results = [(u, url_ok(u)) for u in s["urls"]] if (check_urls and s["urls"]) else []
    return {"file": path, "rubric": rub["name"], "gates": s["gates"], "checks": s["checks"],
            "code": s["code"], "human": human, "pass": passed, "urls": s["urls"],
            "url_results": url_results, "check_urls": check_urls, "threshold": rub["threshold"],
            "human_min": human_min}


def report(r):
    print(f"Response: {r['file']}   rubric {r['rubric']}   threshold {r['threshold']}")
    print("Gates: " + ("PASS (none fired)" if not r["gates"] else "FAIL"))
    for g in r["gates"]:
        print(f"  - {g}")
    print(f"Code score: {r['code']:.1f}/100")
    for c in r["checks"]:
        print(f"  [{c['earned']:5.1f}/{c['max']:<3}] {c['code']} {c['name']}: {c['detail']}")
    if r["human"] is None:
        print(f"Human review: sheet at {review_path(r['file'])} (not yet scored)")
    else:
        print(f"Human review mean: {r['human']:.2f} (needs {r['human_min']} or more)")
    if r["check_urls"]:
        if not r["urls"]:
            print("URL check: no URLs in response")
        for u, ok in r["url_results"]:
            print(f"  {'OK  ' if ok else 'FAIL'} {u}")
    else:
        print(f"URL check: not run ({len(r['urls'])} URL(s); add --check-urls)")
    print("RESULT: " + ("PASS" if r["pass"] else "FAIL"))
    print("Not scored by code: accuracy and judgement. See the human review sheet.")


RESULT_HEADER = ["run_at", "prompt_version", "test_set", "rubric_name", "rubric_version",
                 "file", "gates_failed", "code_score", "human_mean", "result"]


def result_row(r, prompt_version, test_set):
    return [ts(), prompt_version, test_set, r["rubric"], RUBRIC_VERSION, r["file"],
            ";".join(r["gates"]), r["code"], "" if r["human"] is None else round(r["human"], 2),
            "PASS" if r["pass"] else "FAIL"]


def calibrate(labels_path, rub):
    base = os.path.dirname(os.path.abspath(labels_path))
    rows, agree, misses = 0, 0, []
    with open(labels_path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rows += 1
            want = row["human_pass"].strip() == "1"
            r = grade_file(os.path.join(base, row["file"].strip()), rub)
            if r["pass"] == want:
                agree += 1
            else:
                misses.append((row["file"], "human PASS" if want else "human FAIL",
                               "grader PASS" if r["pass"] else "grader FAIL", r["code"], r["gates"]))
    pct = 100 * agree / rows if rows else 0
    print(f"Calibration on rubric {rub['name']}: {agree}/{rows} agree ({pct:.0f}%). "
          "Aim for 80% or more before trusting this rubric.")
    for f, h, g, code, gates in misses:
        print(f"  DISAGREE {f}: {h}, {g}, code {code}, gates {gates or 'none'}")
    return 0 if rows and pct >= 80 else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--rubric", default=DEFAULT_RUBRIC)
    ap.add_argument("--check-urls", action="store_true")
    ap.add_argument("--row", action="store_true")
    ap.add_argument("--prompt-version", default="unset")
    ap.add_argument("--test-set", default="unset")
    ap.add_argument("--calibrate", metavar="LABELS_CSV")
    args = ap.parse_args()

    rub = load_rubric(args.rubric)
    if args.calibrate:
        return calibrate(args.calibrate, rub)
    if not args.files:
        ap.error("give a response file or --calibrate")

    status = 0
    for f in args.files:
        if not os.path.isfile(f):
            log(f"cannot read {f}")
            status = 2
            continue
        r = grade_file(f, rub, args.check_urls)
        if args.row:
            buf = io.StringIO()
            csv.writer(buf).writerow(result_row(r, args.prompt_version, args.test_set))
            sys.stdout.write(buf.getvalue())
        else:
            report(r)
        if not r["pass"] and status == 0:
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())

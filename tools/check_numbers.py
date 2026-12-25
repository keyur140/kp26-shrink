#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""Every number on the front page, in the wiki and in the diagrams must come
from somewhere.

  python3 tools/check_numbers.py           check, and print a summary
  python3 tools/check_numbers.py --list    also print each number with its source

Pages that are checked: README.md, docs/wiki/*.md, assets/*.svg

Numbers that are checked, because they read like a measurement:

  a shrink ratio       x23.47   (written with the multiplication sign or an x)
  a quality value      40.32 dB
  a size               33,628 bytes    139.18 MB    4 GiB
  a count of tests     100 tests
  the collision demo   137,450 collisions
  the checklist score  10 of 20

Where a number may come from:

  1. A saved result: benchmark/RESULTS.json, benchmark/ADAPTIVE_EXPERIMENT.json
     and benchmark/RERUN_*.json. Only the result of each row counts, not the
     candidates that were tried and not chosen. A ratio may also be worked out
     from two sizes that stand in the same row. A page may round a ratio or a
     quality value: x1,564 stands for 1563.64.
  2. A setting, read from the code: the quality limits and the size limits.
  3. A count that this tool makes itself: the tests in tests/, the collisions
     of kp26atom.hash_only_test(), the "yes" rows of the checklist page.
  4. A written record: tools/recorded_numbers.json names the numbers that
     exist only on a dated page (the phone test, the real video), and this
     tool makes sure that the page it names really holds each of them.

A number that is found in none of these fails the check.

This is a screen, not a proof. A number passes when the same value exists in a
result, a setting or a record. The tool cannot know whether it is the right
value for the sentence it stands in. And a number in a written record is only
as good as that record: there is no result file behind it.
"""
import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECORDED = "tools/recorded_numbers.json"
RESULT_FILES = ("benchmark/RESULTS.json", "benchmark/ADAPTIVE_EXPERIMENT.json")
RERUN_GLOB = "benchmark/RERUN_*.json"
CHECKLIST_PAGE = "docs/wiki/KP26-checklist.md"

# ---------------- what a number on a page looks like ----------------
_INT = r"\d{1,3}(?:,\d{3})+|\d+"
_NUM = rf"(?:{_INT})(?:\.\d+)?"
CLASSES = {
    # A ratio: the sign must not follow a letter or a digit ("4x4", "libx264"),
    # and the number must not run on into a name ("x86_64").
    "ratio": re.compile(rf"(?<![0-9A-Za-z_.])[×x]\s?({_NUM})(?![\dA-Za-z_])"),
    "db": re.compile(rf"(?<![\w.,])({_NUM})\s?dB\b"),
    "bytes": re.compile(rf"(?<![\w.,])({_INT})\s?(?:bytes|B)\b"),
    "size": re.compile(rf"(?<![\w.,])({_NUM})\s?(kB|KB|MB|GB|KiB|MiB|GiB)\b"),
}
# Counts that this tool works out itself. Each pattern has one group.
COUNTS = {
    "tests": (re.compile(rf"(?<![\w.,])({_INT})\s+tests\b"),
              re.compile(r"tests-(\d+)%20passing")),
    "collisions": (re.compile(rf"(?<![\w.,])({_INT})\s+collisions\b"),),
    "checklist": (re.compile(r"(?<![\w.,])(\d+) of (?:the )?20\b"),
                  re.compile(r"checklist-(\d+)%20of%2020")),
}
URL = re.compile(r"https?://[^\s)>\"']+")


def number(text):
    return Decimal(text.replace(",", ""))


def strip_tags(svg):
    """The words of a diagram, with every tag replaced by spaces of the same
    length, so that positions in the text stay the same."""
    return re.sub(r"<[^>]*>", lambda m: " " * len(m.group(0)), svg)


def find_numbers(text):
    """[(class, value, unit, position, as written)] for the four classes.
    Addresses are skipped: a DOI or a link is not a measurement."""
    masked = URL.sub(lambda m: " " * len(m.group(0)), text)
    found = []
    for cls, pattern in CLASSES.items():
        for m in pattern.finditer(masked):
            unit = m.group(2) if cls == "size" else None
            found.append((cls, number(m.group(1)), unit, m.start(), m.group(0)))
    return sorted(found, key=lambda f: f[3])


def find_counts(text):
    """[(name, value, position, as written)] for the counts. Addresses are
    read here too, because a badge carries its number in its address."""
    found = []
    for name, patterns in COUNTS.items():
        for pattern in patterns:
            for m in pattern.finditer(text):
                found.append((name, int(m.group(1).replace(",", "")),
                              m.start(), m.group(0)))
    return sorted(found, key=lambda f: f[2])


# ---------------- what is known ----------------
class Known:
    """The values a page may show, each with the place it comes from."""
    SETTING, RECORD, RESULT = 0, 1, 2       # which source is named first

    def __init__(self):
        self.values = {cls: [] for cls in CLASSES}   # (value, unit, source, kind)
        self.counts = {}                             # name -> (value, source)

    def add(self, cls, value, source, kind, unit=None):
        self.values[cls].append((Decimal(str(value)), unit, source, kind))

    def source_of(self, cls, value, unit):
        """Where `value` comes from, or None. The same value is looked for
        first. Only then may a ratio or a quality value be a rounded one:
        rounded to the digits that the page shows."""
        same = [(kind, source) for known, u, source, kind in self.values[cls]
                if u == unit and known == value]
        if same:
            return self._first(same)
        if cls not in ("ratio", "db"):
            return None
        step = Decimal(1).scaleb(value.as_tuple().exponent)
        near = [(kind, source) for known, u, source, kind in self.values[cls]
                if any(known.quantize(step, rounding=rule) == value
                       for rule in (ROUND_HALF_UP, ROUND_HALF_EVEN))]
        return self._first(near) if near else None

    @staticmethod
    def _first(found):
        """The source to name: a setting before a record before a result. When
        several sources of that kind hold the value, the first one found is
        named and the others are counted."""
        best = min(kind for kind, _ in found)
        sources = list(dict.fromkeys(s for kind, s in found if kind == best))
        more = f" (and {len(sources) - 1} more)" if len(sources) > 1 else ""
        return sources[0] + more


def _walk(node, path=()):
    """Every value of a result file with the keys that lead to it. The
    candidates that were tried and not chosen are left out."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k != "candidates":
                yield from _walk(v, path + (str(k),))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, path + (f"[{i}]",))
    else:
        yield path, node


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _sizes_of(row):
    """The sizes that stand directly in one row, or one level below it in a
    table of sizes ("plain_bytes")."""
    out = {}
    for k, v in row.items():
        if _is_number(v) and isinstance(v, int) and re.search(r"bytes|^original$", k):
            out[k] = v
        elif isinstance(v, dict) and "bytes" in k:
            for k2, v2 in v.items():
                if isinstance(v2, int) and not isinstance(v2, bool):
                    out[f"{k}.{k2}"] = v2
    return out


def add_result_file(known, root, name):
    data = json.loads((Path(root) / name).read_text(encoding="utf-8"))
    for path, v in _walk(data):
        if not _is_number(v):
            continue
        key = path[-1]
        where = f"{name}: {'.'.join(path)}"
        near = " ".join(path[-2:])
        if isinstance(v, int) and re.search(r"bytes|^original$|_total", near):
            known.add("bytes", v, where, Known.RESULT)
        if "ratio" in key:
            known.add("ratio", v, where, Known.RESULT)
        if key.endswith("_db"):
            known.add("db", v, where, Known.RESULT)

    def rows(node):
        if isinstance(node, dict):
            yield node
            for k, v in node.items():
                if k != "candidates":
                    yield from rows(v)
        elif isinstance(node, list):
            for v in node:
                yield from rows(v)

    for row in rows(data):
        sizes = _sizes_of(row)
        original = sizes.get("original_bytes", sizes.get("original"))
        if not original:
            continue
        label = row.get("file") or row.get("asset") or ""
        for k, size in sizes.items():
            if size and k not in ("original_bytes", "original"):
                known.values["ratio"].append(
                    (Decimal(original) / Decimal(size), None,
                     f"{name}: {label} original / {k}".replace("  ", " "),
                     Known.RESULT))


def add_settings(known, root):
    """The limits, read from the code itself. A setting that cannot be found
    is an error: then this tool has to be brought up to date."""
    root = Path(root)
    sys.path.insert(0, str(root))
    try:
        import kp26shrink
        import kp26store
        import kp26verify
    finally:
        sys.path.remove(str(root))
    small, tiny = kp26shrink.FLOORS["small"], kp26shrink.FLOORS["tiny"]
    tolerance = kp26shrink.SEGMENT_TOLERANCE_DB
    for value, what in ((small, "FLOORS['small']"), (tiny, "FLOORS['tiny']"),
                        (tolerance, "SEGMENT_TOLERANCE_DB"),
                        (small - tolerance, "FLOORS['small'] - SEGMENT_TOLERANCE_DB"),
                        (tiny - tolerance, "FLOORS['tiny'] - SEGMENT_TOLERANCE_DB")):
        known.add("db", value, f"kp26shrink.py: {what}", Known.SETTING)
    engine = (root / "kp26shrink.py").read_text(encoding="utf-8")
    m = re.search(r"cap\(c\) >= best_q - (\d+)\b", engine)
    if not m:
        raise SystemExit("setting not found in kp26shrink.py: the tolerance "
                         "of the 'balanced' profile")
    within = int(m.group(1))
    known.add("db", within, "kp26shrink.py: 'balanced' profile", Known.SETTING)
    m = re.search(r'cap = lambda c: min\(c\["quality_db"\] or (\d+), (\d+)\)', engine)
    if not m or m.group(1) != m.group(2):
        raise SystemExit("setting not found in kp26shrink.py: what a lossless "
                         "way counts as in the 'balanced' profile")
    top = int(m.group(1))
    known.add("db", top, "kp26shrink.py: 'balanced' profile, a lossless way counts as",
              Known.SETTING)
    known.add("db", top - within, "kp26shrink.py: 'balanced' profile, the lowest "
              "quality that can still win beside a lossless way", Known.SETTING)
    gib = 1024 ** 3
    for value, what in ((kp26shrink.MAX_UNPACKED_BYTES, "kp26shrink.py: MAX_UNPACKED_BYTES"),
                        (kp26verify.MAX_EXTRACTED, "kp26verify.py: MAX_EXTRACTED")):
        if value % gib:
            raise SystemExit(f"{what} is no longer a whole number of GiB")
        known.add("size", value // gib, what, Known.SETTING, "GiB")
    for value, what in ((kp26store.MIN_CHUNK, "kp26store.py: MIN_CHUNK"),
                        (kp26store.MAX_CHUNK, "kp26store.py: MAX_CHUNK")):
        known.add("size", value // 1024, what, Known.SETTING, "KiB")
    app = (root / "app" / "app.js").read_text(encoding="utf-8")
    m = re.search(r'const floorDb=packMode==="max"\?(\d+):(\d+);', app)
    if not m:
        raise SystemExit("setting not found in app/app.js: the quality limits")
    known.add("db", int(m.group(1)), "app/app.js: quality limit of Max", Known.SETTING)
    known.add("db", int(m.group(2)), "app/app.js: quality limit of Smart", Known.SETTING)
    m = re.search(r"const MAX_RESTORE_BYTES=(\d+)\*1024\*\*3;", app)
    if not m:
        raise SystemExit("setting not found in app/app.js: MAX_RESTORE_BYTES")
    known.add("size", int(m.group(1)), "app/app.js: MAX_RESTORE_BYTES", Known.SETTING, "GiB")


def count_tests(root):
    """The number of tests: every `def test_...(self` in tests/*.py."""
    return sum(len(re.findall(r"^\s+def test_\w+\(self", p.read_text(encoding="utf-8"), re.M))
               for p in sorted((Path(root) / "tests").glob("test_*.py")))


def count_checklist(root):
    """The rows of the checklist page that say yes."""
    text = (Path(root) / CHECKLIST_PAGE).read_text(encoding="utf-8")
    return len(re.findall(r"^\| ✅ \d+\. ", text, re.M))


def add_counts(known, root):
    root = Path(root)
    known.counts["tests"] = (count_tests(root), "tests/: the tests counted")
    sys.path.insert(0, str(root))
    try:
        import kp26atom
    finally:
        sys.path.remove(str(root))
    known.counts["collisions"] = (kp26atom.hash_only_test()["collisions"],
                                  "kp26atom.hash_only_test()")
    known.counts["checklist"] = (count_checklist(root),
                                 f"{CHECKLIST_PAGE}: the rows that say yes")


def add_recorded(known, root):
    """Numbers that exist only as a written record. Each one must really
    stand on the page that is named as its record. Returns the problems."""
    root, problems = Path(root), []
    spec = json.loads((root / RECORDED).read_text(encoding="utf-8"))
    for entry in spec["records"]:
        record = entry["record"]
        page = root / record
        if not page.is_file():
            problems.append(f"{RECORDED}: the record {record} does not exist")
            continue
        on_page = {(c, v, u) for c, v, u, _, _ in
                   find_numbers(page.read_text(encoding="utf-8"))}
        for written in entry["numbers"]:
            parsed = find_numbers(written)
            if len(parsed) != 1:
                problems.append(f"{RECORDED}: {written!r} is not one number "
                                "with its unit")
                continue
            cls, value, unit, _, _ = parsed[0]
            if (cls, value, unit) not in on_page:
                problems.append(f"{RECORDED}: {written!r} is not on its "
                                f"record page {record}")
                continue
            known.add(cls, value, f"written record {record} ({entry['what']})",
                      Known.RECORD, unit)
    return problems


def everything_known(root=ROOT):
    """(Known, problems found while collecting)."""
    root = Path(root)
    known = Known()
    for name in RESULT_FILES:
        add_result_file(known, root, name)
    for path in sorted(root.glob(RERUN_GLOB)):
        add_result_file(known, root, path.relative_to(root).as_posix())
    add_settings(known, root)
    add_counts(known, root)
    return known, add_recorded(known, root)


# ---------------- the check ----------------
def pages(root=ROOT):
    root = Path(root)
    return ([root / "README.md"] + sorted((root / "docs" / "wiki").glob("*.md"))
            + sorted((root / "assets").glob("*.svg")))


def check(root=ROOT):
    """(problems, traced): two lists. `traced` holds one line for each number
    that was found, with the place it comes from."""
    root = Path(root)
    known, problems = everything_known(root)
    traced = []
    for page in pages(root):
        name = page.relative_to(root).as_posix()
        text = page.read_text(encoding="utf-8")
        if page.suffix == ".svg":
            text = strip_tags(text)
        line_of = lambda pos: text.count("\n", 0, pos) + 1
        for cls, value, unit, pos, written in find_numbers(text):
            source = known.source_of(cls, value, unit)
            where = f"{name}:{line_of(pos)}"
            if source is None:
                problems.append(f"{where}: {written.strip()!r} is in no saved "
                                "result, setting or written record")
            else:
                traced.append(f"{where}: {written.strip()}  <-  {source}")
        for kind, value, pos, written in find_counts(text):
            want, source = known.counts[kind]
            where = f"{name}:{line_of(pos)}"
            if value != want:
                problems.append(f"{where}: {written.strip()!r} should be "
                                f"{want} ({source})")
            else:
                traced.append(f"{where}: {written.strip()}  <-  {source}")
    return problems, traced


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--list", action="store_true",
                    help="print every number with the place it comes from")
    args = ap.parse_args(argv)
    problems, traced = check()
    if args.list:
        for line in traced:
            print(line)
    print(f"{len(traced)} numbers traced on {len(pages())} pages")
    if problems:
        print(f"NUMBERS: {len(problems)} problem(s)")
        for p in problems:
            print("  " + p)
        return 1
    print("NUMBERS: every number on the pages comes from a saved result, "
          "a setting, a count or a named record")
    return 0


if __name__ == "__main__":
    sys.exit(main())

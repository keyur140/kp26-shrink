#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""One list with the SHA-256 of every file of the repository.

  python3 tools/sums.py            write SHA256SUMS.txt
  python3 tools/sums.py --check    compare the repository with SHA256SUMS.txt

The list has one line for each file, in the form that `sha256sum -c` reads:

  <64 hex characters><two spaces><path>

Which files: everything git tracks, and every new file that git does not
ignore. SHA256SUMS.txt itself is left out, because a file cannot hold its
own hash. Without git (a downloaded zip) the listed files are still checked;
only the search for files that are missing from the list is skipped, and the
tool says so.

--check fails when a file has another hash, when a listed file is gone, or
when a file of the repository is not in the list. It prints every difference.

What this proves, and what not: the list shows that the files are the same as
when the list was written. It cannot vouch for itself. Someone who can change
a file can also change the list. For that, compare the list with a copy from a
place you trust: the release on GitHub, or the archived copy on Zenodo.
"""
import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST_NAME = "SHA256SUMS.txt"
LINE = re.compile(r"([0-9a-f]{64})  (.+)\Z")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def repository_files(root=ROOT):
    """The paths git knows in `root` (tracked, or new and not ignored), sorted.
    Returns None when git cannot answer, for example in an unpacked zip."""
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others",
             "--exclude-standard"],
            capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    names = {n for n in out.decode("utf-8").split("\0") if n}
    # A tracked file that was deleted is still "cached": it is no file now.
    return sorted(n for n in names
                  if n != LIST_NAME and (Path(root) / n).is_file())


def make_list(root=ROOT, names=None):
    """The text of the list for `names` (default: the repository's files)."""
    if names is None:
        names = repository_files(root)
        if names is None:
            raise SystemExit("git is needed to write the list: it says which "
                             "files belong to the repository.")
    for n in names:
        if "\n" in n or "\r" in n:
            raise SystemExit(f"a file name with a line break cannot be listed: {n!r}")
    return "".join(f"{sha256_of(Path(root) / n)}  {n}\n" for n in sorted(names))


def read_list(text):
    """{path: sha256} from the text of a list. Raises ValueError on a line
    that is not in the form `<sha256>  <path>`, and on a path listed twice."""
    listed = {}
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    for i, line in enumerate(lines, 1):
        m = LINE.match(line)
        if not m:
            raise ValueError(f"line {i} is not '<sha256>  <path>': {line[:80]!r}")
        if m.group(2) in listed:
            raise ValueError(f"line {i}: {m.group(2)!r} is listed twice")
        listed[m.group(2)] = m.group(1)
    return listed


def check(root=ROOT, names=None):
    """Compare `root` with its list. Returns (problems, notes): two lists of
    sentences. No problems means that every file matches."""
    root = Path(root)
    list_path = root / LIST_NAME
    if not list_path.is_file():
        return [f"{LIST_NAME} is missing"], []
    try:
        listed = read_list(list_path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        return [f"{LIST_NAME} cannot be read: {e}"], []
    problems, notes = [], []
    for name, want in sorted(listed.items()):
        path = root / name
        if ".." in Path(name).parts or Path(name).is_absolute():
            problems.append(f"not a path inside the repository: {name}")
        elif not path.is_file():
            problems.append(f"listed, but not there: {name}")
        elif sha256_of(path) != want:
            problems.append(f"changed: {name}")
    if names is None:
        names = repository_files(root)
    if names is None:
        notes.append("git is not available here, so files that are missing "
                     "from the list could not be looked for")
    else:
        for name in names:
            if name not in listed:
                problems.append(f"not in the list: {name}")
    notes.append(f"{len(listed)} files listed")
    return problems, notes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true",
                    help="compare the repository with SHA256SUMS.txt and change nothing")
    args = ap.parse_args(argv)
    if args.check:
        problems, notes = check()
        for n in notes:
            print(n)
        if problems:
            print(f"SHA256SUMS: {len(problems)} difference(s)")
            for p in problems:
                print("  " + p)
            print("If the changes are meant, run: python3 tools/sums.py")
            return 1
        print("SHA256SUMS: every file matches")
        return 0
    text = make_list()
    (ROOT / LIST_NAME).write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {LIST_NAME}: {text.count(chr(10))} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())

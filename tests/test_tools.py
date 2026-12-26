#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the two checkers of the repository itself:

  tools/sums.py           one list with the SHA-256 of every file
  tools/check_numbers.py  every number on the pages comes from somewhere

A checker that cannot fail checks nothing. So each of these tests breaks
something on purpose and expects the checker to say so.

And of the PDFs: the two that were uploaded to OSF stay byte for byte as
they are, and the corrected copies are what tools/generate_pdfs.py makes.

And of the package for PyPI: it names what it needs, and its page works there."""
import hashlib, json, re, shutil, subprocess, sys, tempfile, unicodedata, unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import check_numbers as cn
import generate_pdfs
import sums


class TestSums(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)
        (self.dir / "sub").mkdir()
        (self.dir / "a.txt").write_bytes(b"alpha\n")
        (self.dir / "sub" / "b.bin").write_bytes(bytes(range(256)))
        self.names = ["a.txt", "sub/b.bin"]
        (self.dir / sums.LIST_NAME).write_text(
            sums.make_list(self.dir, self.names), encoding="utf-8")

    def tearDown(self):
        self.td.cleanup()

    def problems(self, names=None):
        return sums.check(self.dir, self.names if names is None else names)[0]

    def test_an_unchanged_folder_passes(self):
        self.assertEqual(self.problems(), [])

    def test_the_list_is_what_sha256sum_reads(self):
        text = (self.dir / sums.LIST_NAME).read_text(encoding="utf-8")
        self.assertEqual(text, "".join(
            f"{hashlib.sha256(data).hexdigest()}  {name}\n"
            for name, data in (("a.txt", b"alpha\n"), ("sub/b.bin", bytes(range(256))))))
        if shutil.which("sha256sum"):
            r = subprocess.run(["sha256sum", "-c", "--quiet", sums.LIST_NAME],
                               cwd=self.dir, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_one_changed_byte_is_found(self):
        (self.dir / "sub" / "b.bin").write_bytes(bytes(range(255)) + b"\x00")
        self.assertEqual(self.problems(), ["changed: sub/b.bin"])

    def test_a_missing_file_is_found(self):
        (self.dir / "a.txt").unlink()
        self.assertEqual(self.problems(["sub/b.bin"]), ["listed, but not there: a.txt"])

    def test_a_file_that_is_not_listed_is_found(self):
        (self.dir / "new.txt").write_bytes(b"new")
        self.assertEqual(self.problems(self.names + ["new.txt"]),
                         ["not in the list: new.txt"])

    def test_a_missing_list_is_a_problem(self):
        (self.dir / sums.LIST_NAME).unlink()
        self.assertEqual(self.problems(), [f"{sums.LIST_NAME} is missing"])

    def test_a_damaged_list_is_a_problem_not_a_pass(self):
        for text in ("not a list\n", "abc  a.txt\n",
                     "0" * 64 + " a.txt\n",                      # one space only
                     "0" * 64 + "  a.txt\n" + "1" * 64 + "  a.txt\n"):   # twice
            with self.subTest(text=text[:20]):
                (self.dir / sums.LIST_NAME).write_text(text, encoding="utf-8")
                found = self.problems()
                self.assertEqual(len(found), 1)
                self.assertIn("cannot be read", found[0])

    def test_a_path_that_leaves_the_folder_is_refused(self):
        outside = self.dir.parent / "outside-of-the-list.txt"
        outside.write_bytes(b"x")
        try:
            (self.dir / sums.LIST_NAME).write_text(
                hashlib.sha256(b"x").hexdigest() + "  ../outside-of-the-list.txt\n",
                encoding="utf-8")
            self.assertEqual(self.problems([]), [
                "not a path inside the repository: ../outside-of-the-list.txt"])
        finally:
            outside.unlink()

    def test_without_git_the_tool_says_what_it_could_not_do(self):
        # The temporary folder is no git repository.
        problems, notes = sums.check(self.dir)
        if sums.repository_files(self.dir) is None:
            self.assertEqual(problems, [])
            self.assertTrue(any("git is not available" in n for n in notes))

    def test_the_list_of_this_repository_is_well_formed(self):
        path = ROOT / sums.LIST_NAME
        listed = sums.read_list(path.read_text(encoding="utf-8"))
        self.assertGreater(len(listed), 50)
        self.assertEqual(list(listed), sorted(listed))
        self.assertNotIn(sums.LIST_NAME, listed)
        for name in ("kp26shrink.py", "kp26verify.py", "app/app.js", "docs/app.js",
                     "docs/version.json", "README.md", "LICENSE"):
            self.assertIn(name, listed)


class TestFindingNumbers(unittest.TestCase):
    def found(self, text):
        return [(c, str(v), u) for c, v, u, _, _ in cn.find_numbers(text)]

    def test_the_four_kinds(self):
        self.assertEqual(self.found("×23.47 and x1,564, at 40.32 dB: 33,628 bytes, "
                                    "42,045 B, 139.18 MB or 4 GiB"),
                         [("ratio", "23.47", None), ("ratio", "1564", None),
                          ("db", "40.32", None), ("bytes", "33628", None),
                          ("bytes", "42045", None), ("size", "139.18", "MB"),
                          ("size", "4", "GiB")])

    def test_what_is_not_a_measurement(self):
        for text in ("a 4×4 grid of tiles", "2320×1080 pixels", "libx264 and x86_64",
                     "0x04034b50", "DOI https://doi.org/10.5281/zenodo.25616748",
                     "see https://example.org/x99.9/40.32 for it",
                     "SHA-256, RFC 6962, CC BY-NC-ND 4.0, Python 3.10"):
            with self.subTest(text=text):
                self.assertEqual(self.found(text), [])

    def test_counts(self):
        text = ("100 tests pass. badge/tests-94%20passing. 137,450 collisions. "
                "It meets 10 of 20 points, 10 of the 20. checklist-9%20of%2020")
        self.assertEqual([(n, v) for n, v, _, _ in cn.find_counts(text)],
                         [("tests", 100), ("tests", 94), ("collisions", 137450),
                          ("checklist", 10), ("checklist", 10), ("checklist", 9)])

    def test_a_diagram_is_read_without_its_tags(self):
        svg = '<svg><text x="4" y="40.32">×12.13</text><rect width="33628"/></svg>'
        self.assertEqual(self.found(cn.strip_tags(svg)), [("ratio", "12.13", None)])
        self.assertEqual(len(cn.strip_tags(svg)), len(svg))


class TestWhereANumberComesFrom(unittest.TestCase):
    def setUp(self):
        self.known = cn.Known()
        self.known.add("ratio", 1563.64, "result A", cn.Known.RESULT)
        self.known.add("ratio", 12.13, "result B", cn.Known.RESULT)
        self.known.add("db", 43.01, "result C", cn.Known.RESULT)
        self.known.add("db", 30.0, "setting D", cn.Known.SETTING)
        self.known.add("db", 30.2, "result E", cn.Known.RESULT)
        self.known.add("bytes", 33628, "result F", cn.Known.RESULT)
        self.known.add("size", "139.18", "record G", cn.Known.RECORD, "MB")

    def source(self, cls, value, unit=None):
        return self.known.source_of(cls, Decimal(value), unit)

    def test_a_ratio_or_a_quality_may_be_rounded_as_the_page_shows_it(self):
        self.assertEqual(self.source("ratio", "1563.64"), "result A")
        self.assertEqual(self.source("ratio", "1564"), "result A")
        self.assertEqual(self.source("ratio", "12.1"), "result B")
        self.assertEqual(self.source("db", "43.0"), "result C")

    def test_a_wrong_number_has_no_source(self):
        for cls, value in (("ratio", "1565"), ("ratio", "12.2"), ("ratio", "12.14"),
                           ("db", "43.1"), ("bytes", "33629"), ("bytes", "3362")):
            with self.subTest(cls=cls, value=value):
                self.assertIsNone(self.source(cls, value))

    def test_a_size_is_never_rounded_and_needs_its_unit(self):
        self.assertEqual(self.source("size", "139.18", "MB"), "record G")
        self.assertIsNone(self.source("size", "139.2", "MB"))
        self.assertIsNone(self.source("size", "139.18", "GB"))

    def test_the_same_value_wins_over_a_rounded_one(self):
        # "30 dB" is the setting, not the result of 30.2 dB rounded down.
        self.assertEqual(self.source("db", "30"), "setting D")


class TestWrittenRecords(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)
        (self.dir / "tools").mkdir()
        (self.dir / "docs").mkdir()
        (self.dir / "docs" / "RECORD.md").write_text(
            "| Library | **×23.47** |\n| Before | 139.18 MB |\n", encoding="utf-8")

    def tearDown(self):
        self.td.cleanup()

    def problems(self, numbers, record="docs/RECORD.md"):
        (self.dir / cn.RECORDED).write_text(json.dumps({"records": [
            {"what": "a test", "record": record, "numbers": numbers}]}),
            encoding="utf-8")
        known = cn.Known()
        return cn.add_recorded(known, self.dir), known

    def test_a_number_on_its_record_page_is_accepted(self):
        problems, known = self.problems(["x23.47", "139.18 MB"])
        self.assertEqual(problems, [])
        self.assertIn("docs/RECORD.md", known.source_of("ratio", Decimal("23.47"), None))
        self.assertIn("docs/RECORD.md", known.source_of("size", Decimal("139.18"), "MB"))

    def test_a_number_that_its_record_does_not_hold_is_a_problem(self):
        for numbers in (["x23.48"], ["139.18 GB"], ["23.47"], ["x1 and x2"]):
            with self.subTest(numbers=numbers):
                problems, known = self.problems(numbers)
                self.assertEqual(len(problems), 1)
                self.assertIsNone(known.source_of("ratio", Decimal("23.48"), None))

    def test_a_record_that_does_not_exist_is_a_problem(self):
        problems, _ = self.problems(["x23.47"], record="docs/NOT_THERE.md")
        self.assertEqual(len(problems), 1)
        self.assertIn("does not exist", problems[0])


class TestTheRepositoryItself(unittest.TestCase):
    def test_every_number_on_the_pages_is_traced(self):
        problems, traced = cn.check(ROOT)
        self.assertEqual(problems, [])
        self.assertGreater(len(traced), 100)

    def test_the_count_of_tests_is_the_real_one(self):
        # The pages show the number that check_numbers counts. It has to be
        # the number of tests that really run.
        suite = unittest.TestLoader().discover(str(ROOT / "tests"))
        self.assertEqual(cn.count_tests(ROOT), suite.countTestCases())

    def test_the_checklist_score_is_counted_from_its_page(self):
        text = (ROOT / cn.CHECKLIST_PAGE).read_text(encoding="utf-8")
        yes, no = cn.count_checklist(ROOT), text.count("\n| ❌ ")
        self.assertEqual(yes + no, 20)
        self.assertIn(f"**Score: {yes} yes, {no} not yet.**", text)

    def test_no_file_holds_hidden_characters(self):
        # On 26 December 2026 the front pages of other repositories held codes
        # for the colours of a terminal. A browser does not show them, and a
        # reader or a program that copies the text gets them all the same.
        found = []
        for line in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
            name = line.split("  ", 1)[1]
            data = (ROOT / name).read_bytes()
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                continue                       # a picture, a PDF or another file that is no text
            for at, sign in enumerate(text):
                if sign not in "\n\t" and (unicodedata.category(sign) in ("Cc", "Cf") or sign in "\u2028\u2029"):
                    found.append(f"{name}, line {text.count(chr(10), 0, at) + 1}: U+{ord(sign):04X}")
        self.assertEqual(found, [])

    def test_a_wrong_number_on_a_page_fails_the_check(self):
        with tempfile.TemporaryDirectory() as td:
            copy = Path(td) / "repo"
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(
                ".git", "__pycache__", "*.kp26", "corpus", "atom", "*.pdf", "android"))
            page = copy / "docs" / "wiki" / "Home.md"
            page.write_text(page.read_text(encoding="utf-8")
                            + "\nIt shrinks every file ×77.77, to 12,345,678 bytes, "
                              "at 99.9 dB, and 9,999 tests say so.\n", encoding="utf-8")
            problems, _ = cn.check(copy)
        self.assertEqual(len(problems), 4, problems)
        for part in ("×77.77", "12,345,678 bytes", "99.9 dB", "9,999 tests"):
            self.assertTrue(any(part in p and "docs/wiki/Home.md" in p for p in problems),
                            (part, problems))


class TestThePdfs(unittest.TestCase):
    def test_the_two_pdfs_on_osf_are_never_changed(self):
        """They are files of record: uploaded to OSF and attached to release
        v1.1.0 on 24 December 2026. The script that made them must refuse to
        write them again."""
        first = {
            "KP26_Shrink_Report_2026-12-24.pdf":
                "49e7c5e35c428a3c8d3578455eea5ef4c11f81bc3697dee3eb9ab7aa96981802",
            "OSF_Registration_KP26_Shrink.pdf":
                "eb384efcd6980deeb134631ffdf02eeb39bf9d4c72cf35971fad27615003f9e7",
        }
        self.assertEqual(generate_pdfs.FIRST_PDFS, first)
        for name, digest in first.items():
            data = (ROOT / "docs" / name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, name)
            with tempfile.TemporaryDirectory() as td:
                with self.assertRaises(SystemExit):
                    generate_pdfs._target(td, name)
                self.assertEqual(list(Path(td).iterdir()), [])
        self.assertNotIn(generate_pdfs.REPORT_NAME, first)
        self.assertNotIn(generate_pdfs.OSF_NAME, first)

    def test_the_corrected_pdfs_are_what_the_script_makes(self):
        with tempfile.TemporaryDirectory() as td:
            generate_pdfs.report(td)
            generate_pdfs.osf(td)
            made = sorted(p.name for p in Path(td).iterdir())
            self.assertEqual(made, sorted([generate_pdfs.REPORT_NAME, generate_pdfs.OSF_NAME]))
            for name in made:
                self.assertEqual((Path(td) / name).read_bytes(),
                                 (ROOT / "docs" / name).read_bytes(),
                                 f"docs/{name} is not what tools/generate_pdfs.py makes: "
                                 "run the script again")


class TestTheRerunTool(unittest.TestCase):
    def test_a_saved_run_is_never_replaced(self):
        """A saved run is a dated record. Asked to write where one already
        lies, the tool stops before it runs anything and changes nothing."""
        import datetime, re
        version = re.search(r'^VERSION = "([^"-]+)', (ROOT / "kp26shrink.py").read_text(), re.M).group(1)
        with tempfile.TemporaryDirectory() as td:
            copy = Path(td)
            (copy / "tools").mkdir()
            (copy / "benchmark").mkdir()
            shutil.copy(ROOT / "tools" / "rerun_benchmark.py", copy / "tools")
            shutil.copy(ROOT / "kp26shrink.py", copy)
            shutil.copy(ROOT / "benchmark" / "RESULTS.json", copy / "benchmark")
            now = datetime.datetime.now(datetime.timezone.utc)
            days = {now.date().isoformat(),      # and tomorrow's, should midnight fall in between
                    (now + datetime.timedelta(minutes=10)).date().isoformat()}
            records = [copy / "benchmark" / f"RERUN_{day}_engine-{version}.json" for day in days]
            for record in records:
                record.write_text("an earlier record\n")
            before = sorted(f.name for f in (copy / "benchmark").iterdir())
            done = subprocess.run([sys.executable, str(copy / "tools" / "rerun_benchmark.py"), "--write"],
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
            self.assertIn("is already there", done.stderr)
            self.assertIn("not replaced", done.stderr)
            self.assertEqual(done.stdout, "")            # nothing was run
            for record in records:
                self.assertEqual(record.read_text(), "an earlier record\n")
            self.assertEqual(sorted(f.name for f in (copy / "benchmark").iterdir()), before)

    def test_the_earlier_record_keeps_its_name_and_its_engine(self):
        """The run of 25 December was made with engine 0.5.2 and stays as it
        was written; a run with a later engine gets a name of its own."""
        earlier = json.loads((ROOT / "benchmark" / "RERUN_2026-12-25.json").read_text())
        self.assertEqual(earlier["environment"]["engine"], "0.5.2-intelligent")
        tool = (ROOT / "tools" / "rerun_benchmark.py").read_text()
        self.assertIn('f"RERUN_{today}_engine-{engine.VERSION.split(\'-\')[0]}.json"', tool)


class TestPackage(unittest.TestCase):
    PROJECT = (ROOT / "pyproject.toml").read_text(encoding="utf-8")

    def test_the_package_brings_what_it_needs(self):
        """1.3.0 and 1.3.1 named nothing: photos and sounds stopped with an error (P9)."""
        named = json.loads(re.search(r"^dependencies = (\[.*\])$", self.PROJECT, re.M).group(1))
        listed = [line for line in (ROOT / "requirements.txt").read_text().splitlines() if line and line[0] != "#"]
        self.assertEqual(named, listed)

    def test_the_release_has_one_number_and_its_page_works_on_pypi(self):
        number = re.search(r'^version = "(.+)"$', self.PROJECT, re.M).group(1)
        self.assertIn(f"\nversion: {number}\n", (ROOT / "CITATION.cff").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((ROOT / "codemeta.json").read_text(encoding="utf-8"))["version"], number)
        self.assertTrue((ROOT / f"docs/RELEASE_v{number}.md").is_file())
        page = (ROOT / re.search(r'^readme = "(.+)"$', self.PROJECT, re.M).group(1)).read_text(encoding="utf-8")
        links = re.findall(r"\]\(([^)]*)\)", page)
        self.assertGreater(len(links), 5)
        for link in links:                               # PyPI knows no other file of this repository
            self.assertRegex(link, r"^https://")


if __name__ == "__main__":
    unittest.main()

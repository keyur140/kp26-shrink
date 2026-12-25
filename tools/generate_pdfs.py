#!/usr/bin/env python3
# KP26 Shrink: generate colourful author PDFs (report + OSF pack).
# Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent)
# ORCID: https://orcid.org/0009-0008-5261-043X
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""Zero-dependency ASCII PDF writer.

Output is deliberately plain ASCII (uncompressed content streams, built-in
Helvetica) so the PDFs are text-extractable and can travel through UTF-8
only file-push tooling. Run: python3 tools/generate_pdfs.py

It writes the two corrected PDFs of 25 December 2026 into docs/:

    KP26_Shrink_Report_2026-12-25.pdf
    OSF_Registration_KP26_Shrink_2026-12-25.pdf

The two PDFs of 24 December 2026 (KP26_Shrink_Report_2026-12-24.pdf and
OSF_Registration_KP26_Shrink.pdf) were uploaded to OSF and attached to
release v1.1.0. This script never writes them: they stay byte for byte as
they were. They were made by this script as it was at that release, and it
still makes exactly those two files:

    git show v1.1.0:tools/generate_pdfs.py

The same text gives the same bytes: nothing in a PDF depends on the day or
the machine. tests/test_tools.py checks that the files in docs/ are what this
script makes, and that the two first PDFs still have their SHA-256.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H = 595, 842  # A4 points
NAVY = (0.043, 0.063, 0.149)
TEAL = (0.0, 0.55, 0.55)
GOLD = (0.85, 0.62, 0.05)
PURPLE = (0.42, 0.25, 0.75)
PINK = (0.85, 0.25, 0.45)
LIGHT = (0.93, 0.95, 0.99)
LIGHT2 = (0.98, 0.96, 0.90)
GREY = (0.35, 0.38, 0.45)
WHITE = (1, 1, 1)
BLACK = (0.08, 0.09, 0.13)


def esc(s):
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def clean(s):
    repl = {"\u00d7": "x", "\u2014": "-", "\u2013": "-", "\u00b7": "|",
            "\u2265": ">=", "\u2264": "<=", "\u2192": "->", "\u2019": "'",
            "\u201c": '"', "\u201d": '"', "\u2026": "..."}
    for k, v in repl.items():
        s = s.replace(k, v)
    return s.encode("ascii", "replace").decode("ascii")


class Page:
    def __init__(self):
        self.ops = []

    def rect(self, x, y, w, h, colour):
        self.ops.append("%.3f %.3f %.3f rg %.1f %.1f %.1f %.1f re f" %
                        (colour + (x, y, w, h)))

    def text(self, x, y, s, size=10, bold=False, colour=BLACK):
        font = "F2" if bold else "F1"
        self.ops.append("BT /%s %.1f Tf %.3f %.3f %.3f rg %.1f %.1f Td (%s) Tj ET"
                        % (font, size, colour[0], colour[1], colour[2], x, y, esc(clean(s))))


def wrap(s, max_chars):
    lines, cur = [], ""
    for word in clean(s).split():
        if len(cur) + len(word) + 1 > max_chars and cur:
            lines.append(cur); cur = word
        else:
            cur = (cur + " " + word).strip()
    if cur:
        lines.append(cur)
    return lines or [""]


class Doc:
    def __init__(self, title, subtitle):
        self.title, self.subtitle = title, subtitle
        self.pages = []
        self.new_page(cover=True)

    def new_page(self, cover=False):
        p = Page()
        p.rect(0, H - 92, W, 92, NAVY)
        p.rect(0, H - 100, W, 8, GOLD)
        p.text(42, H - 42, "KP26 RESEARCH LAB", 11, True, GOLD)
        p.text(42, H - 64, self.title, 19 if cover else 15, True, WHITE)
        p.text(42, H - 82, self.subtitle, 9.5, False, (0.82, 0.86, 0.97))
        p.rect(0, 0, W, 30, NAVY)
        p.text(42, 12, "Keyur Shaileshkumar Patel | ORCID 0009-0008-5261-043X | KP26 Research Lab (independent)",
               7.5, False, WHITE)
        self.pages.append(p)
        self.y = H - 130

    @property
    def p(self):
        return self.pages[-1]

    def ensure(self, need):
        if self.y - need < 48:
            self.new_page()

    def h(self, s, colour=TEAL):
        self.ensure(34); self.y -= 8
        self.p.rect(42, self.y - 3, 6, 17, colour)
        self.p.text(56, self.y, s, 13.5, True, NAVY)
        self.y -= 22

    def para(self, s, size=10):
        for line in wrap(s, int(500 / (size * 0.52))):
            self.ensure(16); self.p.text(42, self.y, line, size); self.y -= size + 4.5
        self.y -= 4

    def bullet(self, s, colour=PURPLE):
        lines = wrap(s, 88)
        self.ensure(16 * len(lines))
        self.p.rect(46, self.y + 2, 6, 6, colour)
        for i, line in enumerate(lines):
            self.p.text(60, self.y, line, 10); self.y -= 14.5
        self.y -= 2

    def callout(self, s, colour=GOLD, bg=LIGHT2):
        lines = wrap(s, 84)
        need = 18 + 14.5 * len(lines)
        self.ensure(need + 8)
        self.p.rect(42, self.y - need + 14, 511, need, bg)
        self.p.rect(42, self.y - need + 14, 6, need, colour)
        yy = self.y - 2
        for line in lines:
            self.p.text(58, yy, line, 10, True, NAVY); yy -= 14.5
        self.y -= need + 8

    def kpis(self, items):
        self.ensure(78)
        w = 511 / len(items)
        colours = [TEAL, PURPLE, PINK, GOLD]
        for i, (big, small) in enumerate(items):
            x = 42 + i * w
            self.p.rect(x + 3, self.y - 58, w - 6, 62, LIGHT)
            self.p.rect(x + 3, self.y + 1, w - 6, 4, colours[i % 4])
            self.p.text(x + 12, self.y - 24, big, 15, True, NAVY)
            for j, line in enumerate(wrap(small, int(w / 5.2))[:2]):
                self.p.text(x + 12, self.y - 40 - 11 * j, line, 8, False, GREY)
        self.y -= 76

    def table(self, headers, rows, widths):
        def row(cells, bold, bg):
            wrapped = [wrap(str(c), max(8, int(widths[i] / 5.0))) for i, c in enumerate(cells)]
            n = max(len(x) for x in wrapped)
            need = 8 + 12.5 * n
            self.ensure(need + 4)
            if bg:
                self.p.rect(42, self.y - need + 12, sum(widths), need, bg)
            x = 42
            for i, cell in enumerate(wrapped):
                for j, line in enumerate(cell):
                    self.p.text(x + 6, self.y - 12.5 * j, line, 9, bold,
                                WHITE if bold else BLACK)
                x += widths[i]
            self.y -= need
        row(headers, True, NAVY)
        for i, r in enumerate(rows):
            row(r, False, LIGHT if i % 2 == 0 else WHITE)
        self.y -= 8

    def save(self, path):
        # page numbers
        for i, p in enumerate(self.pages, 1):
            p.text(W - 92, 12, "Page %d of %d" % (i, len(self.pages)), 7.5, False, WHITE)
        objects = []
        # 1 catalog, 2 pages, 3/4 fonts, then per page: page obj + content
        kids = " ".join("%d 0 R" % (5 + 2 * i) for i in range(len(self.pages)))
        objects.append("<< /Type /Catalog /Pages 2 0 R >>")
        objects.append("<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(self.pages)))
        objects.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
        objects.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
        for i, p in enumerate(self.pages):
            stream = "\n".join(p.ops)
            objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] "
                           "/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                           "/Contents %d 0 R >>" % (W, H, 6 + 2 * i))
            objects.append("<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        out = ["%PDF-1.4"]
        offsets = []
        pos = len(out[0]) + 1
        for i, obj in enumerate(objects, 1):
            offsets.append(pos)
            chunk = "%d 0 obj\n%s\nendobj" % (i, obj)
            out.append(chunk); pos += len(chunk) + 1
        xref = pos
        lines = ["xref", "0 %d" % (len(objects) + 1), "0000000000 65535 f "]
        lines += ["%010d 00000 n " % o for o in offsets]
        lines += ["trailer", "<< /Size %d /Root 1 0 R >>" % (len(objects) + 1),
                  "startxref", str(xref), "%%EOF"]
        data = ("\n".join(out + lines) + "\n").encode("ascii")
        Path(path).write_bytes(data)
        return len(self.pages), len(data)


AUTHOR = ("Author: Keyur Shaileshkumar Patel, KP26 Research Lab (independent). "
          "ORCID 0009-0008-5261-043X. Affiliations: (1) MSc Artificial Intelligence "
          "student, Brunel University London; (2) Independent researcher. Conducted "
          "independently; not an official Brunel University London project. "
          "Code licence: AGPL-3.0-only (or commercial licence). Documents: "
          "CC BY-NC-ND 4.0. AI assistance disclosure: developed with AI assistance "
          "(Claude / Muse) under the author's direction; AI tools are not authors.")


REPORT_NAME = "KP26_Shrink_Report_2026-12-25.pdf"
OSF_NAME = "OSF_Registration_KP26_Shrink_2026-12-25.pdf"
# The PDFs of 24 December 2026. Uploaded to OSF and attached to release v1.1.0.
# Never written by this script.
FIRST_PDFS = {
    "KP26_Shrink_Report_2026-12-24.pdf":
        "49e7c5e35c428a3c8d3578455eea5ef4c11f81bc3697dee3eb9ab7aa96981802",
    "OSF_Registration_KP26_Shrink.pdf":
        "eb384efcd6980deeb134631ffdf02eeb39bf9d4c72cf35971fad27615003f9e7",
}


def _target(out_dir, name):
    if name in FIRST_PDFS:
        raise SystemExit(name + " is a PDF of 24 December 2026 and is never written again")
    return Path(out_dir) / name if out_dir else ROOT / "docs" / name


def report(out_dir=None):
    d = Doc("KP26 Shrink - Report",
            "Verifiable adaptive storage and reconstruction engine | corrected copy, 25 December 2026")
    d.para(AUTHOR)
    d.callout("Status on 25 December 2026: research prototype. Release v1.1.0 (24 December "
              "2026) holds engine 0.5.0-intelligent, kp26store 0.6.0-store and KP26 Shrink OS "
              "app v1.1.0. It is archived on Zenodo, DOI 10.5281/zenodo.25616748. The main "
              "branch and the website hold engine 0.5.2-intelligent and app 1.1.1: safety "
              "fixes and corrections, not yet a release. The plan for the confirmatory "
              "benchmark is registered on OSF, DOI 10.17605/OSF.IO/SBDA3. It has not been run. "
              "Everything measured so far is exploratory.")
    d.callout("This copy corrects the report of 24 December 2026. That report is kept "
              "unchanged as docs/KP26_Shrink_Report_2026-12-24.pdf (SHA-256 "
              "49e7c5e35c428a3c8d3578455eea5ef4c11f81bc3697dee3eb9ab7aa96981802). Corrected here: the adaptive-versus-fixed "
              "claim (section 4), what exact mode does (section 3), a row without a record "
              "(section 5), the status of the registration and the release, and the "
              "versions (section 8).", PINK, LIGHT)
    d.kpis([("132", "tests, on five versions of Python"),
            ("x23.47", "one phone, one library: a written record"),
            ("x15,897", "recipe records, made again exactly"),
            ("x1.0", "random data: stored as it is")])
    d.h("1. What KP26 Shrink is")
    d.para("Pass it a photo, audio, video, document, dataset or any file - renamed "
           "or not, content is sniffed, not trusted by extension. It decides how the "
           "information should be preserved, shrinks it into a sealed .kp26 container, "
           "and records what can and cannot be recovered.")
    d.para("Preservation contract: tell it what must survive - exactly, perceptually, "
           "or by regeneration - and it stores the smallest candidate it tried that "
           "passes that contract, with the evidence inside the file. The shrinking itself "
           "is done by existing codecs and compressors. KP26 Shrink is not a new "
           "compression method and does not claim to beat other tools.")
    d.h("2. Architecture", PURPLE)
    d.table(["Layer", "What it does"], [
        ["Sniff + analyse", "Magic bytes, extension, ffprobe; entropy/complexity, dimensions, durations recorded"],
        ["Candidates", "Image WebP/PNG/JPEG; audio FLAC/Opus/MP3; video HEVC/AV1/H.264; any file zstd/xz/lzma/bz2/gzip/brotli/raw. In exact mode only the byte compressors and raw, for every kind of file"],
        ["Gates", "Average + worst-segment quality, A/V drift <=150 ms, resolution, hash; failures recorded, never hidden"],
        ["Selection", "Profiles smallest / quality / fast / balanced; Pareto frontier in manifest; hard constraints refuse, never relax"],
        ["Container v2", "Canonical JSON manifest + payloads + integrity.json (manifest SHA-256, per-entry hashes, Merkle root)"],
        ["Trust", "Independent verifier kp26verify.py (no shared code) + Ed25519 signing; hostile-archive defence"],
        ["Store", "kp26store.py: content-defined chunking, dedup, incremental snapshots, XOR parity repair, digital twin"],
        ["App", "KP26 Shrink OS: installable PWA (1.1.1 on the website) + Android APK (v1.1.0), on-device sealed library, seal-verified open"],
    ], [130, 381])
    d.h("3. Preservation modes", PINK)
    d.bullet("exact - the file's own bytes, stored as they are or compressed without loss. The SHA-256 of what comes back must equal the original's. This is tested while packing.")
    d.bullet("small - perceptual, 30 dB average floor and worst-segment floor 24 dB.")
    d.bullet("tiny - perceptual, 24 dB average / 18 dB segment floors.")
    d.bullet("regenerative - store a deterministic recipe (generator + seed + parameters); unpack regenerates and hash-gates.")
    d.para("Correction: up to engine 0.5.1, exact mode wrote pictures, sound and video "
           "again with a lossless codec and called the result exact. The pixels or samples "
           "were the same, but not always the file: a stereo sound came back with one "
           "channel, and a picture lost its transparency. This is fixed in engine 0.5.2 "
           "(ISSUES.md, E1). In small and tiny mode the same reduction still happens, and "
           "the container does not declare it yet (ISSUES.md, E2).")
    d.para("Never-grow rule: stored-raw is always a candidate, so the payload "
           "never exceeds the original. Segment gates (worst 1-second video/audio "
           "segment, worst 4x4 image tile) mean averages cannot hide local damage.")
    d.h("4. Benchmark v1 (synthetic corpus, exploratory)", GOLD)
    d.table(["Asset class", "Example", "Ratio", "Quality"], [
        ["Regenerative records", "20,000 JSON records from 52-byte recipe", "x15,897", "exact, hash-gated"],
        ["Structured text", "repeated document", "x1,564", "exact"],
        ["Flat graphic", "shapes on flat background", "x18.2", "same pixels in a new file"],
        ["Clean audio", "sine tone", "x12.1", "43.0 dB, segment >=41.7"],
        ["Code / JSON", "source + records", "x8.9 / x6.5", "exact"],
        ["Synthetic video", "mandelbrot / testsrc", "x2.3 / x1.4", "33.5 / 37.9 dB"],
        ["Noisy photo", "JPEG + noise", "x1.73", "33.2 dB, segment >=32.5"],
        ["Random bytes", "incompressible", "x1.0", "stored raw, honest floor"],
    ], [140, 190, 80, 101])
    d.para("Saved run: 24 December 2026, engine 0.4.0-trust, 14 files made by code "
           "(benchmark/RESULTS.json). Run again on a second machine on 25 December 2026: "
           "14 of 14 rows chose the same strategy and 8 of 14 gave the same size. The "
           "others depend on the versions of the codecs (benchmark/RERUN_2026-12-25.json). "
           "That run was done inside the lab. It is not an independent check.")
    d.callout("Correction: the report of 24 December 2026 said that adaptive selection won "
              "3 of 3 held-out assets against a fixed zstd baseline (42,045 B against "
              "368,572 B). This does not hold. For the sound and the picture the baseline "
              "was the unchanged file: zstd was never run on them, and the tool's result "
              "there was not the same file. Below: the same three files with zstd-19 "
              "really run (second machine, 25 December 2026).", PINK, LIGHT)
    d.table(["Held-out file", "The tool's choice", "zstd-19", "Smaller"], [
        ["aud-sine.wav", "29,412 B (Opus, a lossy copy)", "5,566 B (the same file)", "zstd"],
        ["data-records.json", "11,401 B (Brotli, the same file)", "12,439 B (the same file)", "the tool"],
        ["img-gradient.png", "1,536 B (WebP lossless, the same pixels in a new file)", "249 B (the same file)", "zstd"],
        ["Total", "42,349 B", "18,254 B", "zstd"],
    ], [110, 200, 140, 61])
    d.para("The tool's choice is smaller on 1 of 3 files. Only data-records.json is a "
           "like-for-like comparison, because there both sides give back the same file. "
           "So this experiment does not show that adaptive selection beats a fixed "
           "compressor. Whether it does is what the registered benchmark v2 is for.")
    d.para("One more gap, found on 25 December 2026: in small and tiny mode the tool tries "
           "no plain compressor on pictures, sound and video. On 3 of the 8 media test "
           "files a plain compressor gives a smaller result, and the same file back "
           "(ISSUES.md, E4).")
    d.h("5. Real-world test (author's own footage, 2026-12-24)", TEAL)
    d.table(["Input", "Mode", "Result", "Quality"], [
        ["Crowd video 22,014,970 B, 2320x1080", "small", "x4.17 HEVC CRF28", "40.32 dB"],
        ["Same video", "tiny", "x9.29 HEVC CRF34", "37.37 dB"],
        ["Video + screenshot + audio bundle", "tiny", "x9.13, seal-verified unpack", "gated"],
    ], [210, 70, 140, 91])
    d.para("These are written records (docs/REAL_VIDEO_TEST.md and "
           "docs/RESULTS_2026-12-24.md). The files are private and no result file is in "
           "the repository, so nobody else can repeat them. The row 'Real photo, small, "
           "x2.37 WebP, 41.1 dB' of the first report is left out here: no record of it is "
           "in the repository.")
    d.h("6. Device test - KP26 Shrink OS v1.1.0 (exploratory)", PURPLE)
    d.callout("Author's phone, Smart shrink, 2026-12-24: 6 items, 139.18 MB -> "
              "5.93 MB (x23.47 library, 133.25 MB saved). Perceptual and declared, "
              "NOT bit-identical; Exact mode is the identical-bytes promise. "
              "Single device, single user, no quality gate measured in-app at the time "
              "of this test. A written record: the files are private.")
    d.table(["Measure", "Result"], [
        ["Items sealed", "6"],
        ["Original -> stored", "139.18 MB -> 5.93 MB (x23.47)"],
        ["Video 58.51 MB", "-> 1.69 MB (x34.69) and -> 1.70 MB (x34.48)"],
        ["Video 21.00 MB", "-> 2.39 MB (x8.79)"],
        ["Image", "x25.88"],
        ["Diagnostics", "all true, bridge echo-ok, last shrink error: none"],
        ["Storage", "persisted: false (keep .kp26 exports), usage/quota 59/10299 MB"],
    ], [180, 331])
    d.h("7. Honest limits", PINK)
    for s in [
        "Shrink comes from codecs/recipes; KP26 is the contract, gate, seal and evidence wrapper. Dedup, chunking, verified archives and reproducible generation have prior art (restic/borg, IPFS, BagIt/OCFL, Nix); the contribution is the combination under one preservation contract with measured gates. It is integration, not invention.",
        "Real camera media shrinks modestly; generated/structured content enormously. Exact shrink of arbitrary real footage is not on offer.",
        "Repeated shrinking converges to a floor; it does not reach 1 KB / 1 bit. In the first experiments of 24 December 2026 an image stopped near 66 KB by generation 14 (a written record, no result file in the repository). A hash is an address, not a container (2-byte hash demo: 137,450 collisions in 200,000 files).",
        "Packing real video is slow (minutes at full resolution); candidate pruning is the next speed work. Large-file handling is not yet streaming.",
        "App image shrink is PSNR-gated (Smart >=30 dB, Max >=24 dB measured vs original at output dimensions; failing candidates rejected, held exact declared). App video shrink is perceptual/declared but video PSNR is not measured in-app (quality_db null, never claimed). App open/verify-all recomputes every entry hash and the Merkle root; exact gzip downloads restore original bytes + name, SHA-256 checked. Full codec candidate search stays in the Python engine. The app restores stored and gzip payloads only, opens no bundles and checks no signature.",
        "Signing is Ed25519 via OpenSSL; key rotation/revocation and trusted timestamps are not implemented yet. Only kp26verify.py --pubkey checks a signature. Parity recovers one chunk loss per group, not arbitrary damage.",
        "Found on 25 December 2026 and still open: small and tiny mode mix sound down to one channel and drop transparency without a note in the container (E2); these modes also write 'exact_reconstruction: true' for a rewritten file (E3); the profile 'balanced' picks the same as 'quality' (E13); the app and the Python tools read a container in two ways, so one file can show them two different sealed contents (S3); the app's update list is not signed (S1); the Android app file of release v1.1.0 does not have the safety fixes of 25 December 2026 (A4).",
        "Benchmark corpus is synthetic and small; no universal-superiority claim. Nobody outside the lab has repeated a test or reviewed the security yet. The confirmatory benchmark v2 is registered on OSF (24 December 2026, DOI 10.17605/OSF.IO/SBDA3) and has not been run. All known issues, open and fixed: ISSUES.md in the repository.",
    ]:
        d.bullet(s, PINK)
    d.h("8. Versions and licence", GOLD)
    d.table(["Component", "Version"], [
        ["Engine kp26shrink.py", "0.5.2-intelligent on main (release v1.1.0: 0.5.0-intelligent)"],
        ["Store kp26store.py", "0.6.0-store"],
        ["KP26 Shrink OS app", "1.1.1 on main and on the website (release v1.1.0: app 1.1.0)"],
        ["Container", ".kp26 v2 (v1 still verifies/unpacks)"],
        ["Tests", "132 on 25 December 2026, run on Python 3.10 to 3.14: corruption, hostile archives, signatures, duplicate-chunk parity repair, app full-Merkle verify + gzip restore, exact means the same file, the checkers of the repository"],
        ["KP26 Method checklist", "10 of 20 points met (wiki page KP26 checklist)"],
        ["Code licence", "AGPL-3.0-only, or commercial licence (COMMERCIAL.md)"],
        ["Documents licence", "CC BY-NC-ND 4.0 (LICENSE-DOCS.md)"],
    ], [200, 311])
    d.h("9. References", TEAL)
    d.para("Full verified list: docs/REFERENCES.md in the repository. DOIs of KP26 Shrink: "
           "OSF registration 10.17605/OSF.IO/SBDA3; Zenodo archive of release v1.1.0 "
           "10.5281/zenodo.25616748 (all versions: 10.5281/zenodo.25616747).")
    for s_ in [
        "Foundation: KP26 Method / kp26kit - github.com/keyur140/kp26-method; author ORCID 0009-0008-5261-043X (orcid.org).",
        "OSF (osf.io) preregistration; Zenodo (zenodo.org) software archiving/DOIs; GitHub github.com/keyur140/kp26-shrink.",
        "NIST FIPS 180-4 Secure Hash Standard (SHA-256); RFC 6962 Merkle trees (KP26 leaf preimage is project-specific, see container spec); RFC 8032 Ed25519; OpenSSL.",
        "Codecs/baselines: zstd, XZ Utils, Brotli, gzip/DEFLATE RFC 1951/1952, WebP, FFmpeg.",
        "Android MediaCodec/MediaExtractor/MediaMuxer (developer.android.com); PWA/IndexedDB (MDN).",
        "Quality: PSNR; Wang et al. (2004) SSIM, IEEE Trans. Image Processing 13(4), doi:10.1109/TIP.2003.819861.",
        "Prior art acknowledged: restic, BorgBackup, IPFS, BagIt RFC 8493, OCFL, Nix.",
        "Licences: AGPL-3.0 (gnu.org/licenses/agpl-3.0) code; CC BY-NC-ND 4.0 documents; Citation File Format.",
    ]:
        d.bullet(s_, TEAL)
    d.para(AUTHOR)
    return d.save(_target(out_dir, REPORT_NAME))


def osf(out_dir=None):
    d = Doc("KP26 Shrink - OSF Registration Pack",
            "Registered 24 December 2026 | DOI 10.17605/OSF.IO/SBDA3 | copy with notes of 25 December 2026")
    d.para(AUTHOR + " Licence for this pack: CC BY-NC-ND 4.0.")
    d.callout("Status: REGISTERED. Submitted to OSF on 24 December 2026 as an OSF "
              "Preregistration (Study Plan), public at once, and approved the same day: "
              "osf.io/sbda3 - DOI 10.17605/OSF.IO/SBDA3. The confirmatory benchmark v2 has "
              "NOT been run. Everything measured so far is exploratory.")
    d.callout("About this copy: the PDF of 24 December 2026 was made before the "
              "registration and says 'DRAFT, NOT REGISTERED'. It was uploaded to OSF and is "
              "kept unchanged as docs/OSF_Registration_KP26_Shrink.pdf (SHA-256 "
              "eb384efcd6980deeb134631ffdf02eeb39bf9d4c72cf35971fad27615003f9e7). In this copy the plan itself - title, "
              "hypotheses, design, baselines, floors, analysis, stopping rules - is word for "
              "word the same. Only the status is brought up to date, and notes of 25 "
              "December 2026 are added and marked as such. The registration on OSF is the "
              "authority.", PINK, LIGHT)
    d.h("Why register, and why now")
    d.para("OSF preregistration freezes the plan before confirmatory data are touched, "
           "so results - including null and failed ones - cannot be cherry-picked "
           "afterwards. Everything measured so far is exploratory / development "
           "evidence, explicitly NOT confirmatory:")
    for s in [
        "Engine + app tests 44/44 passing; CI green.",
        "Synthetic benchmark corpus v1 (14 assets, dev/held-out split).",
        "Adaptive-vs-fixed: adaptive won 3/3 held-out synthetic assets (42,045 B vs 368,572 B) - far too small for a general claim.",
        "Real crowd video: x4.17 at 40.32 dB (small), x9.29 at 37.37 dB (tiny); bundle x9.13 seal-verified.",
        "Device test v1.1.0, author's phone: 6 items, 139.18 MB -> 5.93 MB, x23.47 library; perceptual, declared, not bit-identical; single device/user, no in-app quality gate.",
    ]:
        d.bullet(s)
    d.para("P0 gaps from external audit fixed 2026-12-24: app full Merkle + entry-hash "
           "verification; image PSNR gate (Smart >=30 dB, Max >=24 dB); parity over "
           "unique physical chunks; gzip exact restore with SHA-256 check; "
           "shrink-again provenance. Remaining declared gaps: video PSNR not measured "
           "in-app (quality_db null); large-file handling is not streaming.")
    d.callout("Note of 25 December 2026: the adaptive-versus-fixed line above does not hold "
              "as a comparison. For the sound and the picture the baseline was the unchanged "
              "file: zstd was never run on them, and the tool's result there was not the "
              "same file. With zstd-19 really run on the same three files, the tool's choice "
              "is smaller on 1 of 3, and zstd is smaller in total (18,254 B against "
              "42,349 B). The hypotheses H1 to H5 do not rest on this line. It is recorded "
              "as note N3 in DEVIATIONS.md. The number of tests is that of the day.",
              PINK, LIGHT)
    d.h("Proposed registration title", PURPLE)
    d.callout("KP26 Shrink: Verifiable Adaptive Preservation - Does Multi-Strategy "
              "Selection Under Explicit Preservation Contracts Beat Fixed Baselines?")
    d.h("Research questions and hypotheses", PINK)
    d.table(["RQ", "Hypothesis"], [
        ["RQ1 adaptive selection", "H1: On held-out assets, adaptive total physical bytes < best fixed baseline total, every selected candidate passing its contract gate. Null: no difference or adaptive larger."],
        ["RQ2 exact preservation", "H2: 100% of Exact-mode held-out assets restore with SHA-256 equal to original. Any single mismatch falsifies H2 as stated."],
        ["RQ3 perceptual contracts", "H3: >=95% of perceptual candidates meet average floor AND worst-segment floor (average - 6 dB); failures are refused, not silently accepted."],
        ["RQ4 regenerative", "H4: 100% hash-gated regeneration success on held-out recipe assets; ratio descriptive, no superiority claim."],
        ["RQ5 recovery", "H5: Single-chunk loss per parity group recovers hash-verified in 100% of trials, including duplicate-chunk cases (after parity fix)."],
        ["RQ6 honest floors", "Incompressible data never grows beyond declared overhead and is reported as stored-raw."],
    ], [150, 361])
    d.h("Design", GOLD)
    for s in [
        "Benchmark v2 corpus, six families: (1) real multimedia, (2) scientific data, (3) structured information (JSON/CSV/text), (4) software artefacts, (5) regenerative assets, (6) adversarial/difficult (random, noise, malformed archives, duplicate chunks, decompression bombs within limits).",
        "Dev set for tuning; held-out set sealed by SHA-256 manifest before any confirmatory run; held-out never used for tuning.",
        "Corpus manifest: every asset name, bytes, SHA-256, family, split, licence/source. Hashes frozen in registration.",
        "Code freeze: git commit hash + SHA256SUMS of engine/verifier/store/app recorded in registration before run.",
        "Environment record: OS, CPU/RAM, Python/ffmpeg/codec versions, Android device model + SDK for device arm. One master seed; all randomness derived and recorded.",
    ]:
        d.bullet(s, GOLD)
    d.h("Baselines, metrics and quality floors", TEAL)
    d.para("Baselines (equivalent contracts): fixed zstd-19, xz-9, brotli-11, gzip-9, "
           "stored-raw (exact arm); best single media codec per kind (HEVC/H.264/AV1 "
           "video, WebP/JPEG image, Opus/MP3 audio) at matched quality floor "
           "(perceptual arm); recipe-only where genuinely applicable. Same inputs, "
           "same quality floors, same time budget class.")
    d.para("Metrics: physical bytes stored (payload + manifest + parity + index), ratio, "
           "exactness (hash equality), PSNR/SSIM average + worst segment/tile, A/V "
           "drift, encode/decode/restore time, peak RAM, failure/refusal rate, "
           "recovery success, candidate count and every failed candidate recorded. "
           "No metric dropped after seeing results.")
    d.table(["Arm", "Frozen quality floor"], [
        ["Exact", "Hash equality, no tolerance"],
        ["Smart perceptual", "Image/video average PSNR >= 30 dB, worst segment >= 24 dB; audio SNR >= 30 dB avg / >= 24 dB worst"],
        ["Max perceptual", "Average >= 24 dB, worst segment >= 18 dB; declared more permissive, never relabelled as Smart"],
        ["Declared reductions", "Resolution/frame-rate reductions declared in manifest"],
    ], [150, 361])
    d.h("Failure criteria and analysis plan", PURPLE)
    d.para("Candidate failing any gate is refused and recorded. The run is reported even "
           "if H1-H5 fail. The app verification claim is withdrawn until full Merkle + "
           "entry-hash verification ships and passes hostile-archive tests. Any silent "
           "fallback to exact in shrink mode counts as a defect, not a result.")
    d.para("Primary analysis: paired per-asset physical bytes, adaptive vs best fixed "
           "baseline on the held-out set; report total, median ratio, win/loss/tie "
           "counts, and bootstrap 95% interval for median log-ratio. Secondary: "
           "per-family breakdown, quality distributions, time/RAM, failure rates. No "
           "post-hoc family exclusion; adversarial family reported separately and "
           "included in totals. Exploratory analyses labelled exploratory.")
    d.h("Stopping rules, deviations, availability", PINK)
    d.para("Stopping: fixed corpus, fixed candidate sets, fixed time budget per asset "
           "(declared per hardware profile). No optional stopping, no adding assets "
           "after seeing held-out results. Timeouts recorded as failures with budget stated.")
    d.para("Deviations: any deviation logged with date, reason, and whether it occurred "
           "before/after seeing affected results, in the repo and in the OSF "
           "registration update. Undocumented deviation = result downgraded to exploratory.")
    d.para("Data and code availability: repo is private during development "
           "(github.com/keyur140/kp26-shrink). Plan: at registration, either (a) public "
           "registration with private repo + frozen hashes, repo made public at results "
           "deposit, or (b) embargoed registration (OSF embargo up to 4 years) released "
           "with results. Non-redistributable corpus assets are represented by hashes + "
           "generation recipes + source pointers. Results deposit includes RESULTS.md, "
           "raw JSON, candidate logs and failures.")
    d.callout("Note of 25 December 2026: the registration is public, and the repository "
              "has been public since 24 December 2026.", PINK, LIGHT)
    d.h("Timeline options (author's pace, no pressure)", GOLD)
    d.bullet("Option A: fix P0 app verification + parity + restore, then register, then benchmark v2. Recommended for strongest claim.", GOLD)
    d.bullet("Option B: register now with gaps declared; confirmatory scope limited to Python engine only; app arm later. Acceptable if scope is honest.", GOLD)
    d.bullet("Option C: embargoed registration now, public later.", GOLD)
    d.h("Checklist - as it stands in docs/OSF_REGISTRATION_PACK.md", TEAL)
    for s in [
        "[ ] Title and hypotheses wording approved",
        "[ ] Public vs embargoed registration chosen",
        "[ ] Confirmatory scope: engine only, or engine + app",
        "[x] P0 fixes done (2026-12-24) or declared as limitations (video PSNR unmeasured; non-streaming large files)",
        "[ ] Corpus v2 assembled; dev/held-out split; corpus SHA-256 manifest frozen",
        "[ ] Code freeze commit hash + SHA256SUMS recorded",
        "[ ] Quality floors and time budgets frozen",
        "[ ] Baselines and versions frozen",
        "[ ] Analysis plan approved as written",
        "[ ] Author name/affiliation/ORCID checked: Keyur Shaileshkumar Patel, ORCID 0009-0008-5261-043X, independent lab",
        "[x] Explicit go-ahead given; submitted and approved on OSF 2026-12-24 (osf.io/sbda3; DOI 10.17605/OSF.IO/SBDA3)",
    ]:
        d.bullet(s, TEAL)
    d.callout("Note of 25 December 2026: the open boxes for the corpus, the code freeze, "
              "the floors and the baselines are what the plan still asks before the "
              "confirmatory run. OSF_REGISTRATION.md in the repository lists them.",
              PINK, LIGHT)
    d.para(AUTHOR)
    return d.save(_target(out_dir, OSF_NAME))


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else None
    for name, fn in [("report", report), ("osf", osf)]:
        pages, size = fn(out)
        print(name, pages, "pages", size, "bytes")

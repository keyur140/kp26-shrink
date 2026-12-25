#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""The app's own unpackers (app/unpack.js) against the real programs.

The app undoes zstd, xz, bzip2 and brotli with code of its own. Each test
packs with the real program or library, unpacks under Node with the file the
website serves, and compares SHA-256. Damaged data is compared too: what the
app accepts must be what the real program gives.

Run: python3 -m unittest tests.test_unpack -v   (from the repository root)"""
import base64, bz2, hashlib, json, lzma, random, re, shutil, struct, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
try:
    import brotli
except ImportError:
    brotli = None

RUN = r'''
const fs=require("fs"),crypto=require("crypto");
const src=["brotli-words.js","unpack.js"].map(n=>fs.readFileSync(process.argv[2]+"/"+n,"utf8")).join("\n");
const K=new Function(src+"\nreturn KP26Unpack;")();
const out=JSON.parse(fs.readFileSync(process.argv[3],"utf8")).map(([strategy,data,limit])=>{
  const started=Date.now();
  try{const o=K.unpack(strategy,new Uint8Array(Buffer.from(data,"base64")),limit);
    return{sha:crypto.createHash("sha256").update(o).digest("hex"),n:o.length,ms:Date.now()-started}}
  catch(e){return{error:e.message,plain:e.constructor===Error,ms:Date.now()-started}}});
fs.writeFileSync(process.argv[4],JSON.stringify(out));
'''
SAYINGS = ("damaged or cut short", "expands beyond its declared size", "does not unpack")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def cli(command, data):
    return subprocess.run(command, input=data, capture_output=True, check=True).stdout


@unittest.skipUnless(shutil.which("node"), "node not available")
class Unpackers(unittest.TestCase):
    def js(self, jobs):
        """jobs: (strategy, packed bytes, size limit) -> what the app's code gives."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "run.js").write_text(RUN, encoding="utf-8")
            (td / "in.json").write_text(json.dumps(
                [[s, base64.b64encode(b).decode(), n] for s, b, n in jobs]))
            r = subprocess.run(["node", str(td / "run.js"), str(ROOT / "app"),
                                str(td / "in.json"), str(td / "out.json")],
                               capture_output=True, text=True, timeout=300)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            return json.loads((td / "out.json").read_text())

    def samples(self):
        r = random.Random(26)
        text = (ROOT / "kp26shrink.py").read_bytes()
        some = {
            "empty": b"", "one byte": b"a", "four": b"aaaa", "259 times": b"a" * 259,
            "zeros": bytes(300_000), "random": r.randbytes(150_000), "text": text,
            "unicode": ("ગુજરાતી Ünïcödé 漢字 " * 300).encode() + (ROOT / "ISSUES.md").read_bytes(),
            "few symbols": bytes(r.choices(b"abcd", [90, 5, 3, 2], k=200_000)),
            "sound": b"".join(struct.pack("<h", int(r.gauss(0, 900))) for _ in range(60_000)),
            "mixed": text[:50_000] + r.randbytes(70_000) + bytes(140_000) + text,
            "web": b'<html><div class="the time of">The History of the World. ' * 20,
        }
        for i in range(12):
            some[f"small {i}"] = b"".join(
                r.choice([b"time ", b"down", b"the ", bytes(6), r.randbytes(5), b"http://"])
                for _ in range(r.randrange(1, 900)))
        return some

    def same(self, jobs):
        """jobs: (label, strategy, packed, original)"""
        for (label, strategy, _, data), got in zip(
                jobs, self.js([(s, p, len(d)) for _, s, p, d in jobs])):
            with self.subTest(strategy=strategy, sample=label):
                self.assertEqual(got.get("sha", got.get("error")), sha(data))

    @unittest.skipUnless(shutil.which("zstd"), "zstd not available")
    def test_zstd_against_the_real_program(self):
        jobs = []
        for name, d in self.samples().items():
            for level in ("-1", "-19", "--ultra -22", "--fast=5", "-3 --no-check"):
                jobs.append((f"{name} {level}", "zstd-19",
                             cli(["zstd", "-q", "-c", *level.split()], d), d))
        a = cli(["zstd", "-q", "-c"], b"first ")
        jobs.append(("two frames and one to skip", "zstd-19",
                     a + struct.pack("<II", 0x184D2A53, 5) + b"other" + a, b"first first "))
        self.same(jobs)

    @unittest.skipUnless(shutil.which("xz"), "xz not available")
    def test_xz_against_the_real_program(self):
        jobs = []
        for name, d in self.samples().items():
            for args in (["-9"], ["-0", "--check=none"], ["-6", "--block-size=50000"],
                         ["--check=sha256", "--lzma2=lc=0,lp=2,pb=0"],
                         ["--lzma2=lc=1,lp=3,pb=4,mode=fast,nice=8"]):
                jobs.append((f"{name} {args}", "xz-9", cli(["xz", "-c", "-q", *args], d), d))
            jobs.append((name, "lzma-9", lzma.compress(d, preset=9), d))
        jobs.append(("two streams with padding", "xz-9",
                     lzma.compress(b"one ") + bytes(8) + lzma.compress(b"two"), b"one two"))
        self.same(jobs)

    def test_bzip2_against_the_real_library(self):
        self.same([(f"{name} {level}", "bz2-9", bz2.compress(d, level), d)
                   for name, d in self.samples().items() for level in (1, 5, 9)])

    @unittest.skipUnless(brotli, "the Python package brotli is not installed")
    def test_brotli_against_the_real_library(self):
        self.same([(f"{name} q{q} m{m} w{w}", "brotli-11",
                    brotli.compress(d, quality=q, mode=m, lgwin=w), d)
                   for name, d in self.samples().items()
                   for q, m, w in ((0, 0, 22), (2, 0, 22), (5, 0, 18), (9, 1, 22), (11, 0, 22),
                                   (11, 1, 24), (11, 2, 22), (11, 0, 10), (11, 0, 17))])

    @unittest.skipUnless(brotli, "the Python package brotli is not installed")
    def test_every_word_and_every_change_of_brotli(self):
        """Streams made by hand, one word each: all 121 ways to change a word
        for each of the 21 word lengths, and every word of the list once."""
        source = (ROOT / "app" / "brotli-words.js").read_text(encoding="utf-8")
        changes = json.loads("[" + re.search(r"const CHANGES=\[([^\]]*)\]", source).group(1) + "]")
        affixes = json.loads(re.search(r"const AFFIXES=(\[.*\]);", source).group(1))
        self.assertEqual((len(changes), len(affixes)), (363, 50))
        bits_of = [0] * 4 + [10, 10, 11, 11, 10, 10, 10, 10, 10, 9, 9, 8, 7, 7, 8, 7, 7, 6, 6, 5, 5]
        copy_base = [2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 18, 22, 30]
        copy_bits = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 2, 2, 3, 3]

        def stream(length, change, word):
            pre, act, suf = changes[3 * change:3 * change + 3]
            left = max(0, length - (act if act < 10 else act - 11 if act > 11 else 0))
            size = 1 + len(affixes[pre]) + left + len(affixes[suf])
            bits = []
            put = lambda v, n: bits.extend((v >> i) & 1 for i in range(n))
            put(0, 1); put(1, 1); put(0, 1); put(0, 2); put(size - 1, 16)   # window, last, size
            put(0, 3); put(0, 6); put(0, 2); put(0, 2)     # one block type each, no direct distances
            code = max(i for i, b in enumerate(copy_base) if b <= length)
            command = ((2, 3)[code >> 3] << 6) | (1 << 3) | (code & 7)      # one literal, then the word
            x = (word + (change << bits_of[length])) + 1 + 4                # distance is that + 2
            n = x.bit_length() - 2
            put(1, 2); put(0, 2); put(ord("x"), 8)         # codes with one symbol each
            put(1, 2); put(0, 2); put(command, 10)
            put(1, 2); put(0, 2); put(16 + ((n - 1) << 1 | (x >> n) & 1), 6)
            put(length - copy_base[code], copy_bits[code])
            put(x & ((1 << n) - 1), n)
            bits += [0] * (-len(bits) % 8)
            return bytes(sum(b << i for i, b in enumerate(bits[k:k + 8]))
                         for k in range(0, len(bits), 8))
        r = random.Random(26)
        jobs = [(n, c, w) for n in range(4, 25) for c in range(121)
                for w in (0, (1 << bits_of[n]) - 1, r.randrange(1 << bits_of[n]))]
        jobs += [(n, 0, w) for n in range(4, 25) for w in range(1 << bits_of[n])]
        packed = [stream(*j) for j in jobs]
        got = self.js([("brotli-11", p, 200) for p in packed])
        def real(p):
            try:
                return sha(brotli.decompress(p))
            except brotli.error:        # nothing is left of the word: not a stream
                return None
        wrong = [j for j, p, g in zip(jobs, packed, got) if g.get("sha") != real(p)]
        self.assertEqual(wrong[:5], [])

    def test_damaged_data(self):
        """A changed, cut or lengthened file either gives what the real
        program gives, or one plain sentence. It never hangs and never grows
        past the limit. Checksums inside the formats are switched off where
        the format allows, so that the damage reaches the unpackers."""
        r = random.Random(26)
        text = (ROOT / "README.md").read_bytes()[:9000] + bytes(500) + r.randbytes(300)
        def whole(make):
            def undo(b):
                d = make(); data = d.decompress(b)
                if not d.eof or d.unused_data:
                    raise ValueError("cut short, or something follows the end")
                return data
            return undo
        real = {"xz-9": (lzma.compress(text, check=lzma.CHECK_NONE, preset=6),
                         whole(lzma.LZMADecompressor)),
                "bz2-9": (bz2.compress(text), whole(bz2.BZ2Decompressor))}
        if brotli:
            real["brotli-11"] = (brotli.compress(text), brotli.decompress)
        if shutil.which("zstd"):
            real["zstd-19"] = (cli(["zstd", "-19", "-q", "-c", "--no-check"], text),
                               lambda b: cli(["zstd", "-d", "-q", "-c"], b))
        for strategy, (good, undo) in real.items():
            jobs = [b"", good[:-1], good + b"\1", bytes(40)]
            for i in range(120 if strategy == "zstd-19" else 700):
                b = bytearray(good)
                for _ in range(r.choice((1, 1, 1, 2, 5))):
                    # half of the changes in the first 200 bytes, where the tables are
                    b[r.randrange(min(200, len(b)) if i % 2 else len(b))] = r.randrange(256)
                if i % 9 == 0:
                    del b[r.randrange(len(b)):]
                jobs.append(bytes(b))
            for b, g in zip(jobs, self.js([(strategy, b, 20_000) for b in jobs])):
                self.assertLess(g["ms"], 3000, strategy)
                try:
                    want = undo(b)
                except Exception:
                    want = None
                # The program zstd does not notice every stream that ends in the
                # wrong place, which RFC 8878 calls corrupted; the app does.
                stricter = strategy == "zstd-19" and "error" in g
                if want is not None and len(want) <= 20_000 and not stricter:
                    self.assertEqual(g.get("sha", g.get("error")), sha(want), strategy)
                elif "error" in g:
                    self.assertTrue(g["plain"] and any(s in g["error"] for s in SAYINGS), g)
                elif strategy == "brotli-11":
                    self.fail("the app accepts data that the real library refuses")
                if "sha" in g:
                    self.assertLessEqual(g["n"], 20_000)

    def test_the_limit_stops_a_bomb(self):
        data = bytes(30_000_000)
        jobs = [("xz-9", lzma.compress(data), 1000), ("bz2-9", bz2.compress(data), 1000)]
        if brotli:
            jobs.append(("brotli-11", brotli.compress(data), 1000))
        if shutil.which("zstd"):
            jobs.append(("zstd-19", cli(["zstd", "-19", "-q", "-c"], data), 1000))
        for (strategy, _, _), g in zip(jobs, self.js(jobs)):
            self.assertIn("expands beyond its declared size", g.get("error", ""), strategy)
            self.assertLess(g["ms"], 2000)

    def test_what_is_not_supported_is_said(self):
        bcj = lzma.compress(b"x" * 100, filters=[{"id": lzma.FILTER_X86},
                                                 {"id": lzma.FILTER_LZMA2, "preset": 6}])
        got = self.js([("xz-9", bcj, 100), ("lzip", b"", 1), ("__proto__", b"", 1), ("bz2-9", b"", -1)])
        self.assertIn("an xz filter other than LZMA2", got[0]["error"])
        self.assertIn("no unpacker", got[1]["error"])
        self.assertIn("no unpacker", got[2]["error"])
        self.assertIn("no size limit", got[3]["error"])


if __name__ == "__main__":
    unittest.main()

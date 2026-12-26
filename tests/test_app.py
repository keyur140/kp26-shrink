#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the app (KP26 Shrink OS) that run without a browser.

The app's own code is run under Node: the part of app/app.js that has no
screen in it (ZIP reading, hashing, the manifest rules, sealing, opening,
restoring, the update list) and the service worker app/sw.js, each with small
stand-ins for the few browser things they touch. Nothing here is a copy of
the app's logic: the tests read the files that are served.

What a browser alone can show (the page under its content security policy, the
buttons, and what comes out of the browser's own encoders) is tried in a real
one by tests/app_in_browser.mjs. The move from one version to the next is
checked by hand before a release; see CHANGELOG.md.

Run: python3 -m unittest discover -s tests -v   (from the repository root)"""
import gzip, hashlib, json, random, re, shutil, subprocess, sys, tempfile, unittest, zipfile
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import kp26shrink as ks
import kp26verify as kv
from test_security import HOSTILE_NAMES, PLAIN_NAMES, HOSTILE_EXTS, seal

APP = ROOT / "app"
WEB = ROOT / "docs"
ANDROID = ROOT / "android" / "app" / "src" / "main" / "assets"
MARK = '<img src=x onerror="window.__kp26_poc=1">'


# What one version is in the browser's store: every file of the app, the
# address "./" and the list.
SAVED = len(json.loads((APP / "version.json").read_text(encoding="utf-8"))["files"]) + 2


def app_js():
    return (APP / "app.js").read_text(encoding="utf-8")


def app_logic():
    """Everything in app/app.js above the screen code."""
    js = app_js()
    unpackers = "\n".join((APP / n).read_text(encoding="utf-8").replace('"use strict";', "")
                          for n in ("brotli-words.js", "unpack.js"))
    return unpackers + "\n" + js[:js.index("/* ---------- UI ----------")]


def app_updates():
    """The update object of app/app.js (it is defined below the screen code)."""
    js = app_js()
    return js[js.index('const META="kp26-shrink-meta"'):js.index("let pendingUpdate=null;")]


# Stand-ins for what the logic expects from a page when it is loaded.
PRELUDE = r'''"use strict";
const window=globalThis;
if(typeof File==="undefined")globalThis.File=require("buffer").File;
if(typeof navigator==="undefined")globalThis.navigator={};
globalThis.indexedDB={open:()=>({})};   // the library is not opened in these tests
let packMode="exact";
function toast(){} function progress(){}
'''

# A small stand-in for the browser's Cache Storage and for the website.
FAKE_SITE = r'''
class FakeCache{
  constructor(){this.m=new Map()}
  key(req,noSearch){const u=new URL(typeof req==="string"?req:req.url,BASE);if(noSearch)u.search="";return u.href}
  async put(req,resp){this.m.set(this.key(req),resp)}
  async match(req,opts){
    const want=this.key(req,opts&&opts.ignoreSearch);
    for(const[k,v]of this.m)if((opts&&opts.ignoreSearch?this.key(k,true):k)===want)return v.clone();
    return undefined}
  async keys(){return[...this.m.keys()]}
}
const BASE="https://site.example/kp26-shrink/",store=new Map(),asked=[];
globalThis.caches={
  async open(n){if(!store.has(n))store.set(n,new FakeCache());return store.get(n)},
  async keys(){return[...store.keys()]},async delete(n){return store.delete(n)}};
let site={},online=true;
function loadSite(dir,names){site={};for(const n of names)site[n]=require("fs").readFileSync(require("path").join(dir,n))}
globalThis.fetch=async(req)=>{
  const u=new URL(typeof req==="string"?req:req.url,BASE);
  asked.push(u.pathname.replace("/kp26-shrink/","")+u.search);
  if(!online)throw new TypeError("offline");
  const body=site[u.pathname.replace("/kp26-shrink/","")];
  return body===undefined?new Response("no",{status:404})
    :new Response(body,{status:200,headers:{"Content-Type":"x/test"}})};
const cachesNow=async()=>{const out={};for(const[k,c]of store)out[k]=c.m.size;
  const cur=await(await caches.open("kp26-shrink-meta")).match("current");
  return{caches:out,current:cur?await cur.text():null}};
'''

TAIL = r'''
(async()=>{
  const input=JSON.parse(require("fs").readFileSync(process.argv[2],"utf8"));
  const result=await(async()=>{%s})();
  console.log(JSON.stringify(result===undefined?null:result));
})().catch(e=>{console.error(e);process.exit(1)});
'''


def run_node(test, script, data=None):
    """Run a script under Node; its last line of output is the JSON result."""
    if not shutil.which("node"):
        test.skipTest("node not available")
    with tempfile.TemporaryDirectory() as td:
        inp = Path(td) / "input.json"
        inp.write_text(json.dumps(data), encoding="utf-8")
        js = Path(td) / "app_test.js"
        js.write_text(script, encoding="utf-8")
        r = subprocess.run(["node", str(js), str(inp)], capture_output=True,
                           text=True, timeout=180)
        test.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-3000:])
        return json.loads(r.stdout.strip().splitlines()[-1])


def in_app(test, body, data=None, updates=False):
    """Run `body` (the inside of an async function; `input` holds `data`)
    with the app's logic loaded."""
    script = PRELUDE + app_logic()
    if updates:
        script += FAKE_SITE + app_updates()
    return run_node(test, script + TAIL % body, data)


def base_manifest(payload, **extra):
    m = {"format": "kp26shrink/2", "original_name": "note.txt", "kind": "file",
         "mode": "exact", "original_bytes": len(payload),
         "original_sha256": ks.sha_bytes(payload), "strategy": "stored-raw",
         "payload_ext": "bin", "payload_bytes": len(payload),
         "payload_sha256": ks.sha_bytes(payload), "exact_reconstruction": True,
         "quality_db": None, "shrink_ratio": 1.0,
         "contract": {"level": "Level 1 — EXACT", "guarantee": "x"}, "decision": "d"}
    m.update(extra)
    return m


# Read every container named in input.files; say for each whether the app
# accepts it, and what it says when it does not.
OPEN_ALL = r'''
const fs=require("fs"),out={};
for(const f of input.files){
  try{const o=await openKp26(new Blob([fs.readFileSync(f)]));
    out[f]={opened:true,ok:o.verification.ok,failures:o.verification.failures,level:o.verification.level,
            name:o.manifest.original_name};
    if(input.restore){try{const r=await restorePayload(o);
        out[f].restored=Buffer.from(r.data).toString("base64");out[f].restoredName=r.name;out[f].exact=r.exactVerified}
      catch(e){out[f].restoreError=e.message}}
  }catch(e){out[f]={opened:false,error:e.message}}
}
return out;'''


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.metas, self.scripts, self.attrs, self.tags = [], [], [], []
        self._in_script = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        self.attrs.extend((tag, k, v) for k, v in attrs)
        if tag == "meta":
            self.metas.append(a)
        if tag == "script":
            self._in_script = {"attrs": a, "text": ""}
            self.scripts.append(self._in_script)

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_script = None

    def handle_data(self, data):
        if self._in_script is not None:
            self._in_script["text"] += data


class TestAppPage(unittest.TestCase):
    """What can be read off the files: nothing builds HTML from text, the
    page allows no inline script or style, and the served copies are the
    ones the release list describes."""

    def test_no_markup_is_built_from_text(self):
        for name in ("app.js", "sw.js"):
            code = (APP / name).read_text(encoding="utf-8")
            for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML",
                         "document.write", "eval(", "new Function",
                         "setTimeout(\"", "setTimeout('", "srcdoc"):
                with self.subTest(file=name, sink=sink):
                    self.assertNotIn(sink, code)

    def test_page_allows_no_inline_script_or_style(self):
        page = PageParser()
        page.feed((APP / "index.html").read_text(encoding="utf-8"))
        policies = [m.get("content", "") for m in page.metas
                    if (m.get("http-equiv") or "").lower() == "content-security-policy"]
        self.assertEqual(len(policies), 1, "one content security policy")
        rules = {part.split()[0]: part.split()[1:]
                 for part in policies[0].split(";") if part.strip()}
        self.assertEqual(rules["default-src"], ["'none'"])
        self.assertEqual(rules["script-src"], ["'self'"])
        self.assertEqual(rules["style-src"], ["'self'"])
        self.assertEqual(rules["connect-src"], ["'self'"])
        self.assertEqual(rules["object-src"], ["'none'"])
        self.assertEqual(rules["base-uri"], ["'none'"])
        self.assertEqual(rules["form-action"], ["'none'"])
        for word in ("unsafe-inline", "unsafe-eval", "http:", "https:", "*"):
            self.assertNotIn(word, policies[0])
        # the policy comes before anything it has to govern
        self.assertLess(page.tags.index("meta"), page.tags.index("link"))
        # scripts: one file of the app; the only inline block is data, not code
        code = [s for s in page.scripts
                if (s["attrs"].get("type") or "text/javascript") != "application/ld+json"]
        self.assertEqual([s["attrs"].get("src") for s in code], ["brotli-words.js", "unpack.js", "app.js"])
        self.assertTrue(all(not s["text"].strip() for s in code))
        for s in page.scripts:
            if s["attrs"].get("type") == "application/ld+json":
                json.loads(s["text"])
        self.assertNotIn("style", page.tags)
        for tag, attr, value in page.attrs:
            with self.subTest(tag=tag, attr=attr):
                self.assertNotEqual(attr, "style")
                self.assertFalse(attr.startswith("on"), f"inline handler {attr}")
                self.assertNotIn("javascript:", (value or "").lower())
        # links that leave the app open in a new place and tell it nothing
        for tag, attr, value in page.attrs:
            if tag == "a" and attr == "href" and re.match(r"https?:", value or ""):
                self.assertIn(("a", "rel", "noopener noreferrer"), page.attrs)

    def test_release_list_and_copies_are_current(self):
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "build_app.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # the same, worked out here without the tool
        listing = json.loads((WEB / "version.json").read_text(encoding="utf-8"))
        for name, digest in listing["files"].items():
            for folder in (APP, WEB, ANDROID):
                with self.subTest(file=name, folder=folder.name):
                    self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), digest)
        text = "".join(f"{n} {listing['files'][n]}\n" for n in sorted(listing["files"]))
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), listing["digest"])
        version = re.search(r'^const APP_VERSION="([0-9.]+)";$', app_js(), re.M).group(1)
        self.assertEqual(listing["app_version"], version)
        self.assertEqual(listing["version"], f"{version}+{listing['digest'][:12]}")
        self.assertTrue(listing["notes"] and all(isinstance(n, str) for n in listing["notes"]))
        self.assertEqual((WEB / "sw.js").read_bytes(), (APP / "sw.js").read_bytes())
        # every file the page asks for is a file of the release
        page = PageParser()
        page.feed((APP / "index.html").read_text(encoding="utf-8"))
        asked = {v for tag, attr, v in page.attrs
                 if (tag, attr) in (("script", "src"), ("link", "href"), ("img", "src"))}
        self.assertTrue(asked and asked <= set(listing["files"]), asked - set(listing["files"]))


class TestAppRules(unittest.TestCase):
    """The app treats a container, and its own library, as data from
    somewhere else."""

    def test_name_rule_is_the_same_in_all_three_tools(self):
        names = HOSTILE_NAMES + PLAIN_NAMES + [
            "😀" * 255, "😀" * 256, "a" * 254 + "😀", "a:b", "ab:", ":a", "a", "..a", "a..",
            "…", " ", "name ", "CON", "a\u2028b", "a\u0085b", "\u202egnp.exe", 7, None, ["a"], {"a": 1}, True]
        exts = HOSTILE_EXTS + ["a", "A1", "x" * 16, "gz", "７", 7, None]
        got = in_app(self, "return{names:input.names.map(plainName),exts:input.exts.map(e=>typeof e===\"string\"&&EXT_RULE.test(e))};",
                     {"names": names, "exts": exts})

        def engine(name):
            try:
                ks.safe_file_name(name, "name")
                return True
            except ValueError:
                return False
        for name, app_says in zip(names, got["names"]):
            with self.subTest(name=repr(name)[:60]):
                self.assertEqual(app_says, engine(name), "app and engine")
                self.assertEqual(app_says, kv.plain_name(name), "app and verifier")
        for name in HOSTILE_NAMES:
            self.assertFalse(got["names"][names.index(name)], repr(name))
        for name in PLAIN_NAMES:
            self.assertTrue(got["names"][names.index(name)], repr(name))
        for ext, app_says in zip(exts, got["exts"]):
            with self.subTest(ext=repr(ext)):
                self.assertEqual(app_says, isinstance(ext, str) and bool(kv.EXT_RULE.match(ext)))

    def test_hostile_manifests_are_refused(self):
        cases = {
            "name-number": dict(original_name=5), "name-slash": dict(original_name="a/b.txt"),
            "name-dotdot": dict(original_name=".."), "name-backslash": dict(original_name="a\\b.txt"),
            "name-drive": dict(original_name="C:evil.txt"), "name-control": dict(original_name="a\nb.txt"),
            "name-long": dict(original_name="x" * 256), "kind-object": dict(kind={"a": 1}),
            "kind-missing": dict(kind=None), "ratio-markup": dict(shrink_ratio=MARK),
            "ratio-text": dict(shrink_ratio="NaN"), "bytes-text": dict(original_bytes="10"),
            "bytes-negative": dict(original_bytes=-1), "bytes-float": dict(payload_bytes=1.5),
            "bytes-huge": dict(original_bytes=2 ** 60), "sha-markup": dict(original_sha256=MARK),
            "sha-short": dict(original_sha256="abc"), "sha-upper": dict(payload_sha256="A" * 64),
            "exact-text": dict(exact_reconstruction="yes"), "contract-list": dict(contract=[1, 2]),
            "contract-level-object": dict(contract={"level": {"x": 1}}),
            "decision-object": dict(decision={"x": 1}), "strategy-number": dict(strategy=7),
            "mode-list": dict(mode=[MARK]), "quality-text": dict(quality_db=MARK),
            "format-other": dict(format="other/1"), "format-markup": dict(format="kp26shrink/2" + MARK),
            "format-number": dict(format=2), "generated-slash": dict(generated_filename="../x"),
            "ext-slash": dict(payload_ext="x/y"), "ext-dotdot": dict(payload_ext="../x"),
            "ext-space": dict(payload_ext="a b"), "ext-empty": dict(payload_ext=""),
            "ext-long": dict(payload_ext="x" * 17), "ext-number": dict(payload_ext=7),
        }
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            files = {}
            for name, extra in cases.items():
                q = ("hello kp26 " + name).encode()
                seal(td / f"{name}.kp26", base_manifest(q, **extra), {"payload.bin": q})
                files[name] = str(td / f"{name}.kp26")
            # shapes that are not a manifest at all
            for name, raw in (("manifest-list", b"[1,2]"), ("manifest-number", b"7"),
                              ("manifest-text", b'"x"'), ("manifest-null", b"null"),
                              ("manifest-notjson", b"{oops"), ("manifest-badutf8", b'{"a":"\xff"}')):
                with zipfile.ZipFile(td / f"{name}.kp26", "w") as z:
                    z.writestr("manifest.json", raw)
                    z.writestr("payload.bin", b"x")
                files[name] = str(td / f"{name}.kp26")
            # a bundle is named for what it is
            q = b"bundle"
            seal(td / "bundle.kp26", {"format": "kp26shrink-bundle/2", "items": []}, {"payloads/0.bin": q})
            # controls: markup in every text field is still only text, and is accepted
            q = b"hello kp26 control"
            seal(td / "markup.kp26", base_manifest(
                q, original_name="a" + MARK.replace("/", "") + ".txt", kind=MARK, mode=MARK,
                strategy=MARK, decision=MARK, contract={"level": MARK, "guarantee": MARK},
                quality_note=MARK), {"payload.bin": q})
            seal(td / "proto.kp26", base_manifest(b"hello kp26 proto", **{"__proto__": {"polluted": True}}),
                 {"payload.bin": b"hello kp26 proto"})
            got = in_app(self, OPEN_ALL + "", {"files": list(files.values()) + [
                str(td / "bundle.kp26"), str(td / "markup.kp26"), str(td / "proto.kp26")]})
            for name, path in files.items():
                with self.subTest(case=name):
                    self.assertFalse(got[path]["opened"], got[path])
                    self.assertTrue(got[path]["error"].startswith("manifest refused: "), got[path])
            self.assertIn("bundle", got[str(td / "bundle.kp26")]["error"])
            self.assertIn("1 to 10000 files", got[str(td / "bundle.kp26")]["error"])
            for control in ("markup.kp26", "proto.kp26"):
                self.assertTrue(got[str(td / control)]["opened"] and got[str(td / control)]["ok"],
                                got[str(td / control)])
            polluted = in_app(self, 'await openKp26(new Blob([require("fs").readFileSync(input.f)]));return({}).polluted===undefined;',
                              {"f": str(td / "proto.kp26")})
            self.assertTrue(polluted)

    def test_library_entries_are_never_trusted(self):
        # Any page on the same web address can write to the library, and it can
        # hold entries from before these checks. The screen is built from
        # viewOf(), so that is what must cope.
        body = r'''
const good={format:"kp26shrink/2",original_name:"ok.txt",kind:"file",mode:"exact",original_bytes:3,
  original_sha256:"a".repeat(64),strategy:"stored-raw",payload_ext:"txt",payload_bytes:3,
  payload_sha256:"b".repeat(64),exact_reconstruction:true,shrink_ratio:1};
const blob=new Blob(["x"]),mark=input.mark;
const entries=[
  {id:"ok",manifest:good,container:blob,thumb:"data:image/jpeg;base64,AAAA",addedAt:5},
  undefined,null,7,"text",{id:"j1"},{id:"j2",manifest:"text",container:blob},
  {id:"j3",manifest:good,container:"not a blob"},
  {id:"j4",manifest:{...good,kind:{toString:1}},container:blob},
  {id:mark,manifest:{...good,original_name:mark,kind:mark},container:blob,thumb:"javascript:alert(1)",addedAt:mark},
  {id:"j6",manifest:good,container:blob,thumb:"data:text/html,<script>1</script>",addedAt:-5},
  {id:"j7",manifest:{...good,original_bytes:"9".repeat(400),shrink_ratio:mark},container:blob,thumb:'x" onerror="1'},
  {id:"j8",manifest:[1,2,3],container:null,thumb:{a:1}},
  {id:"j9",manifest:{...good,original_name:"x".repeat(5000)+".txt"},container:blob},
  {id:"j10",manifest:{...good,original_bytes:-1},container:blob},
  {id:"j11",manifest:{...good,kind:"x".repeat(9000)},container:blob,thumb:"data:image/svg+xml;base64,AAAA"},
];
return entries.map(e=>{const v=viewOf(e);
  return{refused:v.refused,name:v.name,kind:v.kind,group:v.group,orig:v.orig,pay:v.pay,ratio:v.ratio,
         exact:v.exact,sha:v.sha,thumb:v.thumb,addedAt:v.addedAt,types:Object.keys(v).sort().join(",")}});'''
        views = in_app(self, body, {"mark": MARK})
        ok = views[0]
        self.assertIsNone(ok["refused"])
        self.assertEqual((ok["name"], ok["kind"], ok["group"], ok["orig"], ok["pay"], ok["exact"]),
                         ("ok.txt", "file", "file", 3, 3, True))
        self.assertEqual(ok["thumb"], "data:image/jpeg;base64,AAAA")
        refused = [bool(v["refused"]) for v in views]
        #          ok     undef null  7     text  j1    j2    j3    j4    mark   j6     j7    j8    j9    j10   j11
        self.assertEqual(refused, [False, True, True, True, True, True, True, True, True, False, False, True, True, True, True, False])
        for v in views:
            with self.subTest(view=str(v)[:80]):
                self.assertEqual(v["types"], ok["types"], "same fields whatever was stored")
                self.assertIsInstance(v["name"], str)
                self.assertLessEqual(len(v["name"]), 300)
                self.assertIsInstance(v["kind"], str)
                self.assertLessEqual(len(v["kind"]), 40)
                self.assertIn(v["group"], ("image", "video", "audio", "file"))
                for k in ("orig", "pay"):
                    self.assertIsInstance(v[k], (int, float))
                    self.assertGreaterEqual(v[k], 0)
                self.assertIsInstance(v["exact"], bool)
                self.assertTrue(v["thumb"] is None or re.match(r"data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/=]*$", v["thumb"]),
                                v["thumb"])
                self.assertIsInstance(v["addedAt"], (int, float))


class TestAppAndEngineAgree(unittest.TestCase):
    """A container made by one tool opens in the other."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def test_containers_made_by_the_engine_open_in_the_app(self):
        # The engine writes whole-number values as 30.0; JavaScript would
        # write 30. The app must check canonical form on the numbers as they
        # were written, or it refuses every container the engine makes.
        files = []
        text = self.dir / "notes.txt"
        text.write_text("the engine made this container\n" * 300)
        ks.pack(text, "exact", self.dir / "notes.kp26")
        files.append(self.dir / "notes.kp26")
        recipe = self.dir / "grad.recipe.json"
        recipe.write_text(json.dumps({"generator": "text-repeat", "text": "kp26 ", "repeats": 400}))
        ks.pack_recipe(recipe, self.dir / "recipe.kp26")
        files.append(self.dir / "recipe.kp26")
        raw = random.Random(26).randbytes(4000)
        (self.dir / "noise.bin").write_bytes(raw)
        ks.pack(self.dir / "noise.bin", "exact", self.dir / "noise.kp26")
        files.append(self.dir / "noise.kp26")
        q = b"numbers as the engine writes them"
        seal(self.dir / "floats.kp26", base_manifest(
            q, shrink_ratio=30.0, quality_db=100.0, segment_min_db=-0.0, encode_seconds=1e-07,
            checks={"a": 1.5e+20, "b": [0.0, 2.50, 10]}), {"payload.bin": q})
        files.append(self.dir / "floats.kp26")
        texts = [zipfile.ZipFile(f).read("manifest.json").decode() for f in files]
        self.assertTrue(any(re.search(r"[0-9]\.0[,}\]]", t) for t in texts[:3]),
                        "the engine no longer writes 30.0-style numbers; this test needs another example")
        got = in_app(self, OPEN_ALL, {"files": [str(f) for f in files], "restore": True})
        for f in files:
            with self.subTest(container=f.name):
                self.assertTrue(got[str(f)]["opened"], got[str(f)])
                self.assertTrue(got[str(f)]["ok"], got[str(f)])
                self.assertIn("full", got[str(f)]["level"])
        # what the app can undo itself comes back exactly; the rest is named
        import base64
        noise = got[str(self.dir / "noise.kp26")]
        self.assertEqual(base64.b64decode(noise["restored"]), raw)
        self.assertTrue(noise["exact"])
        self.assertIn("kp26shrink.py unpack", got[str(self.dir / "recipe.kp26")]["restoreError"])

    def test_canonical_form_agrees_on_text_and_numbers(self):
        rng = random.Random(2026)
        alphabet = "abc XYZ 019 _-./\\\"'<>&\n\t\x01\x1f\x7f é ü न ो 中 😀 \u2028 \ufeff"

        def text():
            return "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 12)))

        def value(depth=0):
            pick = rng.random()
            if depth > 2 or pick < 0.5:
                return rng.choice([
                    None, True, False, 0, -1, 7, 2 ** 40, 10 ** 22, 0.0, -0.0, 1.0, 30.0, 2.5, 1e-07,
                    1.5e+20, 1e+300, 5e-324, 123456789.125, rng.random(), rng.uniform(-1e6, 1e6),
                    rng.randint(-10 ** 6, 10 ** 6), text(), "n1:0", "123", "1e5"])
            if pick < 0.75:
                return [value(depth + 1) for _ in range(rng.randint(0, 4))]
            return {"k" + str(rng.randint(0, 30)) + rng.choice(["", "_a", "Z", "-", "."]): value(depth + 1)
                    for _ in range(rng.randint(0, 5))}
        samples = [{"k": value(), "z": value(), "a": value()} for _ in range(300)]
        canonical = [ks.canonical_json(s).decode() for s in samples]
        spaced = [json.dumps(s, sort_keys=True, ensure_ascii=False) for s in samples]
        unsorted = [json.dumps(dict(reversed(list(s.items()))), separators=(",", ":"), ensure_ascii=False)
                    for s in samples]
        escaped = [json.dumps(s, sort_keys=True, separators=(",", ":"), ensure_ascii=True) for s in samples]
        got = in_app(self, 'const same=t=>{try{return canonicalAsWritten(t)===t}catch(e){return"error: "+e.message}};'
                           'return Object.fromEntries(Object.entries(input).map(([k,list])=>[k,list.map(same)]));',
                     {"canonical": canonical, "spaced": spaced, "unsorted": unsorted, "escaped": escaped})
        for i, ok in enumerate(got["canonical"]):
            self.assertIs(ok, True, canonical[i])
        for i in range(len(samples)):
            if spaced[i] != canonical[i]:
                self.assertIs(got["spaced"][i], False, spaced[i])
            if unsorted[i] != canonical[i]:
                self.assertIs(got["unsorted"][i], False, unsorted[i])
            if escaped[i] != canonical[i]:
                self.assertIs(got["escaped"][i], False, escaped[i])

    def test_containers_made_by_the_app_open_in_the_engine(self):
        # The app's own packFile seals three files; the independent verifier
        # must accept each, and the engine must give back the same bytes.
        originals = {
            "notes for you.txt": ("the app made this container\n" * 400).encode(),
            # a file that is itself a .gz is stored as it is, and must not be unzipped on the way out
            "archive.tar.gz": gzip.compress(random.Random(7).randbytes(3000), mtime=0),
            "no extension": random.Random(8).randbytes(2000),
            "ünï नोट 😀.bin": bytes(range(256)) * 4,
        }
        for name, data in originals.items():
            (self.dir / name).write_bytes(data)
        body = r'''
const fs=require("fs"),path=require("path"),out={};
for(const name of input.names){
  const data=fs.readFileSync(path.join(input.dir,name));
  const{manifest,container}=await packFile(new File([data],name));
  const opened=await openKp26(container);
  const restored=await restorePayload(opened);
  fs.writeFileSync(path.join(input.dir,name+".kp26"),Buffer.from(await container.arrayBuffer()));
  out[name]={strategy:manifest.strategy,ext:manifest.payload_ext,ok:opened.verification.ok,
    entries:opened.verification.entriesChecked,tool:manifest.tool_version,
    same:Buffer.compare(Buffer.from(restored.data),data)===0,exact:restored.exactVerified,name:restored.name};
}
return out;'''
        got = in_app(self, body, {"dir": str(self.dir), "names": list(originals)})
        version = re.search(r'^const APP_VERSION="([0-9.]+)";$', app_js(), re.M).group(1)
        self.assertEqual(got["notes for you.txt"]["strategy"], "gzip (browser)")
        self.assertEqual((got["archive.tar.gz"]["strategy"], got["archive.tar.gz"]["ext"]), ("stored-raw", "gz"))
        self.assertEqual((got["no extension"]["strategy"], got["no extension"]["ext"]), ("stored-raw", "bin"))
        for name, data in originals.items():
            with self.subTest(file=name):
                g = got[name]
                self.assertTrue(g["ok"] and g["same"] and g["exact"], g)
                self.assertEqual((g["name"], g["entries"], g["tool"]), (name, 2, "kp26-shrink-os/" + version))
                container = self.dir / (name + ".kp26")
                report = kv.verify(container)
                self.assertTrue(report["ok"], report)
                self.assertIn("Merkle root", report["checks"])
                self.assertIn("canonical manifest", report["checks"])
                back = self.dir / ("back " + name)
                ks.unpack(container, back)
                self.assertEqual(back.read_bytes(), data)


class TestWhatTheAppKeepsAndSays(unittest.TestCase):
    """App 1.1.2: an animation is not shrunk to one frame, transparency
    counts in the quality number, a fall back to exact is written into the
    container, and the fields of engine 0.5.3 are understood."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def test_an_animation_is_recognised_from_its_bytes(self):
        import numpy as np
        from PIL import Image
        frames = [Image.fromarray(np.full((16, 16, 3), v, np.uint8)) for v in (0, 120, 250)]
        expect = {}
        for ext in ("gif", "png", "webp"):
            moving, still = self.dir / f"moving.{ext}", self.dir / f"still.{ext}"
            frames[0].save(moving, save_all=True, append_images=frames[1:], duration=80, loop=0)
            frames[1].save(still)
            expect[str(moving)], expect[str(still)] = True, False
            # the first half of an animation: whatever the answer, it must come
            cut = self.dir / f"cut.{ext}"
            cut.write_bytes(moving.read_bytes()[:moving.stat().st_size // 2])
            expect[str(cut)] = None
        # a still WebP in the long form (it has a colour profile): no animation mark
        long_form = self.dir / "profiled.webp"
        frames[1].save(long_form, lossless=True, icc_profile=bytes(range(256)))
        self.assertEqual(long_form.read_bytes()[12:16], b"VP8X")
        expect[str(long_form)] = False
        for name, brand, moving in (("seq.avif", b"avis", True), ("one.avif", b"avif", False)):
            f = self.dir / name
            f.write_bytes(b"\x00\x00\x00\x1cftyp" + brand + b"\x00" * 20)
            expect[str(f)] = moving
        for name, data in (("empty.gif", b""), ("header.gif", b"GIF89a"),
                           ("blocks.gif", b"GIF89a" + b"\x01\x00\x01\x00\x00\x00\x00" + b"\x21\xff" * 500),
                           ("words.png", b"\x89PNG\r\n\x1a\n" + b"\xff" * 40),
                           ("text.txt", b"not a picture at all")):
            f = self.dir / name
            f.write_bytes(data)
            expect[str(f)] = False
        got = in_app(self, r"""const fs=require("fs"),out={};
for(const f of input.files)out[f]=isAnimated(new Uint8Array(fs.readFileSync(f)));
return out;""", {"files": list(expect)})
        for f, moving in expect.items():
            with self.subTest(file=Path(f).name):
                self.assertIsInstance(got[f], bool)
                if moving is not None:
                    self.assertEqual(got[f], moving)

    def test_the_quality_number_sees_transparency_as_the_engine_does(self):
        import numpy as np
        rng = np.random.default_rng(26)
        a = rng.integers(0, 256, (24, 24, 4), dtype=np.uint8)
        a[..., 3] = np.linspace(0, 255, 24).astype(np.uint8)[None, :]
        a[:6, :, 3] = 0
        solid = a.copy(); solid[..., 3] = 255                       # transparency lost
        hidden = a.copy(); hidden[:6, :, :3] = 255 - hidden[:6, :, :3]  # only unseen colour differs
        rough = a.copy(); rough[..., :3] = (rough[..., :3] // 16) * 16     # colour coarser
        opaque = a.copy(); opaque[..., 3] = 255
        opaque_rough = rough.copy(); opaque_rough[..., 3] = 255
        pairs = {"same": (a, a), "solid": (a, solid), "hidden": (a, hidden),
                 "rough": (a, rough), "opaque": (opaque, opaque_rough)}
        got = in_app(self, r"""const out={};
for(const[name,[a,b]]of Object.entries(input))
  out[name]=pixelQualityDb(Uint8ClampedArray.from(a),Uint8ClampedArray.from(b));
return out;""", {k: [x.flatten().tolist(), y.flatten().tolist()] for k, (x, y) in pairs.items()})
        self.assertEqual(got["same"], 99)
        self.assertEqual(got["hidden"], 99)
        self.assertLess(got["solid"], 24)           # below the floor of Max
        for name in ("solid", "rough"):             # the engine measures the same number
            self.assertAlmostEqual(got[name], ks.picture_quality(*pairs[name])[0], places=2)
        # a picture without transparency: the plain PSNR over R, G and B, as before
        plain = round(ks.psnr(opaque[..., :3], opaque_rough[..., :3]), 2)
        self.assertAlmostEqual(got["opaque"], plain, places=2)

    def test_the_fields_of_engine_0_5_3_are_understood(self):
        form = {"kind": "pixels", "mode": "RGB", "width": 4, "height": 4, "bits": 8}
        media = dict(kind="image", strategy="webp-lossless", payload_ext="webp",
                     exact_reconstruction=False)
        good = {
            "lossless picture": dict(media, canonical_exact=True, canonical_form=form,
                                     reductions=["tags are not carried"], fallback_to_exact=False),
            "lossy picture": dict(media, strategy="webp-q80", canonical_exact=False,
                                  canonical_form=form, reductions=[]),
            "the file itself": dict(fallback_to_exact=True),
            "an older container": dict(media, exact_reconstruction=True),
            "nothing new in it": {},
        }
        bad = {
            "exact beside a re-encoded payload": dict(media, exact_reconstruction=True,
                                                      canonical_form=form),
            "same pixels without a form": dict(media, canonical_exact=True),
            "a form on the file itself": dict(canonical_form=form),
            "a form on packed bytes": dict(strategy="zstd-19", exact_reconstruction=False,
                                           canonical_form=form),
            "form is a list": dict(media, canonical_form=[1]),
            "canonical_exact is text": dict(media, canonical_exact="yes", canonical_form=form),
            "fallback is a number": dict(fallback_to_exact=1),
            "reductions is text": dict(media, reductions="tags"),
            "reductions holds a number": dict(media, reductions=["tags", 5]),
            "reductions holds markup that is too long": dict(media, reductions=[MARK * 20]),
            "too many reductions": dict(media, reductions=["x"] * 65),
        }
        cases = {name: base_manifest(b"x", **extra) for name, extra in {**good, **bad}.items()}
        got = in_app(self, r"""const out={};
for(const[name,m]of Object.entries(input)){
  try{checkManifest(m);const v=viewOf({manifest:m,container:new Blob([])});
      out[name]={ok:true,exact:v.exact,sameContent:v.sameContent}}
  catch(e){out[name]={ok:false,why:e.message}}
}
return out;""", cases)
        for name in good:
            with self.subTest(accepted=name):
                self.assertTrue(got[name]["ok"], got[name])
        for name in bad:
            with self.subTest(refused=name):
                self.assertFalse(got[name]["ok"], got[name])
                self.assertTrue(got[name]["why"].startswith("manifest refused: "))
        self.assertEqual((got["lossless picture"]["exact"], got["lossless picture"]["sameContent"]),
                         (False, True))
        self.assertEqual((got["lossy picture"]["exact"], got["lossy picture"]["sameContent"]),
                         (False, False))
        self.assertEqual((got["the file itself"]["exact"], got["the file itself"]["sameContent"]),
                         (True, False))

    def test_pictures_and_sound_from_engine_0_5_3_open_in_the_app(self):
        import numpy as np
        from PIL import Image
        flat = np.zeros((64, 64, 3), np.uint8)
        flat[:32] = (200, 30, 30); flat[32:, :32] = (20, 90, 200); flat[32:, 32:] = (250, 250, 250)
        Image.fromarray(flat).save(self.dir / "flat.png")
        rng = np.random.default_rng(26)
        x = np.linspace(0, 255, 320)[None, :].repeat(240, 0)
        y = np.linspace(0, 255, 240)[:, None].repeat(320, 1)
        photo = (np.stack([x, y, 255 - x], -1) + rng.normal(0, 4, (240, 320, 3)))
        Image.fromarray(photo.round().clip(0, 255).astype(np.uint8)).save(self.dir / "photo.png")
        Image.fromarray(rng.integers(0, 256, (48, 48, 3), dtype=np.uint8)).save(self.dir / "noise.png")
        expect = {"flat.png": ("webp-lossless", False, True, "flat.webp"),
                  "photo.png": ("webp-q80", False, False, "photo.webp"),
                  "noise.png": (None, True, None, "noise.png")}
        manifests = {}
        for name in expect:
            manifests[name] = ks.pack(self.dir / name, "small", self.dir / (name + ".kp26"))
        files = [str(self.dir / (name + ".kp26")) for name in expect]
        got = in_app(self, OPEN_ALL.replace(
            "name:o.manifest.original_name};",
            "name:o.manifest.original_name,view:viewOf({manifest:o.manifest,container:new Blob([])})};"),
            {"files": files, "restore": True})
        for name, (strategy, exact, same_content, back_name) in expect.items():
            with self.subTest(file=name):
                m, g = manifests[name], got[str(self.dir / (name + ".kp26"))]
                self.assertTrue(g["opened"] and g["ok"], g)
                self.assertIn("full", g["level"])
                if strategy:
                    self.assertEqual(m["strategy"], strategy)
                self.assertEqual(g["view"]["exact"], exact)
                self.assertIsNone(g["view"]["refused"])
                if exact:           # noise: small mode fell back to the file itself
                    self.assertIs(m["fallback_to_exact"], True)
                    self.assertTrue(g["exact"], g)
                else:               # the stored, re-encoded picture is handed out as it is
                    self.assertEqual(g["view"]["sameContent"], same_content)
                    self.assertEqual(g["restoredName"], back_name)
                    self.assertFalse(g["exact"])
                    import base64
                    self.assertEqual(ks.sha_bytes(base64.b64decode(g["restored"])),
                                     m["payload_sha256"])

    def test_a_fall_back_to_exact_is_written_into_the_container(self):
        import numpy as np
        from PIL import Image
        frames = [Image.fromarray(np.full((16, 16, 3), v, np.uint8)) for v in (0, 120, 250)]
        frames[0].save(self.dir / "moving.gif", save_all=True, append_images=frames[1:],
                       duration=80, loop=0)
        (self.dir / "notes.txt").write_text("words that pack well\n" * 300)
        body = r"""
const fs=require("fs"),path=require("path"),out={};
for(const[mode,name,type]of input.jobs){
  packMode=mode;
  const data=fs.readFileSync(path.join(input.dir,name));
  const{manifest,container}=await packFile(new File([data],name,{type}));
  const box=path.join(input.dir,mode+"-"+name+".kp26");
  fs.writeFileSync(box,Buffer.from(await container.arrayBuffer()));
  const opened=await openKp26(container);
  out[mode+" "+name]={box,ok:opened.verification.ok,exact:manifest.exact_reconstruction,
    fell:manifest.fallback_to_exact,has:"fallback_to_exact" in manifest,
    reductions:"reductions" in manifest,decision:manifest.decision};
}
return out;"""
        jobs = [["smart", "moving.gif", "image/gif"], ["max", "moving.gif", "image/gif"],
                ["exact", "moving.gif", "image/gif"], ["smart", "notes.txt", "text/plain"],
                ["exact", "notes.txt", "text/plain"]]
        got = in_app(self, body, {"dir": str(self.dir), "jobs": jobs})
        for mode in ("smart", "max"):
            g = got[mode + " moving.gif"]
            self.assertTrue(g["ok"] and g["exact"], g)
            self.assertIs(g["fell"], True)          # asked to shrink, kept exact
            self.assertIn("fallback reason: the picture is an animation", g["decision"])
            self.assertFalse(g["reductions"])       # nothing is missing from an exact copy
        g = got["smart notes.txt"]
        self.assertIs(g["fell"], False)             # there is no lossy way for a text
        self.assertIn("no lossy way for this kind of file", g["decision"])
        for name in ("exact moving.gif", "exact notes.txt"):
            self.assertFalse(got[name]["has"], got[name])    # exact was asked for
            self.assertNotIn("fallback", got[name]["decision"])
        for key, g in got.items():                  # and the engine gives each file back
            with self.subTest(container=key):
                name = key.split(" ", 1)[1]
                self.assertTrue(kv.verify(g["box"])["ok"])
                m, out, same_file = ks.unpack(g["box"], self.dir / ("back-" + key.replace(" ", "-")))
                self.assertIs(same_file, True)
                self.assertEqual(out.read_bytes(), (self.dir / name).read_bytes())


    def test_a_colour_profile_of_its_own_is_seen_in_the_bytes(self):
        import numpy as np
        from PIL import Image, ImageCms
        icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        im = Image.fromarray(np.random.default_rng(26).integers(0, 256, (24, 24, 3), dtype=np.uint8))
        tags = Image.Exif()
        tags[0x010F] = "a camera"
        expect = {}
        for ext, how in (("jpg", {}), ("png", {}), ("webp", {"lossless": True})):
            has, plain = self.dir / f"profile.{ext}", self.dir / f"plain.{ext}"
            im.save(has, icc_profile=icc, exif=tags, **how)
            im.save(plain, exif=tags, **how)
            for f, there in ((has, True), (plain, False)):
                with Image.open(f) as opened:      # Pillow reads the same answer
                    self.assertEqual(bool(opened.info.get("icc_profile")), there)
                expect[str(f)] = there
            cut = self.dir / f"cut.{ext}"
            cut.write_bytes(has.read_bytes()[:20])
            expect[str(cut)] = "any"
        still = self.dir / "still.gif"
        im.save(still)
        expect[str(still)] = False
        for name, data in (("words.txt", b"not a picture at all"), ("empty.bin", b""),
                           ("one.avif", b"\x00\x00\x00\x1cftypavif" + b"\x00" * 20),
                           ("short.jpg", b"\xff\xd8\xff"), ("odd.jpg", b"\xff\xd8\x00\x00\x00\x00"),
                           ("fill.jpg", b"\xff\xd8" + b"\xff" * 5000),
                           ("long.png", b"\x89PNG\r\n\x1a\n\xff\xff\xff\xffzzzz" + b"\x00" * 40)):
            f = self.dir / name
            f.write_bytes(data)
            expect[str(f)] = None
        got = in_app(self, r"""const fs=require("fs"),out={};
for(const f of input.files)out[f]=ownColourProfile(new Uint8Array(fs.readFileSync(f)));
return out;""", {"files": list(expect)})
        for f, there in expect.items():
            with self.subTest(file=Path(f).name):
                if there == "any":
                    self.assertIn(got[f], (True, False, None))
                else:
                    self.assertIs(got[f], there)

    def test_a_recorded_video_is_read_for_what_it_keeps(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("ffmpeg not available")
        picture = ["-f", "lavfi", "-i", "testsrc2=size=64x48:rate=10:duration=1"]
        tone = ["-f", "lavfi", "-i", "sine=frequency=440:duration=1"]

        def record(name, sound, piped=False):
            """A small WebM. Written into a pipe, ffmpeg cannot go back to note
            the length, which is how a browser's recorder writes too."""
            args = ["ffmpeg", "-y", "-v", "error"] + picture
            if sound:
                spread = "|".join(f"c{i}=c0" for i in range(sound))
                layout = {1: "mono", 2: "stereo", 6: "5.1"}[sound]
                args += tone + ["-filter_complex", f"[1:a]pan={layout}|{spread}[a]",
                                "-map", "0:v", "-map", "[a]", "-c:a", "libopus", "-mapping_family",
                                "1" if sound > 2 else "0"]
            args += ["-c:v", "libvpx", "-b:v", "200k", "-f", "webm"]
            out = self.dir / name
            if piped:
                out.write_bytes(subprocess.run(args + ["pipe:1"], capture_output=True, check=True).stdout)
            else:
                subprocess.run(args + [str(out)], capture_output=True, check=True)
            return out

        expect = {}
        for sound in (0, 1, 2, 6):
            expect[str(record(f"file{sound}.webm", sound))] = {"channels": sound, "length": True}
            expect[str(record(f"pipe{sound}.webm", sound, piped=True))] = {"channels": sound, "length": False}
        for f, want in expect.items():           # ffprobe reads the same from each file
            said = json.loads(subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,channels:format=duration",
                 "-of", "json", f], capture_output=True, text=True, check=True).stdout)
            sound = [x["channels"] for x in said["streams"] if x["codec_type"] == "audio"]
            self.assertEqual(sound[0] if sound else 0, want["channels"])
            self.assertEqual("duration" in said["format"], want["length"])
        whole = Path(next(iter(expect)).replace("file0", "file6")).read_bytes()
        other = self.dir / "not-webm.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error"] + picture + ["-c:v", "libx264", str(other)],
                       capture_output=True, check=True)
        expect[str(other)] = {"channels": None, "length": None}
        got = in_app(self, r"""const fs=require("fs"),out={files:{},cuts:0,turned:0};
for(const f of input.files)out.files[f]=webmFacts(new Uint8Array(fs.readFileSync(f)));
// a file cut anywhere in its headers, and one with any byte of them turned:
// an answer comes each time, and it never names more than is there
const whole=new Uint8Array(fs.readFileSync(input.whole));
const fine=x=>(x.channels===null||[0,1,6].includes(x.channels)||Number.isInteger(x.channels))&&
  [null,true,false].includes(x.length);
for(let cut=0;cut<Math.min(whole.length,700);cut++){
  const part=webmFacts(whole.subarray(0,cut));
  if(!fine(part)||(part.channels!==null&&![0,1,6].includes(part.channels)))throw new Error("cut at "+cut);
  out.cuts++;}
for(let at=0;at<Math.min(whole.length,700);at++){
  const copy=whole.slice();copy[at]^=0xFF;
  if(!fine(webmFacts(copy)))throw new Error("turned at "+at);
  out.turned++;}
// sizes that claim the whole world, and bytes that are not a file at all
const wild=new Uint8Array(4096).fill(0xFF);wild.set([0x1A,0x45,0xDF,0xA3]);
out.wild=webmFacts(wild);
out.empty=webmFacts(new Uint8Array(0));
return out;""", {"files": list(expect), "whole": str(self.dir / "file6.webm")})
        for f, want in expect.items():
            with self.subTest(file=Path(f).name):
                self.assertEqual(got["files"][f], want)
        self.assertEqual((got["cuts"], got["turned"]), (700, 700))
        self.assertEqual(got["wild"], {"channels": None, "length": None})
        self.assertEqual(got["empty"], {"channels": None, "length": None})
        self.assertGreater(len(whole), 700)

    def test_a_video_says_itself_whether_it_has_a_sound(self):
        # A browser and a phone say nothing of a sound they do not know, such
        # as AC-3, PCM or DTS. So the app asks the file, and makes no silent copy.
        if not shutil.which("ffmpeg"):
            self.skipTest("ffmpeg not available")
        picture = ["-f", "lavfi", "-i", "testsrc2=size=64x48:rate=10:duration=1"]
        tone = ["-f", "lavfi", "-i", "sine=frequency=440:duration=1"]
        x264, vp8 = ["-c:v", "libx264"], ["-c:v", "libvpx"]
        kinds = {
            "none.mp4": (picture, x264, False),
            "aac.mp4": (picture + tone, x264 + ["-c:a", "aac"], True),
            "ac3.mp4": (picture + tone, x264 + ["-c:a", "ac3"], True),
            "pieces.mp4": (picture + tone, x264 + ["-c:a", "aac", "-movflags", "frag_keyframe+empty_moov"], True),
            "pieces-none.mp4": (picture, x264 + ["-movflags", "frag_keyframe+empty_moov"], False),
            "front.mp4": (picture + tone, x264 + ["-c:a", "aac", "-movflags", "+faststart"], True),
            "pcm.mov": (picture + tone, x264 + ["-c:a", "pcm_s16le"], True),
            "none.mov": (picture, x264, False),
            "phone.3gp": (picture + tone, x264 + ["-c:a", "aac"], True),
            "sound.m4a": (tone, ["-c:a", "aac"], True),
            "opus.webm": (picture + tone, vp8 + ["-c:a", "libopus"], True),
            "none.webm": (picture, vp8, False),
            "ac3.mkv": (picture + tone, x264 + ["-c:a", "ac3"], True),
        }
        expect = {}
        for name, (source, how, sound) in kinds.items():
            subprocess.run(["ffmpeg", "-y", "-v", "error", *source, *how, str(self.dir / name)],
                           capture_output=True, check=True)
            expect[name] = sound
        whole = (self.dir / "aac.mp4").read_bytes()
        # The size of the box with the film itself, written with eight bytes, and as "up to the end".
        at = whole.index(b"mdat") - 4
        size = int.from_bytes(whole[at:at + 4], "big")
        rest = whole[at + size:]
        for name, data in {
                "long.mp4": whole[:at] + b"\0\0\0\1mdat" + (size + 8).to_bytes(8, "big") + whole[at + 8:],
                "end.mp4": whole[:at] + rest + b"\0\0\0\0mdat" + whole[at + 8:at + size]}.items():
            (self.dir / name).write_bytes(data)
            expect[name] = True
        for name, data in {"text.mp4": b"this is no film " * 99, "nothing.mp4": b"",
                           "boxes.mp4": (8).to_bytes(4, "big") + b"moov", "zeros.mp4": bytes(5000),
                           "deep.mp4": b"".join((80000 - i).to_bytes(4, "big") + b"moov" for i in range(0, 80000, 8))}.items():
            (self.dir / name).write_bytes(data)
            expect[name] = None
        got = in_app(self, r"""const fs=require("fs"),out={files:{},odd:0};
for(const f of input.names)out.files[f]=hasSoundTrack(new Uint8Array(fs.readFileSync(input.dir+"/"+f)));
// a file cut anywhere, and one with any byte of its list of tracks turned: an answer comes each time
const whole=new Uint8Array(fs.readFileSync(input.dir+"/front.mp4")),n=Math.min(whole.length,3000);
for(let at=0;at<n;at++){
  const copy=whole.slice();copy[at]^=0xFF;
  for(const said of[hasSoundTrack(whole.subarray(0,at)),hasSoundTrack(copy)])
    if(![true,false,null].includes(said))out.odd++;}
return out;""", {"names": list(expect), "dir": str(self.dir)})
        self.assertEqual(got["files"], expect)
        self.assertEqual(got["odd"], 0)

    def test_a_recorded_video_says_what_became_of_its_sound(self):
        cases = {
            "none": dict(soundTracks=0, soundChannels=None, facts={"channels": 0, "length": False}),
            "kept": dict(soundTracks=1, soundChannels=2, facts={"channels": 2, "length": False}),
            "mixed": dict(soundTracks=1, soundChannels=6, facts={"channels": 2, "length": False}),
            "to one": dict(soundTracks=1, soundChannels=2, facts={"channels": 1, "length": True}),
            "unread": dict(soundTracks=1, soundChannels=6, facts={"channels": None, "length": None}),
            "unknown": dict(soundTracks=1, soundChannels=None, facts={"channels": 2, "length": True}),
        }
        size = dict(width=640, height=360, originalWidth=1920, originalHeight=1080)
        got = in_app(self, r"""const out={};
for(const[name,v]of Object.entries(input.cases)){
  const list=recordedVideoReductions(Object.assign({},input.size,v));
  const m=Object.assign({},input.manifest,{reductions:list});
  let refused=null;try{checkManifest(m)}catch(e){refused=e.message}
  out[name]={list,refused};}
return out;""", {"cases": cases, "size": size,
                 "manifest": base_manifest(b"x" * 10, exact_reconstruction=False, quality_db=None)})
        sound = {name: [line for line in v["list"] if "sound" in line] for name, v in got.items()}
        for name, v in got.items():
            with self.subTest(case=name):
                self.assertIsNone(v["refused"])       # the app accepts what it writes
                self.assertEqual(len(sound[name]), 1)
                self.assertIn("640 x 360 pixels (the original is 1920 x 1080)", " ".join(v["list"]))
        self.assertIn("no sound track was found in the video", sound["none"][0])
        plain = "the sound is recorded again with a lossy codec"
        self.assertEqual(sound["kept"][0], plain)
        self.assertEqual(sound["unknown"][0], plain)
        self.assertEqual(sound["mixed"][0], plain + ", as 2 channels where the original has 6: the channels are mixed down")
        self.assertEqual(sound["to one"][0], plain + ", as 1 channel where the original has 2: the channels are mixed down")
        self.assertIn("could not read how many the recording keeps", sound["unread"][0])
        states_no_length = {name: any("does not state how long it is" in line for line in v["list"])
                            for name, v in got.items()}
        self.assertTrue(states_no_length["kept"])
        self.assertFalse(states_no_length["to one"])
        self.assertFalse(states_no_length["unread"])

    def test_what_went_wrong_is_said_when_a_run_of_files_ends(self):
        got = in_app(self, r"""return input.map(a=>addSummary(...a));""", [
            [3, [], [], False],
            [4, [], ["Could not hold two.kp26: this file is not laid out as a .kp26 container"], False],
            [1, ["moving.gif was kept exact: the picture is an animation"], [], False],
            [0, [], ["Duplicate skipped (same SHA-256): a.jpg", "SEAL BROKEN: b.kp26 refused (x)"], False],
            [2, ["a.png was kept exact: r1", "b.png was kept exact: r2"], [], True],
            [0, [], [], False],
        ])
        self.assertEqual(got[0], "3 item(s) sealed into your library ✓")
        self.assertEqual(got[1], "4 item(s) sealed into your library ✓ · Could not hold two.kp26: "
                                 "this file is not laid out as a .kp26 container")
        self.assertEqual(got[2], "1 item(s) sealed into your library ✓ · moving.gif was kept exact: "
                                 "the picture is an animation")
        self.assertEqual(got[3], "2 files were not added; the first: Duplicate skipped (same SHA-256): a.jpg")
        self.assertEqual(got[4], "2 item(s) sealed into your library ✓ · 2 files were kept exact; "
                                 "the first: a.png was kept exact: r1 · Cancelled: the files after that were not added")
        self.assertEqual(got[5], "")
        # and the screen code says it once, at the end, where nothing covers it
        screen = app_js()[app_js().index("/* ---------- UI ----------"):]
        run = screen[screen.index("async function addFiles("):screen.index("async function saveItem(")]
        self.assertEqual(run.count("toast("), 1)
        self.assertIn("addSummary(added,keptExact,notAdded,cancelled)", run)


OPEN_FILES = r'''
const fs=require("fs"),out={};
for(const f of input){
  try{const o=await openKp26(new Blob([fs.readFileSync(f)]));
    const v=viewOf({id:f,manifest:o.manifest,container:new Blob(["x"]),label:"my folder"});
    const files=[];
    for(const x of o.files){try{const r=await restorePayload(x);
        files.push({name:r.name,exact:r.exactVerified,sha:await sha256hex(r.data)})}
      catch(e){files.push({error:e.message})}}
    out[f]={ok:o.verification.ok,failures:o.verification.failures,files,
      view:{name:v.name,exact:v.exact,same:v.sameContent,recipe:v.recipe,bundle:v.bundle,orig:v.orig,pay:v.pay,refused:v.refused}};
  }catch(e){out[f]={error:e.message}}
}
return out;'''


class TestOpenAnyContainer(unittest.TestCase):
    """App 1.2.0: whatever the Python tool packed, the app gives back."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def open(self, *paths):
        got = in_app(self, OPEN_FILES, [str(p) for p in paths])
        return [got[str(p)] for p in paths]

    def test_every_plain_compressor_of_the_engine(self):
        src = self.dir / "page.txt"
        data = (ROOT / "README.md").read_bytes() * 3
        src.write_bytes(data)
        with tempfile.TemporaryDirectory() as tmp:
            ways = [c for c in ks.file_candidates(src, "exact", Path(tmp)) if c.get("data") is not None]
        self.assertGreaterEqual(len(ways), 6)
        good, lies = [], []
        for c in ways:
            m = dict(original_name="page.txt", original_bytes=len(data), original_sha256=ks.sha_bytes(data),
                     strategy=c["strategy"], payload_ext=c["ext"])
            box = {"payload." + c["ext"]: c["data"]}
            good.append(self.dir / (c["strategy"] + ".kp26"))
            seal(good[-1], base_manifest(c["data"], **m), box)
            # the seal holds, but the promise about the original does not
            lies.append(self.dir / (c["strategy"] + "-lie.kp26"))
            seal(lies[-1], base_manifest(c["data"], **{**m, "original_sha256": "0" * 64}), box)
            if c["strategy"] != "stored-raw":
                lies.append(self.dir / (c["strategy"] + "-small.kp26"))
                seal(lies[-1], base_manifest(c["data"], **{**m, "original_bytes": 1000}), box)
        for path, g in zip(good, self.open(*good)):
            with self.subTest(container=path.name):
                self.assertEqual(g["files"], [{"name": "page.txt", "exact": True, "sha": ks.sha_bytes(data)}])
                self.assertTrue(g["ok"] and g["view"]["exact"])
        for path, g in zip(lies, self.open(*lies)):
            with self.subTest(container=path.name):
                self.assertTrue(g["ok"])
                self.assertIn("expands beyond" if path.name.endswith("-small.kp26") else "do not match original SHA-256",
                              g["files"][0]["error"])

    def test_a_bundle_made_by_the_engine(self):
        folder = self.dir / "folder"
        (folder / "sub").mkdir(parents=True)
        want = {"a.txt": b"first file " * 500, "b.bin": random.Random(26).randbytes(3000), "empty.txt": b""}
        for n, d in want.items():
            (folder / n).write_bytes(d)
        (folder / "sub" / "a.txt").write_bytes(b"same name, other place " * 90)
        box = self.dir / "folder.kp26"
        ks.pack_bundle([folder], "exact", box)
        g = self.open(box)[0]
        self.assertTrue(g["ok"], g)
        back = sorted((f["name"], f["sha"]) for f in g["files"])
        self.assertEqual(back, sorted([(n, ks.sha_bytes(d)) for n, d in want.items()] +
                                      [("a.txt", ks.sha_bytes(b"same name, other place " * 90))]))
        self.assertTrue(all(f["exact"] for f in g["files"]))
        v = g["view"]
        self.assertEqual((v["bundle"], v["exact"], v["name"], v["refused"]), (True, True, "my folder", None))
        self.assertEqual(v["orig"], sum(map(len, want.values())) + 23 * 90)
        # one damaged file breaks the seal of the whole
        c = ks.Container(box)
        entries = {n: c.read(n) for n in c.names}
        name = next(n for n in entries if n.startswith("payloads/0"))
        entries[name] = entries[name][:-1] + bytes([entries[name][-1] ^ 1])
        broken = self.dir / "broken.kp26"
        ks.write_layout(broken, entries)
        g = self.open(broken)[0]
        self.assertFalse(g["ok"])
        self.assertIn("payload seal broken: " + name, g["failures"])

    def test_hostile_bundles_are_refused(self):
        q = b"one file of a bundle"
        item = {k: v for k, v in base_manifest(q).items() if k != "format"}
        item["payload"] = "payloads/0.bin"
        other = {**item, "payload": "payloads/1.bin"}
        cases = {"no list": {"items": None}, "an empty list": {"items": []}, "not objects": {"items": [1]},
                 "a name that is a path": {"items": [{**item, "original_name": "../x"}]},
                 "a name with markup is text": {"items": [{**item, "original_name": "a<b>.txt"}]},
                 "one payload twice": {"items": [item, item]},
                 "a payload that is a path": {"items": [{**item, "payload": "../0.bin"}]},
                 "a payload that is no text": {"items": [{**item, "payload": 7}]},
                 "a payload that is not there": {"items": [item, {**item, "payload": "payloads/9.bin"}]},
                 "a size that is no size": {"items": [item, {**other, "original_bytes": -1}]},
                 "a bundle in a bundle": {"items": [{**item, "format": "kp26shrink-bundle/2", "items": [item]}]}}
        paths = {}
        for name, m in cases.items():
            paths[name] = self.dir / (name.replace(" ", "-") + ".kp26")
            seal(paths[name], {"format": "kp26shrink-bundle/2", **m}, {"payloads/0.bin": q, "payloads/1.bin": q})
        for name, g in zip(paths, self.open(*paths.values())):
            with self.subTest(case=name):
                if name in ("a name with markup is text", "a bundle in a bundle"):
                    # text stays text, and the inner list is never looked at
                    self.assertEqual(len(g["files"]), 1, g)
                else:
                    self.assertRegex(g.get("error", ""), "^(manifest refused: |missing payload)", g)

    def test_what_an_older_engine_called_exact(self):
        """Up to 0.5.2 a picture that was written anew also said "exact". The
        app gives the new file, and does not call it the original."""
        q = b"fLaC stands here for a sound that was written anew"
        path = self.dir / "old.kp26"
        seal(path, base_manifest(q, original_name="voice.wav", original_bytes=9000, original_sha256="1" * 64,
                                 kind="audio", strategy="flac-lossless", payload_ext="flac"), {"payload.flac": q})
        g = self.open(path)[0]
        self.assertEqual(g["files"], [{"name": "voice.flac", "exact": False, "sha": ks.sha_bytes(q)}])
        self.assertEqual((g["view"]["exact"], g["view"]["same"]), (False, True))

    @unittest.skipUnless(shutil.which("openssl"), "openssl not available")
    def test_signature_with_the_right_and_the_wrong_key(self):
        src = self.dir / "note.txt"
        src.write_text("signed by the lab\n" * 40)
        box, plain = self.dir / "signed.kp26", self.dir / "plain.kp26"
        for b in (box, plain):
            ks.pack(src, "exact", b)
        kid = ks.keygen(self.dir / "a.key", self.dir / "a.pub")
        ks.keygen(self.dir / "b.key", self.dir / "b.pub")
        sig = ks.sign_container(box, self.dir / "a.key")
        c = ks.Container(box)
        entries = {n: c.read(n) for n in c.names}

        def variant(name, **changes):
            entries_now = {**entries, "signature.json": ks.canonical_json({**sig, **changes})}
            ks.write_layout(self.dir / name, entries_now)
            return self.dir / name
        flipped = ("0" if sig["signature_hex"][0] != "0" else "1") + sig["signature_hex"][1:]
        jobs = [(box, "a.pub"), (box, "b.pub"), (box, "note.txt"), (box, "a.key"), (plain, "a.pub"),
                (variant("flipped.kp26", signature_hex=flipped), "a.pub"),
                (variant("short.kp26", signature_hex="00"), "a.pub"),
                (variant("other.kp26", algorithm="none"), "a.pub")]
        got = in_app(self, r"""
const fs=require("fs"),out=[];
for(const[f,k]of input){
  const o=await openKp26(new Blob([fs.readFileSync(f)]));
  try{out.push(await checkSignature(o,new Uint8Array(fs.readFileSync(k))))}catch(e){out.push(e.message)}
}
return out;""", [[str(f), str(self.dir / k)] for f, k in jobs])
        self.assertEqual(got[0], {"good": True, "keyId": kid})
        self.assertFalse(got[1]["good"])
        self.assertIn("not a public key", got[2])
        self.assertIn("not a public key", got[3])
        self.assertIn("not signed", got[4])
        self.assertFalse(got[5]["good"])
        for said in got[6:]:
            self.assertIn("not one the app knows", said)

    def test_a_copy_finds_its_original_and_a_file_is_recognised(self):
        original, copy = b"the original file" * 50, b"a smaller copy"
        exact = base_manifest(original, original_name="photo.png", kind="image")
        small = base_manifest(copy, original_name="photo.png", kind="image", mode="smart",
                              original_bytes=len(original), original_sha256=ks.sha_bytes(original),
                              strategy="webp (browser)", payload_ext="webp", exact_reconstruction=False,
                              quality_db=35.0)
        bundle = {"format": "kp26shrink-bundle/2", "items": [
            {**base_manifest(b"another"), "payload": "payloads/0.bin"}, {**exact, "payload": "payloads/1.bin"}]}
        got = in_app(self, r"""
const V=(id,manifest)=>viewOf({id,manifest,container:new Blob(["x"])});
const small=V("small",input.small),exact=V("exact",input.exact),bundle=V("bundle",input.bundle);
const at=r=>r?[r.v.item.id,r.n]:null,all=[small,exact];
return{both:at(originalIn(small.sha,all,small)),alone:at(originalIn(small.sha,[small],small)),
  itself:at(originalIn(exact.sha,[exact],exact)),inBundle:at(originalIn(small.sha,[small,bundle],small)),
  original:whatIsThisFile(input.shaO,all).map(f=>[f.v.item.id,f.as]),
  copy:whatIsThisFile(input.shaC,all).map(f=>[f.v.item.id,f.as]),
  unknown:whatIsThisFile("f".repeat(64),all).length};""",
                     {"small": small, "exact": exact, "bundle": bundle,
                      "shaO": ks.sha_bytes(original), "shaC": ks.sha_bytes(copy)})
        self.assertEqual(got["both"], ["exact", 0])
        self.assertIsNone(got["alone"])
        self.assertIsNone(got["itself"])
        self.assertEqual(got["inBundle"], ["bundle", 1])
        self.assertEqual(got["original"], [["small", "original"], ["exact", "original"]])
        self.assertEqual(got["copy"], [["small", "copy"]])
        self.assertEqual(got["unknown"], 0)


class TestAppLimits(unittest.TestCase):
    """Sizes and promises a container declares are checked, not believed."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def test_a_payload_cannot_outgrow_its_declared_size(self):
        bomb = gzip.compress(bytes(64 * 1024 * 1024), 9, mtime=0)
        seal(self.dir / "bomb.kp26", base_manifest(
            bomb, original_bytes=10, original_sha256=ks.sha_bytes(b"0123456789"),
            strategy="gzip (browser)", payload_ext="gz"), {"payload.gz": bomb})
        whole = b"the quick brown fox " * 400
        cut = gzip.compress(whole, 9, mtime=0)[:-40]
        seal(self.dir / "cut.kp26", base_manifest(
            cut, original_bytes=len(whole), original_sha256=ks.sha_bytes(whole),
            strategy="gzip (browser)", payload_ext="gz"), {"payload.gz": cut})
        honest = gzip.compress(whole, 9, mtime=0)
        seal(self.dir / "honest.kp26", base_manifest(
            honest, original_bytes=len(whole), original_sha256=ks.sha_bytes(whole),
            strategy="gzip (browser)", payload_ext="gz"), {"payload.gz": honest})
        lie = b"not what was promised"
        seal(self.dir / "lie.kp26", base_manifest(lie, original_sha256=ks.sha_bytes(b"something else")),
             {"payload.bin": lie})
        files = [str(self.dir / n) for n in ("bomb.kp26", "cut.kp26", "honest.kp26", "lie.kp26")]
        got = in_app(self, "const t0=Date.now();" + OPEN_ALL.replace("return out;", "out.ms=Date.now()-t0;return out;"),
                     {"files": files, "restore": True})
        bomb_r, cut_r, honest_r, lie_r = (got[f] for f in files)
        self.assertTrue(bomb_r["ok"], "the seal of the bomb is good; its size claim is not")
        self.assertIn("expands beyond its declared size", bomb_r["restoreError"])
        self.assertNotIn("restored", bomb_r)
        self.assertNotIn("restored", cut_r)
        self.assertEqual(cut_r["restoreError"], "the compressed data is damaged or cut short")
        import base64
        self.assertEqual(base64.b64decode(honest_r["restored"]), whole)
        self.assertTrue(honest_r["exact"])
        self.assertIn("do not match original SHA-256", lie_r["restoreError"])
        self.assertNotIn("restored", lie_r)
        self.assertLess(got["ms"], 20000, "refusing must not mean unpacking everything first")

    def test_a_zip_entry_cannot_outgrow_what_its_header_declares(self):
        # A deflated entry whose header says 20 bytes but which would inflate
        # to megabytes; and the plain structural tricks.
        import struct, zlib
        data = bytes(8 * 1024 * 1024)
        comp = zlib.compressobj(9, zlib.DEFLATED, -15)
        raw = comp.compress(data) + comp.flush()

        def entry(name, body, method, declared):
            n = name.encode()
            crc = zlib.crc32(data if method == 8 else body)
            local = struct.pack("<IHHHHHIIIHH", 0x04034b50, 20, 0, method, 0, 0, crc, len(body), declared, len(n), 0) + n + body
            central = struct.pack("<IHHHHHHIIIHHHHHII", 0x02014b50, 20, 20, 0, method, 0, 0, crc, len(body), declared,
                                  len(n), 0, 0, 0, 0, 0, 0) + n
            return local, central

        def archive(entries):
            blob, central = b"", b""
            for name, body, method, declared in entries:
                local, cen = entry(name, body, method, declared)
                cen = cen[:42] + struct.pack("<I", len(blob)) + cen[46:]
                blob += local
                central += cen
            end = struct.pack("<IHHHHIIH", 0x06054b50, 0, 0, len(entries), len(entries), len(central), len(blob), 0)
            return blob + central + end
        cases = {
            "lying-size": archive([("manifest.json", raw, 8, 20)]),
            "dotdot-name": archive([("../manifest.json", b"{}", 0, 2)]),
            "absolute-name": archive([("/manifest.json", b"{}", 0, 2)]),
            "backslash-name": archive([("a\\manifest.json", b"{}", 0, 2)]),
            "same-name-twice": archive([("manifest.json", b"{}", 0, 2), ("manifest.json", b"[]", 0, 2)]),
            "cut-off": archive([("manifest.json", b"{}" * 50, 0, 100)])[:60],
            "empty": b"",
            "not-a-zip": b"hello, this is not a container at all" * 4,
        }
        files = []
        for name, blob in cases.items():
            (self.dir / (name + ".kp26")).write_bytes(blob)
            files.append(str(self.dir / (name + ".kp26")))
        got = in_app(self, OPEN_ALL, {"files": files})
        for name, f in zip(cases, files):
            with self.subTest(case=name):
                self.assertFalse(got[f]["opened"], got[f])
        # Since app 1.1.2 no entry of a container may be compressed inside the
        # ZIP at all (docs/CONTAINER_SPEC.md, "Layout"), so the entry that lies
        # about its size is refused before a single byte of it is inflated.
        self.assertIn("is compressed; entries are stored as they are", got[files[0]]["error"])


class TestAppUpdates(unittest.TestCase):
    """The person decides when the app changes; a new version is used only
    if every file matches the release list."""

    NAMES = None

    @classmethod
    def setUpClass(cls):
        cls.listing = json.loads((WEB / "version.json").read_text(encoding="utf-8"))
        cls.NAMES = list(cls.listing["files"]) + ["version.json", "sw.js"]

    def later_site(self, folder, version="9.9.9", change=None):
        """A copy of the website as a later release: one file differs and the
        list is rebuilt for it. `change` then spoils something."""
        site = Path(folder)
        for name in self.NAMES:
            shutil.copyfile(WEB / name, site / name)
        with open(site / "app.css", "ab") as f:
            f.write(b"\n/* a later release */\n")
        files = {n: hashlib.sha256((site / n).read_bytes()).hexdigest() for n in self.listing["files"]}
        digest = hashlib.sha256("".join(f"{n} {files[n]}\n" for n in sorted(files)).encode()).hexdigest()
        listing = dict(self.listing, app_version=version, version=f"{version}+{digest[:12]}",
                       digest=digest, files=files, notes=["A later release."])
        if change:
            change(site, listing)
        (site / "version.json").write_text(json.dumps(listing, indent=2), encoding="utf-8")
        return listing

    def test_release_list_rules(self):
        good = self.listing

        def changed(**kw):
            m = json.loads(json.dumps(good))
            m.update(kw)
            return m

        def files(**kw):
            m = json.loads(json.dumps(good))
            m["files"].update(kw)
            return m
        no_index = json.loads(json.dumps(good))
        del no_index["files"]["index.html"]
        many = json.loads(json.dumps(good))
        many["files"].update({f"f{i}.js": "0" * 64 for i in range(70)})
        cases = {
            "the real list": good,
            "wrong fingerprint": changed(digest="0" * 64),
            "file changed, fingerprint not": files(**{"app.js": "0" * 64}),
            "file outside the app": files(**{"../evil.js": "0" * 64}),
            "file in a folder": files(**{"js/evil.js": "0" * 64}),
            "file on another site": files(**{"https://evil.example/x.js": "0" * 64}),
            "hash is not a hash": files(**{"app.js": "xyz"}),
            "no index.html": no_index,
            "too many files": many,
            "version with spaces": changed(version="1.1.1 <b>"),
            "version missing": changed(version=None),
            "files is a list": changed(files=["index.html"]),
            "not an object": [1, 2], "null": None, "text": "version",
        }
        got = in_app(self, "const out={};for(const k of Object.keys(input))out[k]=await updates.trusted(input[k]);return out;",
                     cases, updates=True)
        self.assertEqual({k for k, v in got.items() if v}, {"the real list"}, got)

    # A copy of some version that an interrupted switch left on the device.
    LEFTOVER = "kp26-shrink-v-0.0.1+leftover"

    APPLY = r'''
// The page already has the released version saved, as the worker leaves it.
const names=input.names,real=input.real,cur=real.version;
loadSite(input.web,names);
const c=await caches.open("kp26-shrink-v-"+cur);
for(const n of Object.keys(real.files))await c.put(n,new Response(site[n]));
await c.put("./",new Response(site["index.html"]));
await c.put("version.json",new Response(JSON.stringify(real)));
await(await caches.open("kp26-shrink-meta")).put("current",new Response(cur));
Object.defineProperty(globalThis,"navigator",{value:{serviceWorker:{controller:{}}},configurable:true});
globalThis.location={protocol:"https:"};
const out={};
out.same=(await updates.check()).state;
online=false;out.offline=(await updates.check()).state;online=true;
loadSite(input.later,names);
const found=await updates.check();
out.found=found.state;out.foundVersion=found.manifest&&found.manifest.version;
// A copy that an earlier switch left behind when it was interrupted.
await(await caches.open(input.leftover)).put("index.html",new Response("old"));
out.beforeApply=await cachesNow();
asked.length=0;
out.apply=found.manifest?await updates.apply(found.manifest):null;
out.asked=asked.slice();
out.after=await cachesNow();
out.afterCheck=(await updates.check()).state;
return out;'''

    def test_update_is_offered_then_checked_file_by_file(self):
        with tempfile.TemporaryDirectory() as td:
            later = self.later_site(td)
            got = in_app(self, self.APPLY, {"web": str(WEB), "later": td, "names": self.NAMES,
                                            "real": self.listing, "leftover": self.LEFTOVER},
                         updates=True)
        cur, new = self.listing["version"], later["version"]
        self.assertEqual((got["same"], got["offline"], got["found"], got["foundVersion"]),
                         ("none", "offline", "available", new))
        # finding a new version changes nothing
        self.assertEqual(got["beforeApply"], {"caches": {"kp26-shrink-v-" + cur: SAVED, "kp26-shrink-meta": 1,
                                                         self.LEFTOVER: 1}, "current": cur})
        self.assertEqual(got["apply"], {"ok": True})
        # every file was fetched fresh, and only files of the list
        self.assertEqual(sorted(a.split("?")[0] for a in got["asked"]), sorted(later["files"]))
        self.assertTrue(all("?fresh=" in a for a in got["asked"]))
        # the new version is the only one left: the old one is gone, and so
        # is the copy that an interrupted switch had left behind
        self.assertEqual(got["after"], {"caches": {"kp26-shrink-v-" + new: SAVED, "kp26-shrink-meta": 1},
                                        "current": new})
        self.assertEqual(got["afterCheck"], "none")

    def test_update_with_a_changed_file_or_a_damaged_list_changes_nothing(self):
        def spoil_file(site, listing):
            with open(site / "app.js", "ab") as f:
                f.write(b"\n// changed after the list was written\n")

        def spoil_list(site, listing):
            listing["files"]["app.js"] = "0" * 64

        def missing_file(site, listing):
            (site / "icon-512.png").unlink()
        cur = self.listing["version"]
        # "nothing" is meant strictly: an update that is refused does not even
        # clear away a leftover copy.
        untouched = {"caches": {"kp26-shrink-v-" + cur: SAVED, "kp26-shrink-meta": 1, self.LEFTOVER: 1},
                     "current": cur}
        for change, found, why in ((spoil_file, "available", "a file did not match its SHA-256: app.js"),
                                   (missing_file, "available", "a file could not be downloaded: icon-512.png"),
                                   (spoil_list, "refused", None)):
            with self.subTest(change=change.__name__), tempfile.TemporaryDirectory() as td:
                self.later_site(td, change=change)
                names = [n for n in self.NAMES if (Path(td) / n).exists()]
                got = in_app(self, self.APPLY.replace("loadSite(input.later,names)", "loadSite(input.later,input.laterNames)"),
                             {"web": str(WEB), "later": td, "names": self.NAMES, "laterNames": names,
                              "real": self.listing, "leftover": self.LEFTOVER}, updates=True)
                self.assertEqual(got["found"], found)
                if why:
                    self.assertEqual(got["apply"], {"ok": False, "why": why})
                else:
                    self.assertIsNone(got["apply"])
                self.assertEqual(got["after"], untouched)

    WORKER = r'''"use strict";
const input=JSON.parse(require("fs").readFileSync(process.argv[2],"utf8"));
const handlers={},made={skipped:0,claimed:0,navigated:0};
globalThis.self=globalThis;
self.addEventListener=(type,fn)=>{handlers[type]=fn};
self.skipWaiting=async()=>{made.skipped++};
// An open page whose reload never finishes: what a page does while the worker
// that must answer it is still starting.
const page={url:BASE,navigate(){made.navigated++;return new Promise(()=>{})}};
self.clients={claim:async()=>{made.claimed++},matchAll:async()=>[page]};
globalThis.location=new URL(BASE+"sw.js");
require("vm").runInThisContext(require("fs").readFileSync(input.worker,"utf8"),{filename:"sw.js"});
const fire=(type)=>{let p=Promise.resolve();handlers[type]({waitUntil(x){p=x}});return p};
const print=(buf)=>require("crypto").createHash("sha256").update(buf).digest("hex");
const within=(p,ms)=>Promise.race([p.then(()=>"done",e=>"failed: "+e.message),new Promise(r=>setTimeout(()=>r("still waiting"),ms))]);
const ask=async(url,init)=>{let answer=null;const before=asked.length;
  handlers.fetch({request:new Request(url,init),respondWith(p){answer=p}});
  if(answer===null)return{handled:false};
  const r=await answer;return{handled:true,status:r.status,bytes:print(Buffer.from(await r.arrayBuffer())),network:asked.slice(before)}};
(async()=>{const result=await(async()=>{%s})();
  process.stdout.write(JSON.stringify(result)+"\n",()=>process.exit(0))})().catch(e=>{console.error(e);process.exit(1)});
'''

    def in_worker(self, body, data):
        script = self.WORKER.replace('"use strict";', '"use strict";' + FAKE_SITE, 1)
        data = dict(data, worker=str(APP / "sw.js"))
        return run_node(self, script % body, data)

    def test_worker_saves_a_version_only_if_every_file_matches(self):
        body = r'''
loadSite(input.site,input.names);
const out={install:await within(fire("install"),5000),asked:asked.slice(),state:await cachesNow(),made:{...made}};
return out;'''
        got = self.in_worker(body, {"site": str(WEB), "names": self.NAMES})
        cur = self.listing["version"]
        self.assertEqual(got["install"], "done")
        self.assertEqual(got["state"], {"caches": {"kp26-shrink-v-" + cur: SAVED, "kp26-shrink-meta": 1}, "current": cur})
        self.assertTrue(all("?fresh=" in a for a in got["asked"]), got["asked"])
        self.assertEqual(sorted(a.split("?")[0] for a in got["asked"]), sorted(list(self.listing["files"]) + ["version.json"]))

        def spoil_file(site, listing):
            with open(site / "app.js", "ab") as f:
                f.write(b"\n// changed after the list was written\n")

        def spoil_list(site, listing):
            listing["digest"] = "0" * 64

        def outside(site, listing):
            listing["files"]["../evil.js"] = "0" * 64
        for change in (spoil_file, spoil_list, outside):
            with self.subTest(change=change.__name__), tempfile.TemporaryDirectory() as td:
                self.later_site(td, change=change)
                got = self.in_worker(body, {"site": td, "names": self.NAMES})
                self.assertTrue(got["install"].startswith("failed: "), got["install"])
                self.assertIsNone(got["state"]["current"], "nothing becomes the current version")
                self.assertEqual(got["made"]["skipped"], 0)

    def test_worker_takes_over_from_the_old_one_without_waiting_for_itself(self):
        # The worker of v1.1.0 kept everything in one cache and never looked
        # for a newer page. The new worker reloads a page still open under it,
        # once. That reload must not be waited for inside the start-up, or
        # the worker and the page wait for each other for ever.
        body = r'''
loadSite(input.site,input.names);
if(input.legacy)await(await caches.open("kp26-shrink-os-v1")).put("./",new Response("the old page"));
await(await caches.open("kp26-shrink-v-next-9.9.9")).put("x",new Response("a download in progress"));
await(await caches.open("kp26-shrink-v-0.0.1")).put("x",new Response("an older version"));
await(await caches.open("someone-elses-cache")).put("x",new Response("not ours"));
const out={install:await within(fire("install"),5000)};
out.activate=await within(fire("activate"),3000);
await new Promise(r=>setTimeout(r,50));
out.made={...made};out.state=await cachesNow();
return out;'''
        cur = self.listing["version"]
        kept = {"kp26-shrink-v-" + cur: SAVED, "kp26-shrink-meta": 1, "kp26-shrink-v-next-9.9.9": 1,
                "someone-elses-cache": 1}
        got = self.in_worker(body, {"site": str(WEB), "names": self.NAMES, "legacy": True})
        self.assertEqual((got["install"], got["activate"]), ("done", "done"))
        self.assertEqual(got["made"], {"skipped": 1, "claimed": 1, "navigated": 1})
        self.assertEqual(got["state"], {"caches": kept, "current": cur})
        got = self.in_worker(body, {"site": str(WEB), "names": self.NAMES, "legacy": False})
        self.assertEqual((got["install"], got["activate"]), ("done", "done"))
        self.assertEqual(got["made"], {"skipped": 1, "claimed": 1, "navigated": 0},
                         "with no old cache there is no reload")
        self.assertEqual(got["state"], {"caches": kept, "current": cur})

    def test_worker_serves_the_saved_version_and_nothing_changes_it_but_update(self):
        with tempfile.TemporaryDirectory() as td:
            self.later_site(td)
            body = r'''
loadSite(input.site,input.names);
await fire("install");await fire("activate");
const saved=print(site["app.css"]);
// the website moves on to a later release
loadSite(input.later,input.names);
const out={saved,later:print(site["app.css"])};
out.page=await ask(BASE);out.pageQuery=await ask(BASE+"?source=pwa");
out.css=await ask(BASE+"app.css");
out.fresh=await ask(BASE+"app.css?fresh=1");
out.other=await ask(BASE+"KP26_Shrink_Report.pdf");
out.post=await ask(BASE+"app.css",{method:"POST",body:"x"});
out.elsewhere=await ask("https://other.example/app.css");
// a second start of the worker (say, a new sw.js) with a version already saved fetches nothing
asked.length=0;await fire("install");out.reinstallAsked=asked.slice();
out.state=await cachesNow();
return out;'''
            got = self.in_worker(body, {"site": str(WEB), "later": td, "names": self.NAMES})
        self.assertNotEqual(got["saved"], got["later"])
        self.assertEqual((got["css"]["handled"], got["css"]["bytes"], got["css"]["network"]), (True, got["saved"], []))
        self.assertEqual((got["page"]["network"], got["pageQuery"]["network"]), ([], []))
        self.assertEqual(got["page"]["bytes"], got["pageQuery"]["bytes"])
        self.assertEqual((got["fresh"]["bytes"], got["fresh"]["network"]), (got["later"], ["app.css?fresh=1"]))
        self.assertEqual((got["other"]["status"], got["other"]["network"]), (404, ["KP26_Shrink_Report.pdf"]))
        self.assertFalse(got["post"]["handled"])
        self.assertFalse(got["elsewhere"]["handled"])
        self.assertEqual(got["reinstallAsked"], [])
        self.assertEqual(got["state"]["current"], self.listing["version"])


if __name__ == "__main__":
    unittest.main()

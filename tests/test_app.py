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

What a browser alone can show (the page under its content security policy,
the screen, the move from one version to the next on a real device) is
checked by hand with Playwright before a release; see CHANGELOG.md.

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


def app_js():
    return (APP / "app.js").read_text(encoding="utf-8")


def app_logic():
    """Everything in app/app.js above the screen code."""
    js = app_js()
    return js[:js.index("/* ---------- UI ----------")]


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
        self.assertEqual([s["attrs"].get("src") for s in code], ["app.js"])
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
            self.assertIn("kp26shrink.py", got[str(td / "bundle.kp26")]["error"])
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
        if "restored" in noise:
            self.assertEqual(base64.b64decode(noise["restored"]), raw)
            self.assertTrue(noise["exact"])
        else:
            self.assertIn("kp26shrink.py unpack", noise["restoreError"])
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
        # A deflated entry whose header says 20 bytes but which inflates to
        # megabytes; and the plain structural tricks.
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
        self.assertIn("expands beyond its declared size", got[files[0]]["error"])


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
        self.assertEqual(got["beforeApply"], {"caches": {"kp26-shrink-v-" + cur: 11, "kp26-shrink-meta": 1,
                                                         self.LEFTOVER: 1}, "current": cur})
        self.assertEqual(got["apply"], {"ok": True})
        # every file was fetched fresh, and only files of the list
        self.assertEqual(sorted(a.split("?")[0] for a in got["asked"]), sorted(later["files"]))
        self.assertTrue(all("?fresh=" in a for a in got["asked"]))
        # the new version is the only one left: the old one is gone, and so
        # is the copy that an interrupted switch had left behind
        self.assertEqual(got["after"], {"caches": {"kp26-shrink-v-" + new: 11, "kp26-shrink-meta": 1},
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
        untouched = {"caches": {"kp26-shrink-v-" + cur: 11, "kp26-shrink-meta": 1, self.LEFTOVER: 1},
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
        self.assertEqual(got["state"], {"caches": {"kp26-shrink-v-" + cur: 11, "kp26-shrink-meta": 1}, "current": cur})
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
        kept = {"kp26-shrink-v-" + cur: 11, "kp26-shrink-meta": 1, "kp26-shrink-v-next-9.9.9": 1,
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

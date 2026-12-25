#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""Build the app's release list and copy the app to where it is served.

app/ is the one place where the app is edited. This tool

  1. writes app/version.json: the app version, the build date, a short list
     of what is new, and the SHA-256 of every file of the app. The app and
     its service worker save a file on a device only if it matches this list;
  2. copies the app to docs/ (the website, served by GitHub Pages) and to the
     Android assets folder (packed into the APK).

Usage, from the repository root:

  python3 tools/build_app.py           build the list and copy the files
  python3 tools/build_app.py --check   change nothing; exit 1 if the list or
                                       a copy is out of date (run by the tests)

The "notes" in app/version.json are written by hand, in plain words: they are
what a person reads before pressing Update. The tool keeps them as they are.
Standard library only.
"""
import argparse, datetime, hashlib, json, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
WEB = ROOT / "docs"
ANDROID = ROOT / "android" / "app" / "src" / "main" / "assets"

# Every file of the app, in the order a person would list them.
APP_FILES = ["index.html", "app.js", "unpack.js", "brotli-words.js", "app.css",
             "manifest.webmanifest",
             "icon.svg", "icon-192.png", "icon-512.png",
             "icon-maskable-512.png", "apple-touch-icon.png"]
# Served next to the app, but not part of a version: the worker itself, and the list.
WEB_ONLY = ["sw.js", "version.json"]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def app_version():
    found = re.search(r'^const APP_VERSION="([0-9]+\.[0-9]+\.[0-9]+)";$',
                      (APP / "app.js").read_text(encoding="utf-8"), re.M)
    if not found:
        sys.exit("build_app: app/app.js has no line  const APP_VERSION=\"x.y.z\";")
    return found.group(1)


def release_list():
    """The list as it should be now. 'notes' and, if nothing changed, the
    build date are taken from the list that is already there."""
    files = {name: sha256(APP / name) for name in APP_FILES}
    # The text that is fingerprinted: every file name with its SHA-256, in order.
    text = "".join(f"{name} {files[name]}\n" for name in sorted(files))
    digest = hashlib.sha256(text.encode()).hexdigest()
    version = app_version()
    old = {}
    if (APP / "version.json").exists():
        old = json.loads((APP / "version.json").read_text(encoding="utf-8"))
    same = old.get("digest") == digest and old.get("app_version") == version
    built = old.get("built") if same and old.get("built") else \
        datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    return {
        "app": "KP26 Shrink OS",
        "licence": "AGPL-3.0-only",
        "app_version": version,
        "version": f"{version}+{digest[:12]}",
        "built": built,
        "notes": old.get("notes", []),
        "digest": digest,
        "files": files,
    }


def as_text(listing):
    return json.dumps(listing, indent=2, ensure_ascii=False) + "\n"


def problems():
    """Everything that is out of date, as plain sentences."""
    found = []
    missing = [name for name in APP_FILES + ["sw.js"] if not (APP / name).exists()]
    if missing:
        return [f"app/{name} is missing" for name in missing]
    want = as_text(release_list())
    have = (APP / "version.json").read_text(encoding="utf-8") \
        if (APP / "version.json").exists() else ""
    if have != want:
        found.append("app/version.json does not match the files in app/")
    for folder, names in ((WEB, APP_FILES + WEB_ONLY), (ANDROID, APP_FILES)):
        for name in names:
            src, dst = APP / name, folder / name
            if not src.exists():
                continue
            if not dst.exists() or dst.read_bytes() != src.read_bytes():
                found.append(f"{dst.relative_to(ROOT)} is not the same as app/{name}")
    page = (APP / "index.html").read_text(encoding="utf-8")
    for name in ("app.js", "unpack.js", "brotli-words.js", "app.css", "manifest.webmanifest", "icon.svg",
                 "icon-192.png", "apple-touch-icon.png"):
        if f'"{name}"' not in page:
            found.append(f"app/index.html does not use {name}")
    manifest = json.loads((APP / "manifest.webmanifest").read_text(encoding="utf-8"))
    for icon in manifest.get("icons", []):
        if icon.get("src") not in APP_FILES:
            found.append(f"manifest.webmanifest names {icon.get('src')}, which is not an app file")
    return found


def build():
    (APP / "version.json").write_text(as_text(release_list()), encoding="utf-8")
    for folder, names in ((WEB, APP_FILES + WEB_ONLY), (ANDROID, APP_FILES)):
        folder.mkdir(parents=True, exist_ok=True)
        for name in names:
            shutil.copyfile(APP / name, folder / name)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true",
                    help="change nothing; exit 1 if anything is out of date")
    a = ap.parse_args()
    if not a.check:
        build()
    found = problems()
    for line in found:
        print("OUT OF DATE:", line)
    if found:
        sys.exit("Run  python3 tools/build_app.py  and commit the result."
                 if a.check else "build_app: could not bring everything up to date")
    listing = json.loads((APP / "version.json").read_text(encoding="utf-8"))
    print(f"app {listing['version']} ({listing['built']}): {len(listing['files'])} files, "
          f"list, website copy and Android copy agree")


if __name__ == "__main__":
    main()

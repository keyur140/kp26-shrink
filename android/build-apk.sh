#!/usr/bin/env bash
# KP26 Shrink OS APK build (no Gradle): aapt2 + javac + d8 + zipalign + apksigner
# Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab. ORCID 0009-0008-5261-043X
# SPDX-License-Identifier: AGPL-3.0-only
set -euo pipefail
cd "$(dirname "$0")"
SDK="${ANDROID_SDK:-$HOME/android-sdk}"
BT="$SDK/build-tools/34.0.0"
JAR="$SDK/platforms/android-34/android.jar"
# The app's files are put into app/src/main/assets by tools/build_app.py, which
# also writes the release list. Stop here if that copy is not the app as it is
# in ../app, so an APK can never carry an older or half-copied app.
python3 ../tools/build_app.py --check
# The version shown on the phone is the app's own version, read from the app.
VERSION_NAME="$(sed -n 's/^const APP_VERSION="\([0-9][0-9.]*\)";$/\1/p' ../app/app.js)"
VERSION_CODE=14   # one higher for every APK that is given out
[ -n "$VERSION_NAME" ] || { echo "ERROR: no APP_VERSION line in ../app/app.js" >&2; exit 1; }
echo "Building KP26 Shrink OS $VERSION_NAME (version code $VERSION_CODE)"
mkdir -p build/classes build/dex
"$BT/aapt2" compile --dir app/src/main/res -o build/res.zip
"$BT/aapt2" link -o build/base.apk -I "$JAR" \
  --manifest app/src/main/AndroidManifest.xml -A app/src/main/assets \
  -R build/res.zip --auto-add-overlay \
  --min-sdk-version 26 --target-sdk-version 34 --version-code "$VERSION_CODE" \
  --version-name "$VERSION_NAME"
javac -source 17 -target 17 -cp "$JAR" -d build/classes \
  app/src/main/java/lab/kp26/shrink/MainActivity.java \
  app/src/main/java/lab/kp26/shrink/VideoTranscoder.java
"$BT/d8" --lib "$JAR" --min-api 26 --output build/dex \
  build/classes/lab/kp26/shrink/*.class
cd build && zip -q base.apk -j dex/classes.dex && cd ..
"$BT/zipalign" -f 4 build/base.apk build/aligned.apk
# Signing credentials come from the environment only -- never hardcode them.
#   export KP26_KEYSTORE_PASSWORD='...'   # required
#   export KP26_KEY_PASSWORD='...'        # optional; defaults to keystore password
#   export KP26_KEY_ALIAS='kp26'          # optional
#   export KP26_KEYSTORE='kp26.keystore'  # optional path
KEYSTORE="${KP26_KEYSTORE:-kp26.keystore}"
KEY_ALIAS="${KP26_KEY_ALIAS:-kp26}"
if [ -z "${KP26_KEYSTORE_PASSWORD:-}" ]; then
  echo "ERROR: KP26_KEYSTORE_PASSWORD is not set." >&2
  echo "Set it in your shell environment (never commit it), e.g.:" >&2
  echo "  export KP26_KEYSTORE_PASSWORD='<your keystore password>'" >&2
  echo "Optionally also set KP26_KEY_PASSWORD, KP26_KEY_ALIAS, KP26_KEYSTORE." >&2
  exit 1
fi
KEY_PASSWORD="${KP26_KEY_PASSWORD:-$KP26_KEYSTORE_PASSWORD}"
if [ ! -f "$KEYSTORE" ]; then
  keytool -genkeypair -keystore "$KEYSTORE" -alias "$KEY_ALIAS" -keyalg RSA \
    -keysize 2048 -validity 10000 \
    -storepass "$KP26_KEYSTORE_PASSWORD" -keypass "$KEY_PASSWORD" \
    -dname "CN=Keyur Shaileshkumar Patel, O=KP26 Research Lab"
fi
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-key-alias "$KEY_ALIAS" \
  --ks-pass "pass:$KP26_KEYSTORE_PASSWORD" \
  --key-pass "pass:$KEY_PASSWORD" \
  --out KP26-Shrink-OS.apk build/aligned.apk
"$BT/apksigner" verify KP26-Shrink-OS.apk
sha256sum KP26-Shrink-OS.apk

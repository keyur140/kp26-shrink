#!/usr/bin/env bash
# For tests only: builds the small app that shares pictures (see AndroidManifest.xml here).
# Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab. ORCID 0009-0008-5261-043X
# SPDX-License-Identifier: AGPL-3.0-only
set -euo pipefail
cd "$(dirname "$0")"
SDK="${ANDROID_SDK:-$HOME/android-sdk}"; BT="$SDK/build-tools/34.0.0"; JAR="$SDK/platforms/android-34/android.jar"
OUT="$(mktemp -d)"
"$BT/aapt2" link -o "$OUT/base.apk" -I "$JAR" --manifest AndroidManifest.xml --version-code 1 --version-name test
javac -source 17 -target 17 -cp "$JAR" -d "$OUT" Share.java
"$BT/d8" --lib "$JAR" --min-api 26 --output "$OUT" "$OUT"/lab/kp26/testshare/*.class
(cd "$OUT" && zip -q base.apk classes.dex)
"$BT/zipalign" -f 4 "$OUT/base.apk" "$OUT/aligned.apk"
"$BT/apksigner" sign --ks "$KP26_KEYSTORE" --ks-pass "pass:$KP26_KEYSTORE_PASSWORD" --out share.apk "$OUT/aligned.apk"

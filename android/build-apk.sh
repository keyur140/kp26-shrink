#!/usr/bin/env bash
# KP26 Shrink OS APK build (no Gradle): aapt2 + javac + d8 + zipalign + apksigner
# Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab. ORCID 0009-0008-5261-043X
# SPDX-License-Identifier: AGPL-3.0-only
set -euo pipefail
cd "$(dirname "$0")"
SDK="${ANDROID_SDK:-$HOME/android-sdk}"
BT="$SDK/build-tools/34.0.0"
JAR="$SDK/platforms/android-34/android.jar"
cp ../app/index.html app/src/main/assets/index.html
mkdir -p build/classes build/dex
"$BT/aapt2" compile --dir app/src/main/res -o build/res.zip
"$BT/aapt2" link -o build/base.apk -I "$JAR" \
  --manifest app/src/main/AndroidManifest.xml -A app/src/main/assets \
  -R build/res.zip --auto-add-overlay \
  --min-sdk-version 26 --target-sdk-version 34 --version-code 12 \
  --version-name 1.1.0
javac -source 17 -target 17 -cp "$JAR" -d build/classes \
  app/src/main/java/lab/kp26/shrink/MainActivity.java \
  app/src/main/java/lab/kp26/shrink/VideoTranscoder.java
"$BT/d8" --lib "$JAR" --min-api 26 --output build/dex \
  build/classes/lab/kp26/shrink/*.class
cd build && zip -q base.apk -j dex/classes.dex && cd ..
"$BT/zipalign" -f 4 build/base.apk build/aligned.apk
if [ ! -f kp26.keystore ]; then
  keytool -genkeypair -keystore kp26.keystore -alias kp26 -keyalg RSA \
    -keysize 2048 -validity 10000 -storepass kp26shrink -keypass kp26shrink \
    -dname "CN=Keyur Shaileshkumar Patel, O=KP26 Research Lab"
fi
"$BT/apksigner" sign --ks kp26.keystore --ks-pass pass:kp26shrink \
  --out KP26-Shrink-OS.apk build/aligned.apk
"$BT/apksigner" verify KP26-Shrink-OS.apk
sha256sum KP26-Shrink-OS.apk

#!/usr/bin/env bash
# İmzalı APK'yı derler, telefon/ içine koyar ve surum.json'u yazar. Ardından commit + push yeter.
# imza.properties hep aynı anahtarı göstermeli; başka anahtarla imzalanan sürüm telefondakinin üstüne kurulmaz.
set -euo pipefail
cd "$(dirname "$0")"
[ -f imza.properties ] || { echo "imza.properties yok"; exit 1; }
gradle --no-daemon -q :app:testDebugUnitTest :app:assembleRelease
cp app/build/outputs/apk/release/app-release.apk Alfa2-Panel.apk
python3 - <<'P'
import hashlib, json, re
v = re.search(r'^SURUM = "([^"]+)"', open("../src/balik_botu_nobeti.py", encoding="utf-8").read(), re.M)[1]
s = ([int(x) for x in v.split(".")] + [0, 0])[:3]
b = open("Alfa2-Panel.apk", "rb").read()
json.dump({"surum": v, "kod": s[0] * 10000 + s[1] * 100 + s[2], "boyut": len(b), "sha256": hashlib.sha256(b).hexdigest()}, open("surum.json", "w"), indent=2)
P
cat surum.json

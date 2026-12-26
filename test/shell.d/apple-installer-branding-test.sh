#!/bin/bash

set -euo pipefail

source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/base-test.sh"

package=$ROOT
build_script=$package/Packaging/build-app.sh
info_plist=$package/Packaging/Info.plist
icon=$package/Packaging/CollieInstaller.icns
icon_pack=$package/Packaging/IconPack-Puppy

if [[ ! -f $icon || -L $icon ]]; then
  fail "installer icon is a real file"
fi
if (( $(wc -c <"$icon") != 53414 )); then
  fail "installer icon has the reviewed size"
fi
if [[ $(sha256sum "$icon" | awk '{print $1}') != \
  "b92f908f247fc6383e4e729ce6763c8b851f89ac1af083b73e4888a66ac984a1" ]]; then
  fail "installer icon has the reviewed digest"
fi
if [[ $(python3 -c 'import plistlib, sys; print(plistlib.load(open(sys.argv[1], "rb"))["CFBundleIconFile"])' \
  "$info_plist") != \
  "CollieInstaller" ]]; then
  fail "Info.plist selects the Collie app icon"
fi
if ! grep -Fq '"$script_directory/CollieInstaller.icns"' "$build_script"; then
  fail "app packaging installs the Collie app icon"
fi
if ! cmp -s "$ROOT/icon.png" "$icon_pack/original-icon.png"; then
  fail "icon pack preserves the original project image"
fi
if ! cmp -s "$icon" "$icon_pack/CollieInstaller.icns"; then
  fail "app packaging uses the approved icon pack"
fi

pass "installer packaging binds the approved original Collie icon"

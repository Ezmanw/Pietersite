#!/bin/bash
# Load the installer's screens with no display and fail on any QML error.
set -euo pipefail
root=$1; pkg=$2; t=$root/tmp/installer-test
rm -rf "$t"; mkdir -p "$t"; cp -r "$pkg/usr/lib/pietersite-installer/." "$t/"
trap 'rm -rf "$t"' EXIT
out=$(chroot "$root" env HOME=/tmp LANG=C.UTF-8 QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software \
  timeout 15 /tmp/installer-test/app --demo --window 2>&1) && code=0 || code=$?
echo "$out"
# 124 means it was still happily running when we stopped it.
if [ "$code" != 124 ] || grep -qE '\.qml:[0-9]+' <<<"$out"; then echo "The installer didn't open cleanly (exit $code)"; exit 1; fi
echo "Installer opens."

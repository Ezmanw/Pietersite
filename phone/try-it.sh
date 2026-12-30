#!/bin/bash
# Try the app on an emulator against the pretend Legion in tests/remote.py.
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p shots; exec > >(tee try-it.log) 2>&1
python3 -u ../tests/remote.py --serve >shots/legion.log 2>&1 & trap 'kill $!' EXIT
for _ in $(seq 30); do link=$(grep -m1 ^pietersite: shots/legion.log || true); [ -z "$link" ] || break; sleep 1; done
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell pm grant org.pietersite.remote android.permission.POST_NOTIFICATIONS
shot() { sleep 1; adb exec-out screencap -p >"shots/$1.png"; }
# Print the middle of the first thing on screen with this text (a third argument of " means exactly this text), waiting for it to appear.
find_it() {
  for _ in $(seq "${2:-20}"); do
    adb shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1 || true
    if adb shell cat /sdcard/ui.xml | python3 -c '
import re, sys
for n in re.findall(r"<node [^>]*>", sys.stdin.read()):
    if re.search(r" text=\"" + ("" if sys.argv[2] else "[^\"]*") + re.escape(sys.argv[1]) + sys.argv[2], n):
        a, b, c, d = map(int, re.findall(r"\d+", re.search(r"bounds=\"([^\"]*)", n)[1])); print((a + c) // 2, (b + d) // 2); sys.exit()
sys.exit(1)' "$1" "${3:-}"; then return; fi
    sleep 1
  done
  echo "Never saw: $1" >&2; shot missing; cat shots/legion.log >&2; return 1
}
tap() { local at; at=$(find_it "$1" 20 "\""); adb shell input tap $at; echo "tapped $1"; }
see() { find_it "$1" "${2:-20}" >/dev/null; echo "saw $1"; }
adb shell am start -W -n org.pietersite.remote/.MainActivity >/dev/null; see "Connect your Legion"; shot 1-connect
adb shell "am start -W -a android.intent.action.VIEW -d '$link'" >/dev/null; see "Pair with this Legion?"; shot 2-pair
tap "Pair"; see "Hades" 40; see "Awake, battery 81%"; shot 3-games
tap "Hades"; see "It starts right away"; shot 4-confirm
tap "Install"; sleep 2
# Hide the list, where another game is already installed, so that only the new install is left.
shot 5-installing; tap "Search your games"; adb shell input text zzz; see "Nothing by that name"; see "Installed" 40; shot 6-installed
tap "Other apps"; sleep 1; tap "zzz"; for _ in 1 2 3; do adb shell input keyevent 67; done; adb shell input text vlc; see "VLC" 30; adb shell input keyevent 111; shot 7-flathub

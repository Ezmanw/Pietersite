#!/bin/bash
# Install from the ISO in a VM the way a person would, restart, and take pictures.
# usage: e2e.sh pietersite.iso OUT_DIR      (wants /dev/kvm; very slow without it)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); iso=$(realpath "$1"); mkdir -p "$2"; out=$(realpath "$2"); vm=$(mktemp -d)
v() { python3 "$here/vm.py" "$@"; }
shot() { v shot "$vm" "$out/$1.png"; echo "shot $1"; }
finish() { cp "$vm/serial.log" "$out/" 2>/dev/null || true; v stop "$vm" 2>/dev/null || true; rm -rf "$vm"; }
trap finish EXIT
# Colour of one spot on the screen, as "r g b".
spot() { v shot "$vm" "$vm/s.png"; python3 - "$vm/s.png" "$1" "$2" <<'P'
import sys
from PIL import Image
print(*Image.open(sys.argv[1]).convert("RGB").getpixel((int(sys.argv[2]), int(sys.argv[3]))))
P
}
orange() { local r g b; read -r r g b < <(spot "$1" "$2"); [ "$r" -gt 170 ] && [ "$g" -lt 100 ] && [ "$b" -lt 70 ]; }
until_orange() { for _ in $(seq "$4"); do if orange "$1" "$2"; then return 0; fi; sleep 2; done; shot "stuck-$3"; echo "Never got to: $3"; return 1; }

v start "$vm" --iso "$iso" ${SECURE:+--secure}
sleep 12; shot 01-boot
until_orange 20 400 "the first page" 150; sleep 2; shot 02-start
v keys "$vm" ret wait:8; shot 03-wifi
v keys "$vm" ret wait:2; shot 04-drive
v keys "$vm" ret wait:2 a:Sam wait:1; shot 05-name
v keys "$vm" ret wait:2 a:hunter22 wait:1; shot 06-password
v keys "$vm" ret wait:2; shot 07-where
v keys "$vm" down down down down down down ret wait:2; shot 08-city
v keys "$vm" ret wait:2; shot 09-erase
v keys "$vm" hold:ret:4000 wait:4; shot 10-installing
v keys "$vm" ret wait:2; shot 11-pong-pick
v keys "$vm" ret wait:3; shot 12-pong
v keys "$vm" esc wait:1
until_orange 20 1090 "the end of the install" 600; sleep 2; shot 13-done
v keys "$vm" ret; sleep 6; v stop "$vm"            # pull the stick out
mv "$vm/serial.log" "$out/serial-install.log" 2>/dev/null || true
sleep 2; v start "$vm" ${SECURE:+--secure}
sleep 9; shot 14-first-boot
sleep 75; shot 15-desktop
v keys "$vm" meta_l wait:4; shot 16-menu
v keys "$vm" esc wait:1 ctrl+alt+t wait:7 a:fastfetch ret wait:5; shot 17-terminal
v keys "$vm" "a:sudo pietersite snapshot First try" ret wait:2 a:hunter22 ret wait:4 "a:sudo pietersite snapshots" ret wait:3 \
  "a:sudo apt-get update -qq && sudo apt-get install -y cowsay && /usr/games/cowsay apt works" ret wait:60; shot 18-apt
v keys "$vm" "a:clear; sudo pietersite snapshots; systemctl --failed --no-pager; dkms status" ret wait:4; shot 19-health
v keys "$vm" "a:pietersite game" ret; sleep 75; shot 20-after-game-mode

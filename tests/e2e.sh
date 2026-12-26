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
# An SD card with a Steam library on it, as another handheld would have left it.
mkdir -p "$vm/games/steamapps"; truncate -s 257M "$vm/sd.img"; mke2fs -q -t ext4 -L GAMES -d "$vm/games" -E offset=1048576 "$vm/sd.img" 255M
echo 'start=2048, type=83' | sfdisk -q "$vm/sd.img"; truncate -s 512M "$vm/sd.img"
sleep 2; v start "$vm" --sd "$vm/sd.img" ${SECURE:+--secure}
sleep 9; shot 14-first-boot
sleep 100; shot 15-desktop
v keys "$vm" meta_l wait:4; shot 16-menu
v keys "$vm" esc wait:1 ctrl+alt+t wait:7 "a:test -d /run/media/sam/GAMES/steamapps && echo SDCARD-WORKS | sudo tee /dev/ttyS0" ret wait:3 a:hunter22 ret wait:3; shot 16b-sdcard
grep -aq SDCARD-WORKS "$vm/serial.log" || { echo "The SD card wasn't mounted"; exit 1; }
echo "SD card works."
v keys "$vm" alt+f4 wait:2
v keys "$vm" esc wait:1 ctrl+alt+t wait:7 a:fastfetch ret wait:5; shot 17-terminal
v keys "$vm" "a:sudo pietersite snapshot First try" ret wait:2 a:hunter22 ret wait:4 "a:sudo pietersite snapshots" ret wait:3 \
  "a:sudo apt-get update -qq && sudo apt-get install -y cowsay && /usr/games/cowsay apt works" ret wait:60; shot 18-apt
v keys "$vm" "a:clear; systemctl --failed --no-pager; sudo dkms status; modinfo -n hid-lenovo-go-s; mokutil --sb-state; sudo journalctl -b -p err --no-pager | tail -n 12" ret wait:6; shot 19-health

# Undo: cowsay was installed after snapshot 1, this file after that. One should go, the other stay.
v keys "$vm" "a:clear; touch ~/still-here; sudo pietersite rollback 1" ret wait:4; shot 20-rollback
v keys "$vm" "a:sudo reboot" ret; sleep 60
v keys "$vm" ctrl+alt+t wait:7 "a:ls ~/still-here /usr/games/cowsay; findmnt -no OPTIONS /" ret wait:3; shot 21-after-rollback
v keys "$vm" "a:test ! -e /usr/games/cowsay && test -e ~/still-here && echo ROLLBACK-WORKS | sudo tee /dev/ttyS0" ret wait:3 a:hunter22 ret wait:4
grep -aq ROLLBACK-WORKS "$vm/serial.log" || { echo "Rollback didn't do what it should"; exit 1; }
echo "Rollback works."

# Steam, downloaded for real. From the desktop, since there is no GPU for Game Mode here.
v keys "$vm" "a:clear; steam" ret wait:8; shot 22-steam-first
v keys "$vm" tab ret; sleep 150; shot 23-steam
# Ask for Game Mode again, to see Game Mode fail politely: there is no real GPU here.
if [ -n "${GAME:-1}" ]; then
  v keys "$vm" alt+f4 wait:2 ctrl+alt+t wait:5 "a:clear; pietersite game" ret; sleep 75; shot 24-game-mode
  v keys "$vm" ctrl+alt+t wait:6 "a:tail -n 25 ~/.config/pietersite/game-session.log" ret wait:3; shot 25-game-mode-log
fi

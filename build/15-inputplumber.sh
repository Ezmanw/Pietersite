#!/bin/bash
# Build InputPlumber, which Debian doesn't have. It turns a handheld's built-in
# controls into a Steam Deck controller, back buttons and gyro included.
# Runs in a throwaway copy of the base, so it links against the same libraries.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:?set WORK to the directory used for 10-base.sh}
VERSION=0.86.1
COMMIT=0b3e1f263918e69899469c9720dc230dc3d9dca6
out=$WORK/inputplumber_${VERSION}_amd64.deb
[ ! -f "$out" ] || { echo "already built: $out"; exit 0; }

R=$WORK/ipbuild; src=$WORK/ipsrc
unmount() { for m in dev proc; do umount -l "$R/$m" 2>/dev/null || true; done; umount -l "$R" 2>/dev/null || true; }
trap unmount EXIT; unmount
rm -rf "$WORK/ipup" "$WORK/ipwk"; mkdir -p "$WORK/ipup" "$WORK/ipwk" "$R"
if [ ! -d "$src/.git" ]; then git init -q "$src"; fi
git -C "$src" fetch -q --depth 1 https://github.com/ShadowBlip/InputPlumber "$COMMIT"
git -C "$src" checkout -qf FETCH_HEAD
# listen-first: a controller that appeared just as InputPlumber started was missed for good.
# go-s-gyro-like-steamos: one axis of the gyro and tilt sensor was backwards compared to SteamOS.
for patch in "$here"/patches/inputplumber-*.patch; do git -C "$src" apply "$patch"; done
# Fetch the Rust dependencies out here, where git and certificates are set up. Cargo.lock pins them all.
(cd "$src" && mkdir -p .cargo && CARGO_NET_GIT_FETCH_WITH_CLI=true cargo vendor --locked vendor >.cargo/config.toml 2>/dev/null)

mount -t overlay overlay -o "lowerdir=$WORK/rootfs,upperdir=$WORK/ipup,workdir=$WORK/ipwk" "$R"
mount --bind /dev "$R/dev"; mount -t proc proc "$R/proc"
rm -f "$R/etc/resolv.conf"; cp /etc/resolv.conf "$R/etc/resolv.conf"
in_r() { chroot "$R" env -i HOME=/root DEBIAN_FRONTEND=noninteractive PATH=/usr/sbin:/usr/bin:/sbin:/bin "$@"; }
in_r apt-get update -qq
in_r apt-get install -y -qq --no-install-recommends cargo gcc make git pkgconf libudev-dev libevdev-dev libclang-dev clang libc6-dev >/dev/null
mkdir -p "$R/src"; cp -a "$src/." "$R/src/"
in_r sh -c 'cd /src && make install PREFIX=/src/pkgroot/usr NO_RELOAD=true' >"$WORK/inputplumber.log" 2>&1 || { tail -30 "$WORK/inputplumber.log"; exit 1; }
p=$R/src/pkgroot; mkdir -p "$p/DEBIAN" "$p/usr/share/doc/inputplumber"
cp "$src/LICENSE" "$p/usr/share/doc/inputplumber/copyright"
# Upstream pretends the Go S is an Xbox Elite pad, which has no gyro. A Steam Deck has the lot.
sed -i 's/^  - xbox-elite$/  - deck-uhid/' "$p/usr/share/inputplumber/devices/50-legion_go_s.yaml"
grep -q -- '- deck-uhid' "$p/usr/share/inputplumber/devices/50-legion_go_s.yaml"
# udev starts the service on handhelds only, so the sleep helper has to cope without it.
mkdir -p "$p/usr/lib/systemd/system/inputplumber-suspend.service.d" "$p/usr/lib/systemd/system/sleep.target.wants"
printf '[Service]\nExecCondition=/usr/bin/systemctl is-active -q inputplumber.service\n' >"$p/usr/lib/systemd/system/inputplumber-suspend.service.d/handhelds-only.conf"
ln -sf ../inputplumber-suspend.service "$p/usr/lib/systemd/system/sleep.target.wants/inputplumber-suspend.service"
cat >"$p/DEBIAN/control" <<C
Package: inputplumber
Version: $VERSION-1pietersite3
Architecture: amd64
Maintainer: Pietersite developers <noreply@pietersite.invalid>
Section: utils
Priority: optional
Depends: acl, libc6, libgcc-s1, libudev1, libevdev2, polkitd
Homepage: https://github.com/ShadowBlip/InputPlumber
Description: Input router for gaming handhelds
 Combines a handheld's controls into one virtual controller.
 Built from commit $COMMIT, GPL-3.0-or-later.
C
in_r ldd /src/pkgroot/usr/bin/inputplumber
dpkg-deb -b --root-owner-group -Zzstd "$p" "$out"

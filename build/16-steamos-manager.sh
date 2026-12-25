#!/bin/bash
# Build Valve's SteamOS Manager (MIT), from the source they publish. It is what
# Steam talks to for the power limit, performance profile and GPU clock, and it
# comes with Valve's own settings for the Legion Go S and other handhelds.
set -euo pipefail
WORK=${WORK:?set WORK to the directory used for 10-base.sh}
VERSION=26.4.1
URL=https://steamdeck-packages.steamos.cloud/archlinux-mirror/sources/holo-main/steamos-manager-$VERSION-4.src.tar.gz
SHA256=7be6bd0229e317ccfe44ed6218f828c407874b2c72034b0bed2be58e390570e3
out=$WORK/steamos-manager_${VERSION}_amd64.deb
[ ! -f "$out" ] || { echo "already built: $out"; exit 0; }

R=$WORK/smbuild; src=$WORK/smsrc
unmount() { for m in dev proc; do umount -l "$R/$m" 2>/dev/null || true; done; umount -l "$R" 2>/dev/null || true; }
trap unmount EXIT; unmount
rm -rf "$WORK/smup" "$WORK/smwk" "$src" "$WORK/smtar"; mkdir -p "$WORK/smup" "$WORK/smwk" "$WORK/smtar" "$R"
curl -fsSL -o "$WORK/steamos-manager.tar.gz" "$URL"
echo "$SHA256  $WORK/steamos-manager.tar.gz" | sha256sum -c -
tar xzf "$WORK/steamos-manager.tar.gz" -C "$WORK/smtar"
git clone -q "$WORK/smtar/steamos-manager/steamos-manager-$VERSION" "$src"
git -C "$src" checkout -q "v$VERSION"
(cd "$src" && mkdir -p .cargo && cargo vendor --locked vendor >.cargo/config.toml 2>/dev/null)

mount -t overlay overlay -o "lowerdir=$WORK/rootfs,upperdir=$WORK/smup,workdir=$WORK/smwk" "$R"
mount --bind /dev "$R/dev"; mount -t proc proc "$R/proc"
rm -f "$R/etc/resolv.conf"; cp /etc/resolv.conf "$R/etc/resolv.conf"
in_r() { chroot "$R" env -i HOME=/root DEBIAN_FRONTEND=noninteractive PATH=/usr/sbin:/usr/bin:/sbin:/bin "$@"; }
in_r apt-get update -qq
in_r apt-get install -y -qq --no-install-recommends cargo gcc make pkgconf libudev-dev libspeechd-dev libclang-dev clang libc6-dev >/dev/null
mkdir -p "$R/src"; cp -a "$src/." "$R/src/"
in_r sh -c 'cd /src && make CARGOFLAGS=--offline build && make install DESTDIR=/src/pkgroot' >"$WORK/steamos-manager.log" 2>&1 || { tail -30 "$WORK/steamos-manager.log"; exit 1; }

p=$R/src/pkgroot; mkdir -p "$p/DEBIAN" "$p/usr/share/doc/steamos-manager"
mv "$p/usr/share/licenses/steamos-manager/LICENSE" "$p/usr/share/doc/steamos-manager/copyright"; rm -rf "$p/usr/share/licenses"
# We switch sessions ourselves, and have no HDMI-CEC or Orca set-up.
rm -rf "$p/usr/lib/systemd/system/sddm.service.d" "$p"/usr/lib/systemd/user/{orca,steamos-manager-configure-cecd,steamos-manager-session-cleanup}.service
# These would call SteamOS scripts we don't have, so Steam shouldn't offer them.
sed -i '/^\[\(factory_reset\|update_bios\|update_dock\|storage\|fan_control\)/,/^$/d' "$p/usr/share/steamos-manager/platform.toml"
# Two programs setting the power profile would fight. On handhelds Valve's manager has it.
mkdir -p "$p/usr/lib/systemd/system/power-profiles-daemon.service.d"
{ echo "[Unit]"; for m in 83L3 83N6 83Q2 83Q3; do echo "ConditionFirmware=!smbios-field(product_name = \"$m\")"; done; } \
  >"$p/usr/lib/systemd/system/power-profiles-daemon.service.d/not-on-legion.conf"
cat >"$p/DEBIAN/control" <<C
Package: steamos-manager
Version: $VERSION-1pietersite1
Architecture: amd64
Maintainer: Pietersite developers <noreply@pietersite.invalid>
Section: utils
Priority: optional
Depends: libc6, libgcc-s1, libudev1, libspeechd2, dbus
Description: Valve's power and hardware settings service, used by Steam
 Built from the source Valve publishes at
 $URL
C
in_r ldd /src/pkgroot/usr/lib/steamos-manager | grep -i 'not found' && exit 1
dpkg-deb -b --root-owner-group -Zzstd "$p" "$out"

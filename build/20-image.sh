#!/bin/bash
# Stage 2: add our packages to the base and make a bootable USB image.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$(dirname "$here")
WORK=${WORK:?set WORK to the directory used for 10-base.sh}
LEVEL=${LEVEL:-19}            # zstd level; use 1 for a quick test image
R=$WORK/merged; D=$WORK/debs; ISO=$WORK/iso; ART=$WORK/art
OUT=${OUT:-$WORK/pietersite.iso}

unmount() { for m in proc sys dev run; do umount -l "$R/$m" 2>/dev/null || true; done; umount -l "$R" 2>/dev/null || true; }
trap unmount EXIT; unmount

echo "== artwork"
if [ ! -f "$ART/wall/slab-calm.png" ]; then
  python3 "$repo/art/stone.py" "$ART/ui" --w 1920 --h 1200 --seam .8 & python3 "$repo/art/stone.py" "$ART/wall" --w 2560 --h 1600 --shards 26 --seam .55 --seed 21 & wait
fi

echo "== base"
rm -rf "$WORK/upper" "$WORK/ovl" "$D"; mkdir -p "$WORK/upper" "$WORK/ovl" "$R" "$D"
mount -t overlay overlay -o "lowerdir=$WORK/rootfs,upperdir=$WORK/upper,workdir=$WORK/ovl" "$R"
mount -t proc proc "$R/proc"; mount -t sysfs sys "$R/sys"; mount --bind /dev "$R/dev"; mount -t tmpfs tmpfs "$R/run"
printf '#!/bin/sh\nexit 101\n' >"$R/usr/sbin/policy-rc.d"; chmod +x "$R/usr/sbin/policy-rc.d"
cp /etc/resolv.conf "$R/run/resolv.host"; rm -f "$R/etc/resolv.conf"; cp "$R/run/resolv.host" "$R/etc/resolv.conf"
in_r() { chroot "$R" env DEBIAN_FRONTEND=noninteractive PATH=/usr/sbin:/usr/bin:/sbin:/bin "$@"; }

echo "== packages"
in_r apt-get update -qq
for p in pietersite pietersite-legion-dkms pietersite-installer; do cp -a "$repo/packages/$p" "$D/$p"; done
walls=$D/pietersite/usr/share/wallpapers/Pietersite/contents; mkdir -p "$walls/images"
cp "$ART/wall/slab-calm.png" "$walls/images/2560x1600.png"
ply=$D/pietersite/usr/share/plymouth/themes/pietersite
rsvg-convert -w 800 "$repo/art/logo.svg" -o "$ply/rock.png"
ui=$D/pietersite-installer/usr/lib/pietersite-installer/ui
rsvg-convert -w 440 "$repo/art/logo.svg" -o "$ui/ball.png"
cp "$ART/ui/albedo.png" "$ART/ui/fibre.png" "$ui/"
# The shader compiler is only needed here, so it runs from a scratch copy.
mkdir -p "$ART/qsb"
if ! cmp -s <(cat "$ui"/*.frag) "$ART/qsb/source"; then
  in_r apt-get install -y -qq --no-install-recommends qt6-shader-baker >/dev/null
  for s in "$ui"/*.frag; do
    cp "$s" "$R/tmp/"; n=$(basename "$s")
    in_r /usr/lib/qt6/bin/qsb --glsl "300 es,330" -o "/tmp/$n.qsb" "/tmp/$n"
    cp "$R/tmp/$n.qsb" "$ART/qsb/"; rm -f "$R/tmp/$n" "$R/tmp/$n.qsb"
  done
  cat "$ui"/*.frag >"$ART/qsb/source"
  in_r apt-get purge -y -qq --autoremove qt6-shader-baker >/dev/null
fi
cp "$ART"/qsb/*.qsb "$ui/"
for p in pietersite pietersite-legion-dkms pietersite-installer; do
  chown -R root:root "$D/$p"; dpkg-deb -b --root-owner-group -Zzstd -z3 "$D/$p" "$D/$p.deb" >/dev/null; done
mkdir "$R/tmp/debs"; cp "$D"/*.deb "$WORK"/{inputplumber,steamos-manager}_*_amd64.deb "$R/tmp/debs/"
in_r sh -c 'apt-get install -y --no-install-recommends /tmp/debs/*.deb'; rm -rf "$R/tmp/debs"
in_r dkms status

echo "== configure"
rm -f "$R/etc/apt/sources.list" "$R"/etc/apt/sources.list.d/*
cat >"$R/etc/apt/sources.list.d/debian.sources" <<'S'
Types: deb
URIs: http://deb.debian.org/debian
Suites: forky forky-updates
Components: main contrib non-free non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.pgp

Types: deb
URIs: http://security.debian.org/debian-security
Suites: forky-security
Components: main contrib non-free non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.pgp
S
mkdir -p "$R/etc/flatpak/remotes.d"
curl -fsS -o "$R/etc/flatpak/remotes.d/flathub.flatpakrepo" https://flathub.org/repo/flathub.flatpakrepo
in_r systemctl enable NetworkManager bluetooth sddm systemd-timesyncd >/dev/null 2>&1
echo pietersite-usb >"$R/etc/hostname"
in_r update-initramfs -u -k all 2>&1 | tee "$WORK/initramfs.log"
if grep -q '^E:' "$WORK/initramfs.log"; then echo "The start-up image is incomplete"; exit 1; fi
# Things that must be different on every machine. The DKMS key above all: it is
# a private signing key, and this image is public.
rm -f "$R"/var/lib/dkms/mok.* "$R"/etc/ssh/ssh_host_* "$R/var/lib/systemd/random-seed" "$R/var/lib/dbus/machine-id"
: >"$R/etc/machine-id"
# Caches are fresh, so don't rebuild them on the first boot.
touch "$R/usr"; touch -r "$R/usr" "$R/etc/.updated" "$R/var/.updated"
in_r apt-get clean; rm -rf "$R"/var/lib/apt/lists/* "$R"/var/log/*.log "$R"/var/log/apt/* "$R/usr/sbin/policy-rc.d" "$R"/tmp/*
rm -f "$R/etc/resolv.conf"; ln -s ../run/systemd/resolve/stub-resolv.conf "$R/etc/resolv.conf"
in_r dpkg-query -W -f '${Package} ${Version} ${Architecture}\n' >"$WORK/pietersite.packages"

echo "== usb image"
rm -rf "$ISO"; mkdir -p "$ISO"/{live,boot/grub,EFI/BOOT,EFI/debian}
cp "$R"/boot/vmlinuz-* "$ISO/live/vmlinuz"; cp "$R"/boot/initrd.img-* "$ISO/live/initrd"
for m in run dev sys proc; do umount -l "$R/$m"; done
rm -f "$ISO/live/filesystem.squashfs"
mksquashfs "$R" "$ISO/live/filesystem.squashfs" -comp zstd -Xcompression-level "$LEVEL" -b 1M -noappend -quiet -no-progress
id=$(date +%Y%m%d%H%M%S); touch "$ISO/live/pietersite-$id"
cat >"$ISO/boot/grub/grub.cfg" <<G
search --no-floppy --set=root --file /live/pietersite-$id
set timeout=3
set default=0
set color_normal=light-gray/black
set color_highlight=white/red
menuentry "Install Pietersite" {
  linux /live/vmlinuz boot=live systemd.unit=installer.target systemd.mask=inputplumber.service quiet splash ${EXTRA_CMDLINE:-}
  initrd /live/initrd
}
menuentry "Install Pietersite (basic graphics)" {
  linux /live/vmlinuz boot=live systemd.unit=installer.target systemd.mask=inputplumber.service nomodeset ${EXTRA_CMDLINE:-}
  initrd /live/initrd
}
menuentry "Rescue terminal" {
  linux /live/vmlinuz boot=live systemd.unit=rescue.target
  initrd /live/initrd
}
G
cp "$ISO/boot/grub/grub.cfg" "$ISO/EFI/debian/grub.cfg"
cp "$R/usr/lib/shim/shimx64.efi.signed" "$ISO/EFI/BOOT/BOOTX64.EFI"
cp "$R/usr/lib/shim/mmx64.efi.signed" "$ISO/EFI/BOOT/mmx64.efi"
cp "$R/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed" "$ISO/EFI/BOOT/grubx64.efi"
rm -f "$WORK/efi.img"; truncate -s 12M "$WORK/efi.img"; mkfs.vfat -n PIETERUSB "$WORK/efi.img" >/dev/null
mmd -i "$WORK/efi.img" ::EFI ::EFI/BOOT ::EFI/debian ::boot ::boot/grub
mcopy -i "$WORK/efi.img" "$ISO"/EFI/BOOT/* ::EFI/BOOT/
mcopy -i "$WORK/efi.img" "$ISO/boot/grub/grub.cfg" ::EFI/debian/; mcopy -i "$WORK/efi.img" "$ISO/boot/grub/grub.cfg" ::boot/grub/
xorriso -as mkisofs -quiet -iso-level 3 -J -joliet-long -r -V PIETERSITE -o "$OUT" \
  -append_partition 2 0xef "$WORK/efi.img" -appended_part_as_gpt \
  -e --interval:appended_partition_2:all:: -no-emul-boot -partition_offset 16 "$ISO"
ls -lh "$OUT" "$ISO/live"

#!/bin/bash
# Start the USB image in a VM that says it is a Legion Go S, and try its controls.
# usage: legion.sh pietersite.iso
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); iso=$1; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
xorriso -osirrox on -indev "$iso" -extract /live/vmlinuz "$t/k" -extract /live/initrd "$t/i" >/dev/null 2>&1
cp "$here/fake-legion.py" "$t/s"; size=$(stat -c %s "$t/s"); truncate -s 1M "$t/s"
# systemd takes extra services from the virtual machine's hardware info.
unit=$(base64 -w0 <<U
[Unit]
After=multi-user.target
SuccessAction=poweroff
FailureAction=poweroff
[Service]
Type=oneshot
StandardOutput=file:/dev/ttyS1
StandardError=file:/dev/ttyS1
ExecStart=/bin/sh -c 'head -c $size /dev/disk/by-id/virtio-script >/run/t.py; exec python3 -u /run/t.py'
U
)
acc=(-accel "tcg,thread=multi"); [ ! -w /dev/kvm ] || acc=(-accel kvm)
# InputPlumber's Go S profile also wants an AMD processor.
timeout "${LIMIT:-900}" qemu-system-x86_64 -machine q35 "${acc[@]}" -cpu EPYC -m 4G -smp 4 -display none -no-reboot \
  -smbios type=1,manufacturer=LENOVO,product=83L3,version="Legion Go S 8ARP1" \
  -drive "file=$iso,if=virtio,format=raw,readonly=on" -drive "file=$t/s,if=none,id=s,format=raw,readonly=on" -device virtio-blk-pci,drive=s,serial=script \
  -kernel "$t/k" -initrd "$t/i" -serial "file:$t/boot" -serial "file:$t/log" \
  -smbios "type=11,value=io.systemd.credential.binary:systemd.extra-unit.legion-test.service=$unit" \
  -append "boot=live console=ttyS0 quiet systemd.unit=multi-user.target systemd.wants=legion-test.service" 2>/dev/null || true
tr -d '\r' <"$t/log"
if [ -n "${LOG:-}" ]; then cp "$t/log" "$LOG"; cp "$t/boot" "$LOG.boot"; fi
grep -aq LEGION-CONTROLS-WORK "$t/log"

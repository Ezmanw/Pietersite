#!/bin/bash
# Start the USB image in a VM that says it is a Legion Go S, and try its controls.
# usage: legion.sh pietersite.iso
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); iso=$1; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
xorriso -osirrox on -indev "$iso" -extract /live/vmlinuz "$t/k" -extract /live/initrd "$t/i" >/dev/null 2>&1
cp "$here/fake-legion.py" "$t/s"; truncate -s 1M "$t/s"
acc=(-accel "tcg,thread=multi"); [ ! -w /dev/kvm ] || acc=(-accel kvm)
# InputPlumber's Go S profile also wants an AMD processor.
timeout "${LIMIT:-900}" qemu-system-x86_64 -machine q35 "${acc[@]}" -cpu EPYC -m 4G -smp 4 -display none -no-reboot \
  -smbios type=1,manufacturer=LENOVO,product=83N6,version="Legion Go S 8ARP1" \
  -drive "file=$iso,if=virtio,format=raw,readonly=on" -drive "file=$t/s,if=none,id=s,format=raw,readonly=on" -device virtio-blk-pci,drive=s,serial=script \
  -kernel "$t/k" -initrd "$t/i" -serial "file:$t/log" \
  -append "boot=live console=ttyS0 quiet systemd.unit=multi-user.target systemd.run=\"/bin/sh -c 'tr -d \\\\000 </dev/disk/by-id/virtio-script >/run/t.py; python3 /run/t.py >/dev/ttyS0 2>&1'\" systemd.run_success_action=poweroff systemd.run_failure_action=poweroff" || true
tr -d '\r' <"$t/log" | grep -aE '^(machine|inputplumber|ok |FAIL|LEGION|Traceback|  )' || true
[ -z "${LOG:-}" ] || cp "$t/log" "$LOG"
grep -aq LEGION-CONTROLS-WORK "$t/log"

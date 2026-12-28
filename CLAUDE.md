# Pietersite

A gaming OS for handhelds that is still a normal, mutable Debian (forky): Steam in
gamescope ("Game Mode"), KDE behind it, `apt` works. First target: Lenovo Legion Go S,
Z2 Go (DMI product `83L3` or `83Q2`; the Z1 Extreme is `83N6` or `83Q3`).

## Never do this

- **Never run `pietersite-install` on the machine you are working on.** It erases a whole
  drive. It is only for VMs and for the USB stick. The same goes for the installer's `app`,
  unless it is started with `--demo`, which touches nothing.
- Never write an ISO to a USB stick without showing the person `lsblk` and having them name
  the device.
- The build scripts use root, mounts and chroots under `$WORK`. Before deleting `$WORK`, check
  that nothing is still mounted in it (`findmnt | grep "$WORK"`): `/dev` is bind-mounted there
  during a build.

## Layout

| | |
|---|---|
| `build/10-base.sh` | Debian plus `packages.txt` into `$WORK/rootfs`. Slow; again only when the list changes |
| `build/15-inputplumber.sh`, `16-steamos-manager.sh` | Build those two from pinned source. Skipped if the .deb is in `$WORK` |
| `build/20-image.sh` | Our packages and the ISO, on an overlay over the base. About a minute with `LEVEL=1` |
| `packages/pietersite` | Sessions, snapshots, theme, tuning, the `pietersite` command |
| `packages/pietersite-installer` | `pietersite-install` does the work, `app` and `ui/*.qml` are the window |
| `packages/pietersite-legion-dkms` | Unmodified in-tree Legion drivers that Debian leaves out. Linux 7.3 only |

## Build and test

`$WORK` must be outside the repo, on a disk with 25 GB free. On Ubuntu and Pop!_OS:

    sudo apt install mmdebstrap xorriso squashfs-tools mtools dosfstools librsvg2-bin git curl \
      python3-numpy python3-scipy python3-pil shellcheck qemu-system-x86 qemu-utils ovmf

Debian's keyring there may be too old for forky. Take `debian-archive-keyring` from Debian and
pass its file as `KEYRING=`. `cargo` has to be recent (rustup), and found by root.

    export WORK=/var/tmp/pietersite
    sudo -E build/10-base.sh && sudo -E build/15-inputplumber.sh && sudo -E build/16-steamos-manager.sh
    sudo -E LEVEL=1 OUT=$WORK/test.iso build/20-image.sh

    tests/session.sh; python3 tests/light.py     # seconds
    tests/legion.sh $WORK/test.iso               # pretend Go S: buttons, gyro, trackpad, tuning
    tests/e2e.sh $WORK/test.iso shots            # install in a VM, screenshots of every step
    python3 tests/vm.py start /tmp/vm --iso $WORK/test.iso --show    # try it by hand in a window

These need `/dev/kvm` (be in the `kvm` group). GitHub Actions runs all of it on every push that
isn't only Markdown, in about 40 minutes. Put `[skip ci]` in the message to save that.

## Things learnt the hard way

- Look at the screenshots. A script that finishes hasn't proved the picture is right.
- QML: `state`, `focus`, `bottom` and other built-in names can't be redefined, and an `id` hides
  a function of the same name. `tests/installer-opens.sh` catches most of it.
- InputPlumber is masked on the USB stick, because the installer reads the pad directly.
- The Go S is presented as `deck-uhid`, not upstream's `xbox-elite`, which has no gyro or trackpad.
- Our own kernel modules don't load with Secure Boot on: joystick light, power limit, and the
  controller settings (`os_mode`, `touchpad/linux_mode`) need it off.
- Game Mode can't start in a VM without a real GPU. It should fall back to the desktop and say why.

## Not known yet, needs a real Go S

Game Mode itself, sleep, sound, rumble, the power slider, the light, and the **trackpad**: it works
on the pretend Go S but is reported not to work on a real one running Bazzite. Either it isn't in
`absolute` mode, or its reports differ from what InputPlumber expects.

## Style

Text people see is short, plain and specific. No made-up jargon, no "AI-looking" design: the look is
the stone, one slanted slab, navy `#0a101c` and orange-red `#cc3616`, Overpass. The installer's
sounds are the `kiln` set from `art/sounds`, chosen by the owner; don't change them without asking.
Say where borrowed code or settings come from, and check the licence first.

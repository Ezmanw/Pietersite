<img src="art/logo.svg" width="120" alt="">

# Pietersite

A gaming OS for handhelds that is still a normal Debian. It starts Steam in
Game Mode like SteamOS does, has a KDE desktop behind it, and `apt install`
just works, because the system isn't locked.

> **Early alpha, not tested on a real handheld yet.** Every build is installed in a virtual
> machine, with Secure Boot off and on, up to the desktop and Steam's sign-in screen.
> Game Mode needs a real graphics chip, so nobody has seen it run yet.
> The first target is the Lenovo Legion Go S.

## Install

1. In Windows, back up anything you want to keep, run Lenovo's BIOS update, and
   make a recovery USB with Lenovo's
   [recovery media tool](https://support.lenovo.com/us/en/solutions/ht103653) in case you want Windows back.
2. Get the ISO: open the latest green run under
   [Actions](https://github.com/Ezmanw/Pietersite/actions), download `pietersite-iso` and unzip it.
3. Write it to a USB stick (8 GB or more) with [balenaEtcher](https://etcher.balena.io), or Rufus in DD mode.
4. With the handheld off, hold **Volume Up** and press **Power**, keep holding until a menu appears,
   then pick the boot menu and the USB stick. If it refuses to start, turn Secure Boot off in the BIOS from the same menu.
5. Follow the installer. It works with the controls, the touchscreen or a keyboard.
   **It erases the whole drive you pick.**

The first start goes straight to Game Mode, where Steam downloads itself and asks you to sign in.
That takes a few minutes. Without internet you get the desktop instead: join a network there, then open **Game Mode**.

If Game Mode gets stuck on a black screen, hold the power button until it turns off.
The next start goes to the desktop and tells you where the log is.

## Undo

The system is saved before every `apt` install, upgrade or removal.

```
pietersite snapshots       # what's saved
pietersite rollback 3      # put number 3 back, then restart
```

If it won't start at all, choose **Go back to an earlier system** in the boot menu.
Your own files in `/home` are never rolled back.

## What to expect on a Legion Go S

| | |
|---|---|
| Graphics, Wi-Fi, Bluetooth | Drivers and firmware are Debian's own |
| Controls | Steam sees them as its own Legion Go S controller: back buttons Y1 and Y2 are L4 and R4, the Legion button is the Steam button, plus gyro and touchpad |
| SD cards | Mounted when you put them in. If there is a Steam library on one, Steam is told about it |
| Joystick light | `pietersite light orange`, `breathe`, `#ff5500`, `40%` or `off`. Needs Secure Boot off |
| Power limit | Steam's own slider, through Valve's SteamOS Manager, or `pietersite power 15`. Needs Secure Boot off |
| Updates | `sudo apt update && sudo apt full-upgrade`, or Discover. Not from Steam yet |

Debian leaves the Legion drivers out of its kernel, so `pietersite-legion-dkms` builds them
from the same kernel source. They only build for Linux 7.3; a new kernel needs a new version of that package.

## Build it

Needs Debian or Ubuntu, root, and about 20 GB.

```
export WORK=/var/tmp/pietersite
sudo -E build/10-base.sh     # Debian plus our package list, slow, only needed now and then
sudo -E build/15-inputplumber.sh  # controller support, only needed once (wants cargo)
sudo -E build/16-steamos-manager.sh # Valve's power settings service, only needed once
sudo -E build/20-image.sh    # our packages and the ISO
```

| | |
|---|---|
| `packages/pietersite` | sessions, snapshots, theme |
| `packages/pietersite-installer` | the installer; `pietersite-install` does the work, `app` is the window |
| `packages/pietersite-legion-dkms` | Legion Go and Go S drivers (GPL, from Linux) |
| `art` | the stone, logo and sounds |
| `tests` | installs the ISO in a VM, and tries the controls on a pretend Go S |

Some tuning comes from SteamOS and Bazzite; each file says which.

Steam isn't included; it is downloaded from Valve on the first start.
Pietersite isn't connected to Valve, Lenovo or Debian.

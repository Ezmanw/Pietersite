#!/bin/bash
# Stage 1: plain Debian with our package list. Slow, so the result is kept in $WORK/rootfs.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:?set WORK to a build directory outside the repo}
SUITE=${SUITE:-forky}
MIRROR=${MIRROR:-http://deb.debian.org/debian}
KEYRING=${KEYRING:-/usr/share/keyrings/debian-archive-keyring.gpg}

mapfile -t pkgs < <(grep -Ev '^(#|$)' "$here/packages.txt" | grep -Ev '^steam-installer$')
include=$(IFS=,; echo "${pkgs[*]}")

mkdir -p "$WORK"; rm -rf "$WORK/rootfs"
mmdebstrap --variant=minbase --architectures=amd64,i386 \
  --components="main contrib non-free non-free-firmware" \
  --keyring="$KEYRING" \
  --aptopt='Acquire::Retries "5"' \
  --include="$include" \
  --essential-hook='echo "locales locales/default_environment_locale select en_US.UTF-8" | chroot "$1" debconf-set-selections' \
  --essential-hook='echo "locales locales/locales_to_be_generated multiselect en_US.UTF-8 UTF-8" | chroot "$1" debconf-set-selections' \
  --customize-hook='chroot "$1" apt-get install -y --install-recommends steam-installer' \
  "$SUITE" "$WORK/rootfs" "$MIRROR"

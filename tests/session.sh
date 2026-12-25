#!/bin/bash
# Where does each start end up? Uses stand-ins for Steam, gamescope and Plasma.
set -uo pipefail
root=$(cd "$(dirname "$0")/.." && pwd); t=$(mktemp -d); trap 'rm -rf "$t"' EXIT; bad=0
cp "$root/packages/pietersite/usr/libexec/pietersite/session" "$t/session"
printf '#!/bin/sh\necho DESKTOP\n' >"$t/desktop"; chmod +x "$t/desktop"
go() { HOME=$t/home XDG_CONFIG_HOME=$t/home/.config NM_ONLINE=$1 DESKTOP=$t/desktop TICK=${TICK:-15} "$t/session"; }
game() { printf '#!/bin/sh\necho ran >>"%s/ran"\n%s\n' "$t" "$1" >"$t/game-session"; chmod +x "$t/game-session"; }
new() { rm -rf "${t:?}/home" "$t/ran"; mkdir -p "$t/home"; st=$t/home/.config/pietersite; }
want() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: got '$2', wanted '$3'"; bad=1; fi; }

new; game "exit 0"; want "first start tries Game Mode" "$(go true; cat "$t/ran")" ran
want "failing twice leads to the desktop" "$(go true; go true)" DESKTOP; want "and says why" "$(cat "$st/message")" failed
new; want "no internet and no Steam: desktop" "$(go false)" DESKTOP; want "and says why" "$(cat "$st/message")" offline
new; mkdir -p "$t/home/.steam/root"; touch "$t/home/.steam/root/steam.sh"; want "no internet but Steam is there: Game Mode" "$(go false; cat "$t/ran")" ran
new; mkdir -p "$st"; touch "$st/trying"; want "hung last time: desktop" "$(go true)" DESKTOP; want "and says why" "$(cat "$st/message")" hung
new; mkdir -p "$st"; touch "$st/trying" "$st/worked"; want "power cut after it has worked: still Game Mode" "$(go true; cat "$t/ran")" ran
new; mkdir -p "$st"; echo desktop >"$st/next"; want "asked for the desktop" "$(go true)" DESKTOP; want "only once" "$(go true; cat "$t/ran")" ran
exit $bad

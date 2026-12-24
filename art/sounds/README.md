# Rock sounds

`python3 make.py river` works out what river pebbles sound like when a hand moves them on
limestone, and writes the WAVs to `river/`. `slate` and `kiln` are two other sets.
No recordings are used. It takes a few minutes and needs numpy, scipy, gcc and ffmpeg.

The finished `river` set is kept in the installer package, so a normal build doesn't run this.
To switch sets, copy the other folder's WAVs over
`packages/pietersite-installer/usr/lib/pietersite-installer/sounds/`.

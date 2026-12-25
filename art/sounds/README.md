# Rock sounds

`python3 make.py kiln` works out what stoneware and porcelain sound like when a hand moves them on
soapstone, and writes the WAVs to `kiln/`. `river` and `slate` are two other sets.
No recordings are used. It takes a few minutes and needs numpy, scipy, gcc and ffmpeg.

The finished `kiln` set is kept in the installer package, so a normal build doesn't run this.
To switch sets, copy the other folder's WAVs over
`packages/pietersite-installer/usr/lib/pietersite-installer/sounds/`.

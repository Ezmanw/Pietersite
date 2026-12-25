#!/usr/bin/env python3
"""Check `pietersite light` against a stand-in for the driver's files."""
import importlib.machinery, importlib.util, tempfile, json, os
from pathlib import Path
src = Path(__file__).parent.parent / "packages/pietersite/usr/bin/pietersite"
l = importlib.machinery.SourceFileLoader("ps", str(src)); ps = importlib.util.module_from_spec(importlib.util.spec_from_loader("ps", l)); l.exec_module(ps)
t = Path(tempfile.mkdtemp()); ps.LIGHT = t / "led"; ps.LIGHT.mkdir(); ps.LIGHT_SAVED = t / "saved"
for f in ("enabled", "mode", "effect", "multi_intensity", "brightness"): (ps.LIGHT / f).write_text("")
(ps.LIGHT / "multi_index").write_text("red green blue\n"); now = lambda f: (ps.LIGHT / f).read_text()
ps.cmd_light(["blue", "breathe", "35%"]); assert (now("multi_intensity"), now("effect"), now("brightness"), now("enabled")) == ("0 40 255", "breathe", "35", "true")
ps.cmd_light(["#ff5500"]); assert now("multi_intensity") == "255 85 0" and now("effect") == "breathe"
ps.cmd_light(["off"]); assert now("enabled") == "false"
ps.cmd_light(["on"]); assert now("enabled") == "true" and json.loads(ps.LIGHT_SAVED.read_text())["bright"] == 35
for bad in ("mauve", "400%", "#12"):
    try: ps.cmd_light([bad])
    except SystemExit: continue
    raise AssertionError(bad)
ps.LIGHT_SAVED.unlink(); (ps.LIGHT / "multi_index").write_text("green red blue")
import grp; from types import SimpleNamespace; grp.getgrnam = lambda n: SimpleNamespace(gr_gid=0)
if os.geteuid() == 0: ps.cmd_light(["--restore"]); assert now("multi_intensity") == "60 255 0" and now("brightness") == "60"
print("light works")

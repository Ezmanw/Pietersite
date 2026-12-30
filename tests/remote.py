#!/usr/bin/env python3
"""pietersite-remote on a pretend Legion: a real ntfy server, a pretend Steam, a pretend sleep.
Needs an ntfy binary (NTFY=), python3-cryptography, python3-websocket and python3-websockets."""
import asyncio, json, os, subprocess, sys, tempfile, threading, time, urllib.request, zlib
from pathlib import Path
repo = Path(__file__).resolve().parent.parent
T = Path(tempfile.mkdtemp()); M = T / "m"; HOME = T / "home"; NT = "http://127.0.0.1:18090"
for d in ("sys/class/rtc/rtc0", "sys/class/power_supply/BAT0", "sys/class/power_supply/ACAD", "sys/class/backlight/amdgpu_bl0", "proc/77", "sys/firmware/acpi", "sys/devices/system/cpu/cpufreq", "run/pietersite-remote", "bin", "sys/class/net/wlp1s0/wireless", "proc/sys/kernel/random"): (M / d).mkdir(parents=True)
bl = M / "sys/class/backlight/amdgpu_bl0"; bat = M / "sys/class/power_supply/BAT0/capacity"; ac = M / "sys/class/power_supply/ACAD/online"
for f, v in ((bl / "brightness", "120"), (bl / "bl_power", "0"), (bl / "max_brightness", "255"), (bat, "81"), (ac, "0"), (M / "sys/firmware/acpi/platform_profile", "balanced"), (M / "sys/firmware/acpi/platform_profile_choices", "low-power balanced performance"), (M / "sys/devices/system/cpu/cpufreq/boost", "1"), (M / "sys/class/rtc/rtc0/wakealarm", ""), (M / "sys/class/net/wlp1s0/operstate", "down"), (M / "proc/sys/kernel/random/boot_id", "boot-1"), (M / "proc/77/cmdline", "x")): f.write_text(v)
apps = HOME / ".steam/steam/steamapps"; apps.mkdir(parents=True)
# Sleep: jump to the alarm, or stop short of it as if someone pressed the power button. Notes the brightness it slept with.
(M / "bin/sleep.py").write_text(f"""
import pathlib, sys
m = pathlib.Path({str(M)!r}); n = m / "naps"; naps = n.read_text().split() if n.exists() else []
kind = naps.pop(0) if naps else "person"; n.write_text(" ".join(naps))
with open(m / "slept", "a") as f: f.write(kind + ":" + (m / "sys/class/backlight/amdgpu_bl0/brightness").read_text() + "\\n")
(m / "slept-with").write_text((m / "sys/firmware/acpi/platform_profile").read_text() + " " + (m / "sys/devices/system/cpu/cpufreq/boost").read_text())
(m / "alarm-was").write_text((m / "sys/class/rtc/rtc0/wakealarm").read_text())
if kind == "fail": sys.exit(1)
(m / "clock").write_text("late" if kind == "alarm" else "early")
""")
for c in ("systemctl", "busctl", "systemd-inhibit", "flatpak"):
    (M / "bin" / c).write_text(f'#!/bin/sh\necho "{c} $*" >>{M}/calls\n[ "$1" != --what=sleep:idle:handle-power-key ] || exec sleep 1000\n'); (M / "bin" / c).chmod(0o755)
os.environ.update(PR_ROOT=str(M), PR_HOME=str(HOME), PR_SLEEP=f"{sys.executable} {M}/bin/sleep.py", PR_CEF="http://127.0.0.1:18091", PR_TICK="0.2", PATH=f"{M}/bin:" + os.environ["PATH"])
sys.dont_write_bytecode = True
sys.path.insert(0, str(repo / "packages/pietersite-remote/usr/lib/pietersite-remote")); import remote as R

ntfy = subprocess.Popen([os.environ.get("NTFY", "ntfy"), "serve", "--listen-http", "0.0.0.0:18090", "--cache-file", str(T / "cache.db"), "--base-url", NT, "--config", "/dev/null"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
# ---- pretend Steam: answers the few things we ask, and "downloads" by writing the same files Steam does
steam = dict(asked=[], broken=False)
def manifest(app, flags, got): (apps / f"appmanifest_{app}.acf").write_text(f'"AppState"\n{{\n"StateFlags"\t"{flags}"\n"BytesToDownload"\t"1000"\n"BytesDownloaded"\t"{got}"\n}}')
def answer(code):
    steam["asked"].append(code)
    if "app_type" in code: return [[620, "Portal 2", 0], [1145360, "Hades", 0], [70, "Half-Life ½", 1]]
    if "allApps.length" in code: return True
    if "GetAppOverview" in code: return "(999)" not in code
    if "ContinueInstall" in code and not steam["broken"]:
        app = [c for c in steam["asked"] if "OpenInstallWizard" in c][-1].split("[")[1].split("]")[0]
        manifest(app, 1026, 400); threading.Timer(1.5, manifest, (app, 4, 1000)).start()
def serve():
    import websockets
    from websockets.http11 import Response; from websockets.datastructures import Headers
    async def go():
        async def h(ws):
            async for m in ws: q = json.loads(m); await ws.send(json.dumps(dict(id=q["id"], result=dict(result=dict(value=answer(q["params"]["expression"]))))))
        def page(c, r):
            if r.path == "/json": b = json.dumps([dict(title="SharedJSContext", webSocketDebuggerUrl="ws://127.0.0.1:18091/x")]).encode(); return Response(200, "OK", Headers({"Content-Length": str(len(b))}), b)
        async with websockets.serve(h, "127.0.0.1", 18091, process_request=page): await asyncio.Future()
    asyncio.run(go())
threading.Thread(target=serve, daemon=True).start()

# ---- the phone
KEY = R.b64(b"k" * 32); TOPIC = "prtest"; n = 0
def send(**m):
    global n; n += 1; m = dict(id=f"test-{n:04}", at=time.time(), **m)
    urllib.request.urlopen(urllib.request.Request(f"{NT}/{TOPIC}-in", data=R.seal(KEY, b"in", m).encode())).close(); return m["id"]
def got():
    with urllib.request.urlopen(f"{NT}/{TOPIC}-out/json?poll=1&since=all") as r: return [R.unseal(KEY, b"out", json.loads(l)["message"]) for l in r if json.loads(l)["event"] == "message"]
def state(app): return next((j for j in R.load()["jobs"] if j["app"] == str(app)), None)
def until(f, s=15):
    end = time.time() + s
    while time.time() < end:
        if f(): return True
        time.sleep(.1)
    return False
def ok(what, x):
    print(("ok    " if x else "FAILED"), what)
    if not x: ntfy.kill(); print(json.dumps(R.load(), indent=1)); os._exit(1)
class Clock:                       # the pretend sleep decides if the alarm time was reached
    real = time.time
    def __call__(self):
        c = M / "clock"; t = Clock.real()
        if c.exists() and c.read_text() == "late": c.unlink(); return t + 99999
        return t
def nap(*kinds):
    (M / "naps").write_text(" ".join(kinds)); (M / "slept").unlink(missing_ok=True); (M / "calls").write_text("")
    R.time.time = Clock()
    try: rc = R.sleep_loop()
    finally: R.time.time = Clock.real
    return rc, (M / "slept").read_text().split()
calls = lambda: (M / "calls").read_text()
bright = lambda: (bl / "brightness").read_text()

def pretend():
    """Stay up as a paired, awake Legion with its mailbox on port 18090, for trying the phone app against."""
    until(lambda: not subprocess.run(["curl", "-sf", NT + "/v1/health"], stdout=subprocess.DEVNULL).returncode)
    with R.saved() as s: s.update(server=NT, topic=TOPIC, key=KEY, user="x")
    print(f"pietersite://pair?s=http%3A%2F%2F10.0.2.2%3A18090&t={TOPIC}&k={KEY}", flush=True); R.Daemon().run()

def main():
    ok("the mailbox server starts", until(lambda: not subprocess.run(["curl", "-sf", NT + "/v1/health"], stdout=subprocess.DEVNULL).returncode))
    rc, naps = nap("person"); ok("without a phone, sleep is plain sleep", rc == 0 and naps == ["person:120"] and not calls())
    with R.saved() as s: s.update(server=NT, topic=TOPIC, key=KEY, user="x", quiet=None)
    rc, naps = nap("person"); ok("it doesn't wake itself until it's told to", naps == ["person:120"])
    with R.saved() as s: s["wake"] = True
    ok("the state file is private", (R.STATE / "state.json").stat().st_mode & 0o77 == 0)

    rc, naps = nap("alarm", "alarm", "person")
    ok("nothing to install: checks and goes back to sleep until someone wakes it", naps == ["alarm:0", "alarm:0", "person:0"])
    ok("the screen comes back as it was", bright() == "120" and (bl / "bl_power").read_text() == "0" and not R.DARK.exists())
    ok("low power while asleep, and back to normal after", (M / "slept-with").read_text() == "low-power 0" and R.PROFILE.read_text() == "balanced" and R.BOOST.read_text() == "1")
    os.environ["TZ"] = "Europe/London"; time.tzset(); q = lambda h, m, s=dict(quiet=[23, 8]): R.quiet_until(s, time.mktime((2026, 12, 31, h, m, 0, 0, 0, -1)))
    ok("quiet hours run past midnight and new year", time.localtime(q(23, 5))[:5] == (2027, 1, 1, 8, 0) and time.localtime(q(3, 0))[:5] == (2026, 12, 31, 8, 0) and not q(8, 0) and not q(22, 59) and not q(3, 0, dict(quiet=None)))
    h = time.localtime().tm_hour
    with R.saved() as s: s["quiet"] = [h, (h + 3) % 24]
    due = R.quiet_until(R.load(), time.time()); nap("person"); asked = float((M / "alarm-was").read_text())
    ok("in quiet hours the alarm is set for when they end", abs(asked - due) < 2 and time.localtime(due).tm_hour == (h + 3) % 24)
    with R.saved() as s: s["quiet"] = None
    rc, naps = nap("alarm", "alarm", "person")
    ok("programs are frozen once and thawed at the end", calls().count("freeze user.slice") == 1 and calls().strip().endswith("thaw user.slice"))
    ok("Wi-Fi is turned on for a check and off again", calls().count("Sleep b false") == 2 == calls().count("Sleep b true"))
    net = M / "sys/class/net/wlp1s0/operstate"; net.write_text("up"); off = R.wifi_off; R.wifi_off = lambda: off(.5)
    rc, naps = nap("alarm", "person"); ok("it never sleeps again with Wi-Fi still on", naps == ["alarm:0"] and bright() == "120"); net.write_text("down")
    ok("no freeze is noted after a normal wake", not R.NIGHT.exists()); R.NIGHT.write_text("boot-0 5"); R.after_a_freeze(); ok("an empty battery isn't a freeze", R.load()["wake"])
    R.NIGHT.write_text("boot-0 81"); R.after_a_freeze(); rc, naps = nap("person"); ok("after a freeze it no longer wakes itself", not R.load()["wake"] and naps == ["person:120"])
    with R.saved() as s: s["wake"] = True
    rc, naps = nap("fail"); ok("a failed sleep is reported and the screen comes back", rc == 1 and bright() == "120" and "thaw" in calls())

    send(do="install", kind="steam", app="1145360", name="Hades")
    rc, naps = nap("alarm", "person")
    ok("an install wakes it, with the screen off", naps == ["alarm:0"] and bright() == "0" and R.TODO.exists() and state(1145360)["tries"] == 1)
    d = R.Daemon(); R.time.sleep, real = (lambda s: real(min(s, .3))), time.sleep
    R.TODO.unlink(); (M / "calls").write_text(""); d.dark()
    ok("it is installed through Steam", state(1145360)["state"] == "done" and R.Steam("x").progress(1145360) == (True, 100))
    ok("then it goes back to sleep, still dark", "systemctl suspend" in calls() and bright() == "0")
    rc, naps = nap("person"); ok("and lights up when someone wakes it", bright() == "120")
    st = [m for m in got() if m["type"] == "state"][-1]; ok("the phone is told", st["jobs"][0]["state"] == "done" and st["battery"] == 81)

    (M / "proc/77/cmdline").write_bytes(b"/reaper\0SteamLaunch\0AppId=70\0--\0x\0"); send(do="install", kind="steam", app="620", name="Portal 2")
    rc, naps = nap("alarm", "person"); ok("a paused game is left alone, and the phone hears why", naps == ["alarm:0", "person:0"] and any("paused" in j["note"] for j in got()[-1]["jobs"]))
    (M / "proc/77/cmdline").write_text("x"); bat.write_text("12")
    ok("a low battery waits for the charger", not R.work(lambda: False) and "12%" in state(620)["note"]); ac.write_text("1")
    rc, naps = nap("alarm"); ok("and goes ahead once plugged in", R.TODO.exists()); R.light_up(); R.TODO.unlink()
    ok("awake: it installs too", R.work(lambda: False) and state(620)["state"] == "done")

    (R.RUN / "press").touch(); send(do="install", kind="steam", app="70", name="HL")
    rc, naps = nap("alarm", "alarm"); ok("pressing power during a check wakes it properly", naps == ["alarm:0"] and bright() == "120" and not R.TODO.exists()); (R.RUN / "press").unlink()

    send(do="install", kind="steam", app="999", name="Not mine"); R.take(R.fetch(R.load())); R.work(lambda: False)
    ok("a game you don't own fails with a reason", state(999)["state"] == "failed" and "library" in state(999)["note"])
    steam["broken"] = True; send(do="install", kind="steam", app="440", name="TF2"); R.take(R.fetch(R.load())); R.work(lambda: False); steam["broken"] = False
    ok("so does one Steam won't start", state(440)["state"] == "failed")
    send(do="install", kind="flatpak", app="org.videolan.VLC", name='V"LC'); R.take(R.fetch(R.load())); R.work(lambda: False)
    ok("apps come from Flathub and land in Steam", state("org.videolan.VLC")["state"] == "done" and "flathub org.videolan.VLC" in calls() and any("AddShortcut" in c for c in steam["asked"]))

    before = len(R.load()["jobs"])
    send(do="install", kind="flatpak", app="--help", name="x"); send(do="install", kind="steam", app="1;reboot", name="x"); send(do="install", kind="deb", app="x", name="x"); send(do="nonsense")
    urllib.request.urlopen(urllib.request.Request(f"{NT}/{TOPIC}-in", data=b"hello")).close()
    urllib.request.urlopen(urllib.request.Request(f"{NT}/{TOPIC}-in", data=R.seal(R.b64(b"x" * 32), b"in", dict(id="evil-0001", at=time.time(), do="install", kind="steam", app="5")).encode())).close()
    old = dict(id="late-0001", at=time.time() - 3 * 86400, do="install", kind="steam", app="5"); urllib.request.urlopen(urllib.request.Request(f"{NT}/{TOPIC}-in", data=R.seal(KEY, b"in", old).encode())).close()
    R.take(R.fetch(R.load())); ok("strangers, old and odd messages are ignored", len(R.load()["jobs"]) == before)
    with R.saved() as s: s["last"] = "all"
    R.take(R.fetch(R.load())); ok("a repeated message doesn't install twice", len(R.load()["jobs"]) == before and state(620)["state"] == "done")

    threading.Thread(target=d.run, daemon=True).start(); real(1); a = send(do="list"); (apps / "appmanifest_70.acf").unlink(missing_ok=True)
    ok("the phone gets the library", until(lambda: any(m["type"] == "games" for m in got())))
    g = [m for m in got() if m["type"] == "games"]; g = json.loads(zlib.decompress(R.unb64("".join(m["data"] for m in sorted(g, key=lambda m: m["part"])))))
    ok("with every name intact", g == [[1145360, "Hades", 0], [70, "Half-Life ½", 1], [620, "Portal 2", 0]])
    t = time.time(); send(do="install", kind="steam", app="400", name="Portal"); ok("awake, an install starts by itself", until(lambda: (state(400) or {}).get("state") == "done", 25)); print(f"       after {time.time() - t:.0f} s")
    raw = urllib.request.urlopen(f"{NT}/{TOPIC}-out/json?poll=1&since=all").read(); ok("the server never sees a game's name", b"Hades" not in raw and b"Portal" not in raw)
    ntfy.kill(); print("all good"); os._exit(0)
pretend() if "--serve" in sys.argv else main()

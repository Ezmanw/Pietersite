"""Install games on this handheld from a phone, also while it sleeps.

The phone and the handheld never talk directly. Both use a mailbox on an ntfy
server (https://ntfy.sh unless changed), and every message is encrypted with a
key that only the two of them have. A sleeping handheld can't be called, so it
wakes itself every so often with the screen off, looks in the mailbox, and goes
back to sleep. See `sleep_loop`.
"""
import base64, contextlib, fcntl, hashlib, json, os, pwd, re, secrets, select, signal, subprocess, sys, threading, time
import urllib.error, urllib.parse, urllib.request, zlib
from pathlib import Path

ROOT = Path(os.environ.get("PR_ROOT", "/"))            # tests point this at a pretend machine
STATE = ROOT / "var/lib/pietersite-remote"
RUN = ROOT / "run/pietersite-remote"
DARK = RUN / "dark"                                    # we turned the screen off; holds the old brightness
TODO = RUN / "handover"                                # left by the sleep loop: awake to install something
ALARM = ROOT / "sys/class/rtc/rtc0/wakealarm"
SLEEP = os.environ.get("PR_SLEEP", "/usr/lib/systemd/systemd-sleep suspend").split()
CEF = os.environ.get("PR_CEF", "http://127.0.0.1:8080")
DEFAULTS = dict(server="https://ntfy.sh", topic="", key="", user="", on=True, wake=False, froze=False, every=10, charging=5, quiet=[23, 8], battery=30, last="all", sent="")
MAX_AGE = 2 * 86400

def log(*a): print(*a, file=sys.stderr, flush=True)
def sh(*c, **k): return subprocess.run(c, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **k)

# ---- what we keep on disk
@contextlib.contextmanager
def saved():
    """Read, change and write the state as one step; the daemon and the sleep loop both use it."""
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(STATE / "lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        s = load(); before = json.dumps(s); yield s
        if json.dumps(s) != before:
            tmp = STATE / "state.new"
            with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
                f.write(json.dumps(s, indent=1)); f.flush(); os.fsync(f.fileno())
            tmp.replace(STATE / "state.json")

def load():
    s = dict(DEFAULTS, jobs=[], seen=[])
    with contextlib.suppress(FileNotFoundError, ValueError): s.update(json.loads((STATE / "state.json").read_text()))
    return s

# ---- the mailbox
def b64(b): return base64.urlsafe_b64encode(b).decode().rstrip("=")
def unb64(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def seal(key, way, obj):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    n = secrets.token_bytes(12)
    return b64(n + AESGCM(unb64(key)).encrypt(n, zlib.compress(json.dumps(obj, separators=(",", ":")).encode(), 9), b"pr1:" + way))

def unseal(key, way, text):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    raw = unb64(text)
    z = zlib.decompressobj()
    out = z.decompress(AESGCM(unb64(key)).decrypt(raw[:12], raw[12:], b"pr1:" + way), 1 << 20)
    return json.loads(out)

def post(s, obj):
    """Send to the phone. Returns False when it didn't go out; nothing depends on it."""
    try:
        r = urllib.request.Request(f"{s['server']}/{s['topic']}-out", data=seal(s["key"], b"out", obj).encode(), method="POST")
        urllib.request.urlopen(r, timeout=15).close(); return True
    except (OSError, ValueError) as e: log("could not send to the phone:", e); return False

def fetch(s, timeout=10):
    """New messages waiting for us, as raw ntfy events."""
    u = f"{s['server']}/{s['topic']}-in/json?poll=1&since={urllib.parse.quote(s['last'])}"
    with urllib.request.urlopen(u, timeout=timeout) as r: return [json.loads(l) for l in r.read(1 << 20).splitlines() if l.strip()]

ID = {"steam": re.compile(r"[1-9]\d{0,9}"), "flatpak": re.compile(r"[A-Za-z_][\w-]*(\.[A-Za-z_][\w-]*){2,}")}

def take(events):
    """File what the phone asked for. Returns the other requests, like 'list'."""
    asks = []
    with saved() as s:
        for e in events:
            if e.get("event") != "message": continue
            s["last"] = e["id"]
            try:
                m = unseal(s["key"], b"in", e["message"])
                assert isinstance(m, dict) and re.fullmatch(r"[\w-]{8,40}", m["id"]) and abs(time.time() - m["at"]) < MAX_AGE
            except Exception: log("ignored a message that isn't from the paired phone, or is too old"); continue
            if m["id"] in s["seen"]: continue
            s["seen"] = (s["seen"] + [m["id"]])[-300:]
            if m.get("do") == "install" and ID.get(m.get("kind"), re.compile(r"(?!)")).fullmatch(str(m.get("app"))):
                app = str(m["app"])
                if any(j["app"] == app and j["state"] in ("waiting", "downloading") for j in s["jobs"]): continue
                s["jobs"] = [j for j in s["jobs"] if j["app"] != app]
                s["jobs"].append(dict(id=m["id"], kind=m["kind"], app=app, name=str(m.get("name", app))[:80], state="waiting", note="", pct=0, at=int(time.time()), tries=0))
            elif m.get("do") == "cancel":
                s["jobs"] = [j for j in s["jobs"] if not (j["id"] == m.get("job") and j["state"] != "downloading")]
                asks.append("state")
            elif m.get("do") == "list": s["sent"] = ""             # `answer` sends it once Steam can be asked
            elif m.get("do") == "state": asks.append("state")
        s["jobs"] = [j for j in s["jobs"] if j["state"] in ("waiting", "downloading")] + [j for j in s["jobs"] if j["state"] in ("done", "failed")][-10:]
    return asks

def battery():
    """(percent, plugged in). Machines without a battery count as plugged in."""
    pct = [int((d / "capacity").read_text()) for d in (ROOT / "sys/class/power_supply").glob("BAT*") if (d / "capacity").exists()]
    ac = [(d / "online").read_text().strip() == "1" for d in (ROOT / "sys/class/power_supply").glob("AC*") if (d / "online").exists()]
    return (min(pct), any(ac)) if pct else (100, True)

def gap(s):
    """Minutes until the next look. Looking often costs nothing on the charger."""
    return min(int(s["every"]), int(s["charging"])) if battery()[1] else int(s["every"])

def quiet_until(s, at):
    """If `at` is in the quiet hours, when they end. Otherwise 0. A fan at night is worse than a late game."""
    a, b = s["quiet"] or (0, 0); t = time.localtime(at)
    if a == b or not (a <= t.tm_hour < b if a < b else t.tm_hour >= a or t.tm_hour < b): return 0
    end = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, b, 0, 0, 0, 0, -1))
    return end if end > at else time.mktime((t.tm_year, t.tm_mon, t.tm_mday + 1, b, 0, 0, 0, 0, -1))

def report(s=None):
    s = s or load(); pct, ac = battery()
    jobs = [{k: j[k] for k in ("id", "kind", "app", "name", "state", "note", "pct")} for j in s["jobs"]][-15:]
    return post(s, dict(type="state", at=int(time.time()), battery=pct, plugged=ac, wake=s["wake"], every=gap(s), quiet=s["quiet"], min=s["battery"], jobs=jobs))

# ---- Steam
class Steam:
    """Steam's own interface, asked through the debugging port it opens to this machine only."""
    def __init__(self, user):
        self.home = Path(os.environ.get("PR_HOME") or pwd.getpwnam(user).pw_dir) / ".steam/steam"
    def js(self, code, timeout=30):
        import websocket
        with urllib.request.urlopen(CEF + "/json", timeout=5) as r: pages = json.load(r)
        page = next((p for p in pages if p["title"] == "SharedJSContext"), None)
        if not page: raise OSError("Steam is still starting")
        ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=timeout, suppress_origin=True)
        try:
            ws.send(json.dumps(dict(id=1, method="Runtime.evaluate", params=dict(expression=code, awaitPromise=True, returnByValue=True))))
            while (m := json.loads(ws.recv())).get("id") != 1: pass
        except websocket.WebSocketException as e: raise OSError(f"Steam didn't answer ({e})")
        finally: ws.close()
        r = m.get("result", {})
        if "exceptionDetails" in r or "error" in m:
            raise RuntimeError(str(r.get("exceptionDetails", {}).get("exception", {}).get("description") or m.get("error"))[:300])
        return r["result"].get("value")
    def ready(self, wait=0):
        end = time.monotonic() + wait
        while True:
            try:
                if self.js("!!(window.appStore && appStore.allApps.length && SteamClient.Installs)", 8): return True
            except (OSError, RuntimeError): pass
            if time.monotonic() >= end: return False
            time.sleep(3)
    def games(self):
        """[id, name, installed] of every game and program in the library."""
        got = self.js("""appStore.allApps.filter(a => a.app_type === 1 || a.app_type === 2)
            .map(a => [a.appid, a.display_name, (a.local_per_client_data?.installed ?? a.installed) ? 1 : 0])""") or []
        return sorted(got, key=lambda g: str(g[1]).lower())
    def folders(self):
        d = [self.home / "steamapps"]
        with contextlib.suppress(OSError):
            d += [Path(p) / "steamapps" for p in re.findall(r'"path"\s+"([^"]+)"', (self.home / "steamapps/libraryfolders.vdf").read_text())]
        return d
    def progress(self, app):
        """None if Steam has no such install, else (finished, percent)."""
        for d in self.folders():
            try: t = (d / f"appmanifest_{app}.acf").read_text(errors="replace")
            except OSError: continue
            v = lambda k: int((re.search(rf'"{k}"\s+"(\d+)"', t) or [0, 0])[1])
            if v("StateFlags") & 4 and not v("StateFlags") & 0x402: return True, 100      # installed, no update wanted or running
            return False, min(99, v("BytesDownloaded") * 100 // max(1, v("BytesToDownload")))
        return None
    def install(self, app):
        """Go through Steam's own install window. Raises RuntimeError with something a person can act on."""
        app = int(app)
        if not self.js(f"!!appStore.GetAppOverviewByAppID({app})"): raise RuntimeError("This game isn't in your Steam library")
        self.js(f"SteamClient.Installs.OpenInstallWizard([{app}])")
        for _ in range(8):
            time.sleep(2)
            if self.progress(app): return
            with contextlib.suppress(RuntimeError): self.js("SteamClient.Installs.ContinueInstall()")
        if not self.progress(app):
            with contextlib.suppress(RuntimeError): self.js("SteamClient.Installs.CancelInstall()")
            raise RuntimeError("Steam wouldn't start it. It may be out of space, or need you to accept something on the Legion")
    def add_shortcut(self, name, flatpak):
        self.js(f"""(async () => {{
            const id = await SteamClient.Apps.AddShortcut({json.dumps(name)}, "/usr/bin/flatpak", "", "");
            SteamClient.Apps.SetShortcutName(id, {json.dumps(name)});
            SteamClient.Apps.SetShortcutLaunchOptions(id, {json.dumps("run " + flatpak)});
        }})()""")

def game_running():
    for p in (ROOT / "proc").glob("[0-9]*/cmdline"):
        with contextlib.suppress(OSError):
            if b"SteamLaunch\0AppId=" in p.read_bytes(): return True
    return False

# ---- doing the installs
def change(job, **k):
    """Update a job and tell the phone, unless nothing changed."""
    with saved() as s:
        j = next((j for j in s["jobs"] if j["id"] == job["id"]), None)
        if not j or all(j.get(a) == b for a, b in k.items()): return
        j.update(k); job.update(j)
    report()

def work(stop):
    """Run everything that's waiting. True if nothing is left to do."""
    s = load(); jobs = [j for j in s["jobs"] if j["state"] in ("waiting", "downloading")]
    if not jobs: return True
    pct, ac = battery()
    if not ac and pct < s["battery"]:
        for j in jobs: change(j, state="waiting", note=f"Waiting for the charger, the battery is at {pct}%")
        return False
    if game_running():
        for j in jobs: change(j, state="waiting", note="A game is open. This starts when you close it")
        return False
    steam = Steam(s["user"])
    for j in jobs:
        if stop(): return False
        if j["kind"] == "flatpak": flatpak(steam, j); continue
        done = steam.progress(j["app"])
        if done and done[0]: change(j, state="done", note="", pct=100); continue
        if not steam.ready(60): change(j, state="waiting", note="Steam isn't open on the Legion"); continue
        if not done:
            try: steam.install(j["app"])
            except RuntimeError as e: change(j, state="failed", note=str(e)); continue
            except OSError as e: log(e); change(j, state="waiting", note="Steam isn't answering yet"); continue
        change(j, state="downloading", note="")
    # Steam downloads them one after another; watch until all are in.
    told = 0; begun = {j["id"] for j in jobs}
    while True:
        if any(j["state"] == "waiting" and j["id"] not in begun for j in load()["jobs"]): return work(stop)
        left = [j for j in load()["jobs"] if j["kind"] == "steam" and j["state"] == "downloading"]
        if not left: break
        for j in left:
            p = steam.progress(j["app"])
            if p is None: change(j, state="failed", note="The install was cancelled on the Legion")
            elif p[0]: change(j, state="done", note="", pct=100)
            elif time.monotonic() - told > 300: change(j, pct=p[1])
        if time.monotonic() - told > 300: told = time.monotonic()
        if stop(): return False
        pct, ac = battery()
        if not ac and pct < s["battery"] and DARK.exists(): return False
        time.sleep(float(os.environ.get("PR_TICK", 5)))
    return not any(j["state"] in ("waiting", "downloading") for j in load()["jobs"])

FLATHUB = "https://flathub.org/repo/flathub.flatpakrepo"
def flatpak(steam, j):
    change(j, state="downloading", note="")
    sh("flatpak", "remote-add", "--system", "--if-not-exists", "flathub", FLATHUB)
    r = sh("flatpak", "install", "--system", "-y", "--noninteractive", "--or-update", "flathub", j["app"])
    if r.returncode: log(r.stdout); return change(j, state="failed", note=(r.stdout.strip().splitlines() or ["Flatpak failed"])[-1][:150])
    try: steam.add_shortcut(j["name"], j["app"]); note = "Added to Steam"
    except Exception as e: log("no shortcut:", e); note = "Installed. It's in the desktop's app menu"
    change(j, state="done", note=note, pct=100)

def send_games(s):
    """The library, in pieces small enough for the mailbox, if the phone hasn't got this one yet."""
    steam = Steam(s["user"])
    if not steam.ready(): return
    games = steam.games(); mark = hashlib.sha256(json.dumps(games).encode()).hexdigest()[:16]
    if not games or mark == s["sent"]: return
    text = b64(zlib.compress(json.dumps(games, separators=(",", ":"), ensure_ascii=False).encode(), 9))
    parts = [text[i:i + 2400] for i in range(0, len(text), 2400)]; v = secrets.token_hex(4)
    if all([post(s, dict(type="games", v=v, part=n, parts=len(parts), data=p)) for n, p in enumerate(parts)]):
        with saved() as st: st["sent"] = mark

# ---- screen off while we work
def panels(): return list((ROOT / "sys/class/backlight").glob("*"))
PROFILE = ROOT / "sys/firmware/acpi/platform_profile"; BOOST = ROOT / "sys/devices/system/cpu/cpufreq/boost"
def go_dark():
    """Screen off and as little power as possible, so that the fan stays still."""
    RUN.mkdir(parents=True, exist_ok=True)
    if not DARK.exists():
        was = {p.name: (p / "brightness").read_text().strip() for p in panels()}
        for f in (PROFILE, BOOST):
            with contextlib.suppress(OSError): was[f.name] = f.read_text().strip()
        DARK.write_text(json.dumps(was))
    with contextlib.suppress(OSError): BOOST.write_text("0")
    with contextlib.suppress(OSError):
        can = (PROFILE.parent / "platform_profile_choices").read_text().split()
        low = next((c for c in ("low-power", "quiet") if c in can), None)
        if low: PROFILE.write_text(low)
    stay_dark()
def stay_dark():
    for p in panels():
        for f, v in (("brightness", "0"), ("bl_power", "4")):
            with contextlib.suppress(OSError):
                if (p / f).read_text().strip() != v: (p / f).write_text(v)
def light_up():
    if not DARK.exists(): return
    try: was = json.loads(DARK.read_text())
    except ValueError: was = {}
    for f in (PROFILE, BOOST):
        with contextlib.suppress(OSError):
            if f.name in was: f.write_text(was[f.name])
    for p in panels():
        with contextlib.suppress(OSError):
            (p / "bl_power").write_text("0"); top = int((p / "max_brightness").read_text())
            v = int(was.get(p.name, 0)); (p / "brightness").write_text(str(v if v > 0 else top // 3))
    DARK.unlink(missing_ok=True)

class Buttons:
    """Notices a person. While `hold` is on, the power button is ours, so pressing it
    shows the screen instead of putting the handheld straight back to sleep."""
    def __init__(self):
        self.devs = []
        if ROOT != Path("/"): return
        import evdev
        for p in evdev.list_devices():
            with contextlib.suppress(OSError):
                d = evdev.InputDevice(p)
                if evdev.ecodes.EV_KEY in d.capabilities(): self.devs.append(d)
    def hold(self, on=True):
        for d in self.devs:
            if 116 in d.capabilities().get(1, []):           # KEY_POWER
                with contextlib.suppress(OSError): d.grab() if on else d.ungrab()
    def pressed(self, wait=0.0, power_only=False):
        if ROOT != Path("/"): time.sleep(min(wait, .05)); return (RUN / "press").exists()
        hit = False; ready, _, _ = select.select(self.devs, [], [], wait)
        for d in ready:
            try:
                for e in d.read():
                    if e.type == 1 and e.value == 1 and (e.code == 116 or not power_only): hit = True
            except OSError: self.devs.remove(d)
        return hit
    def close(self):
        self.hold(False)
        for d in self.devs: d.close()

# ---- asleep
def network(on):
    """NetworkManager thinks we sleep until systemd says otherwise. This is the call systemd's signal makes it do."""
    sh("busctl", "call", "org.freedesktop.NetworkManager", "/org/freedesktop/NetworkManager", "org.freedesktop.NetworkManager", "Sleep", "b", "false" if on else "true", timeout=10)

def wifi_off(limit=15):
    """Tell NetworkManager to sleep, and wait until Wi-Fi is really down. Sleeping with it still
    connected may be what froze a Legion Go S once. False if it stays up."""
    network(False); end = time.monotonic() + limit
    while time.monotonic() < end:
        if all((d.parent / "operstate").read_text().strip() == "down" for d in (ROOT / "sys/class/net").glob("*/wireless")): return True
        time.sleep(.3)
    return False

# A note that we're asleep. If the next start finds it, the handheld never woke up properly.
NIGHT = STATE / "asleep"
def boot(): return (ROOT / "proc/sys/kernel/random/boot_id").read_text().strip()
def after_a_freeze():
    """Stop waking ourselves if we didn't survive it last time, unless the battery simply ran out."""
    try: was, pct = NIGHT.read_text().split()
    except (OSError, ValueError): return
    if was == boot(): return
    NIGHT.unlink()
    if int(pct) > 10:
        log("the handheld didn't come back from sleep; no longer waking it")
        with saved() as s: s.update(wake=False, froze=True)

def check_mail(pressed, limit):
    """Look for installs. None when someone picked the handheld up, False when we couldn't get through."""
    end = time.monotonic() + limit
    while time.monotonic() < end:
        if pressed(): return None
        try: take(fetch(load(), 6)); return True
        except (OSError, ValueError): time.sleep(.5)
    return False

def work_waits():
    """Is there something we could do right now?"""
    s = load(); pct, ac = battery()
    todo = [j for j in s["jobs"] if j["state"] in ("waiting", "downloading") and j["tries"] < 3]
    return bool(todo) and (ac or pct >= s["battery"]) and not game_running()

def asleep():
    """Is the sleep loop running? It holds this lock, so a crash can't leave us thinking so."""
    try:
        with open(RUN / "sleeping", "w") as f: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return False
    except BlockingIOError: return True
    except OSError: return False

def sleep_loop():
    """Run by systemd-suspend.service in place of a plain suspend.

    Sleep; if it was the clock that woke us, look in the mailbox with the screen
    off and everything of the user's still frozen; sleep again. Returns when a
    person woke it, or when there is something to install (then DARK exists and
    the daemon takes over). Whatever goes wrong here, it must end asleep or awake
    like a normal suspend would."""
    s = load(); fell = 0
    if not (s["on"] and s["wake"] and s["topic"] and ALARM.exists()): return subprocess.run(SLEEP).returncode
    RUN.mkdir(parents=True, exist_ok=True)
    lock = open(RUN / "sleeping", "w"); fcntl.flock(lock, fcntl.LOCK_EX)
    again = DARK.exists(); TODO.unlink(missing_ok=True)       # again: the daemon sent us back to sleep
    if not again:
        with saved() as st:
            for j in st["jobs"]: j["tries"] = 0
    # Something was still downloading when the power button was pressed: carry on in a minute.
    soon = (300 if again else 60) if work_waits() else 0
    env = dict(os.environ, SYSTEMD_SLEEP_FREEZE_USER_SESSIONS="0")
    frozen = sh("systemctl", "freeze", "user.slice", timeout=30).returncode == 0
    keys = None; ours = False                     # ours: this wake was the clock's
    try:
        keys = Buttons()
        while True:
            due = time.time() + (soon or gap(s) * 60); soon = 0
            due = quiet_until(s, due) or due
            ALARM.write_text("0"); ALARM.write_text(str(int(due)))
            with open(NIGHT, "w") as f: f.write(f"{boot()} {battery()[0]}"); f.flush(); os.fsync(f.fileno())
            go_dark()                              # before sleeping, so a check doesn't flash the screen
            rc = subprocess.run(SLEEP, env=env).returncode
            if rc: ours = False; return rc
            ours = time.time() >= due - 2 and not keys.pressed(power_only=True)
            with contextlib.suppress(OSError): ALARM.write_text("0")
            if not ours: return 0
            stay_dark(); keys.hold(); network(True)
            got = check_mail(lambda: keys.pressed(power_only=True), 30)
            if got is None: ours = False; return 0
            if got and work_waits():
                with saved() as st:
                    for j in st["jobs"]:
                        if j["state"] in ("waiting", "downloading"): j["tries"] += 1
                TODO.touch(); return 0
            fell = 0 if got else fell + 1
            if got and any(j["state"] == "waiting" and not j["note"] for j in load()["jobs"]):
                # The phone asked for something we can't start yet: say why, once.
                work_notes()
            s = load()
            if not wifi_off(): log("Wi-Fi stays on; staying awake instead"); ours = False; return 0
            if keys.pressed(power_only=True): ours = False; return 0
            keys.hold(False)
            if fell >= 6: s["every"] = max(s["every"], 60)      # no Wi-Fi here; don't waste the battery
    except BaseException: ours = False; raise
    finally:
        if not ours: light_up()
        if keys: keys.close()
        lock.close(); NIGHT.unlink(missing_ok=True)
        if frozen: sh("systemctl", "thaw", "user.slice", timeout=30)

def work_notes():
    s = load(); pct, ac = battery()
    note = f"Waiting for the charger, the battery is at {pct}%" if not ac and pct < s["battery"] else "A game is paused on the Legion. This starts when you close it"
    with saved() as st:
        for j in st["jobs"]:
            if j["state"] == "waiting": j["note"] = note
    report()

# ---- awake
class Daemon:
    def __init__(self): self.wake = threading.Event(); self.asks = set(); self.resp = None
    def listen(self):
        """Hold the mailbox open, so that installs start at once when we're awake."""
        pause = 2
        while True:
            s = load()
            if not (s["on"] and s["topic"]): time.sleep(5); continue
            try:
                self.asks |= set(take(fetch(s, 20))); self.wake.set()
                u = f"{s['server']}/{s['topic']}-in/json?since={urllib.parse.quote(load()['last'])}"
                with urllib.request.urlopen(u, timeout=50) as r:       # ntfy says something every 45 seconds
                    pause = 2
                    for line in r:
                        if load()["topic"] != s["topic"]: break
                        e = json.loads(line)
                        if e.get("event") == "message": self.asks |= set(take([e])); self.wake.set()
            except (OSError, ValueError) as e: log("mailbox:", e); time.sleep(pause); pause = min(pause * 2, 60)
    def run(self):
        RUN.mkdir(parents=True, exist_ok=True); after_a_freeze()
        threading.Thread(target=self.listen, daemon=True).start()
        threading.Thread(target=self.answer, daemon=True).start()
        while True:
            self.wake.wait(20); self.wake.clear()
            s = load()
            if not (s["on"] and s["topic"]): continue
            if asleep(): continue
            if DARK.exists():
                if TODO.exists(): TODO.unlink(); self.dark()
                else: light_up()                   # something went wrong on the way to sleep
            elif any(j["state"] in ("waiting", "downloading") for j in s["jobs"]):
                try: work(lambda: DARK.exists() or asleep())
                except Exception as e: log("install:", repr(e))
    def answer(self):
        looked = 0                                 # new games are rare: look again every 15 minutes, or when asked
        while True:
            time.sleep(1); s = load()
            if not (s["on"] and s["topic"]) or asleep(): continue
            if self.asks: self.asks.clear(); report()
            if time.monotonic() - looked > (900 if s["sent"] else 10):
                looked = time.monotonic()
                try: send_games(s)
                except Exception as e: log("could not send the library:", e)
    def dark(self):
        """We woke ourselves to install something. Do it with the screen off, then sleep again."""
        keys = Buttons(); keys.hold(); person = threading.Event(); over = threading.Event()
        block = subprocess.Popen(["systemd-inhibit", "--what=sleep:idle:handle-power-key", "--who=Pietersite", "--why=Installing from your phone", "sleep", "infinity"])
        def watch():
            while not over.is_set() and not person.is_set():
                stay_dark()
                if keys.pressed(.5): person.set(); light_up()
        t = threading.Thread(target=watch, daemon=True); t.start()
        try:
            for _ in range(30):                    # Wi-Fi comes back a few seconds after the rest
                if person.is_set() or report(): break
                time.sleep(1)
            work(lambda: person.is_set() or bool(quiet_until(load(), time.time())))
        except Exception as e: log("install while asleep:", repr(e))
        finally:
            over.set(); t.join(); keys.close(); block.terminate(); block.wait()
        if person.is_set(): return
        # Stay marked as dark: the sleep loop puts the screen back when a person wakes it.
        sh("systemctl", "suspend", "-i"); time.sleep(8)

# ---- the command
HELP = """\
  pietersite-remote pair         show the code to scan with the phone app
  pietersite-remote status       what is set, and what is being installed
  pietersite-remote wake on      also wake up now and then while asleep, to look for installs. Off at first
  pietersite-remote every 10     minutes between checks while asleep on battery (3 to 240)
  pietersite-remote quiet 23-8   hours when it never wakes itself, or: quiet off
  pietersite-remote battery 30   don't install below this charge unless plugged in
  pietersite-remote off | on     stop or start checking
  pietersite-remote unpair       forget the phone
"""
def pair():
    user = os.environ.get("SUDO_USER") or os.environ.get("PR_USER")
    if not user and os.environ.get("PKEXEC_UID"): user = pwd.getpwuid(int(os.environ["PKEXEC_UID"])).pw_name
    if not user or user == "root": sys.exit("Run this as yourself, not as root, so we know whose Steam to use.")
    with saved() as s:
        if not s["topic"]: s.update(topic="pr" + secrets.token_hex(16), key=b64(secrets.token_bytes(32)), last="all", jobs=[], seen=[])
        s.update(user=user, on=True, sent="")
    link = "pietersite://pair?" + urllib.parse.urlencode(dict(s=s["server"], t=s["topic"], k=s["key"]))
    # Steam opens the port we need only if this file is there when it starts.
    home = Steam(user).home; flag = home / ".cef-enable-remote-debugging"
    if home.is_dir() and not flag.exists():
        flag.touch(); u = pwd.getpwnam(user); os.chown(flag, u.pw_uid, u.pw_gid); print("Restart Steam once, so that it can take installs.\n")
    subprocess.run(["qrencode", "-t", "ANSIUTF8", "-m", "2", link])
    print("Scan this with the Pietersite app. Anyone who has this code can install things here, so don't share it.\nOr paste this into the app:\n\n" + link)

def main(a):
    cmd = a[0] if a else ""
    if cmd not in ("pair", "status", "wake", "every", "quiet", "battery", "on", "off", "unpair", "daemon", "sleep"): print(HELP, end=""); return 0
    if os.geteuid() and ROOT == Path("/"): os.execvp("sudo", ["sudo", "/usr/bin/pietersite-remote", *a])
    if cmd == "sleep": return sleep_loop()
    if cmd == "daemon": signal.signal(signal.SIGTERM, lambda *_: (light_up(), os._exit(0))); return Daemon().run()
    if cmd == "pair": return pair()
    if cmd in ("every", "battery"):
        lo, hi = (3, 240) if cmd == "every" else (5, 100)
        if len(a) != 2 or not a[1].isdigit() or not lo <= int(a[1]) <= hi: sys.exit(f"Give a number from {lo} to {hi}.")
        with saved() as s: s[cmd] = int(a[1])
    elif cmd == "quiet":
        m = re.fullmatch(r"(\d{1,2})-(\d{1,2})", a[1]) if len(a) == 2 else None
        if a[1:] != ["off"] and not (m and int(m[1]) < 24 and int(m[2]) < 24): sys.exit("Give two hours like 23-8, or: quiet off")
        with saved() as s: s["quiet"] = [int(m[1]), int(m[2])] if m else None
    elif cmd in ("on", "off"):
        with saved() as s: s["on"] = cmd == "on"
    elif cmd == "wake":
        if a[1:] not in (["on"], ["off"]): sys.exit("Say on or off: pietersite-remote wake on")
        with saved() as s: s.update(wake=a[1] == "on", froze=False)
    elif cmd == "unpair":
        with saved() as s: s.update(topic="", key="", jobs=[], seen=[], last="all")
    s = load()
    if not s["topic"]: print("Not paired with a phone. Run: pietersite-remote pair"); return 0
    print(f"{'On' if s['on'] else 'Off'}. It needs {s['battery']}% battery or a charger to install.")
    if s["froze"]: print("It stopped waking itself, because the last time it didn't come back from sleep. To try again: pietersite-remote wake on")
    elif not s["wake"]: print("It doesn't wake itself to look for installs. To let it: pietersite-remote wake on")
    else: print(f"While asleep it looks every {s['every']} minutes, {min(s['every'], s['charging'])} on the charger.")
    if s["wake"] and s["quiet"]: print(f"It never wakes itself between {s['quiet'][0]}:00 and {s['quiet'][1]}:00.")
    for j in s["jobs"]: print(f"  {j['name']}: {j['state']}{' %d%%' % j['pct'] if j['state'] == 'downloading' else ''}{'. ' + j['note'] if j['note'] else ''}")
    return 0

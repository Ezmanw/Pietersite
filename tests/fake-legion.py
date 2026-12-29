#!/usr/bin/env python3
"""Runs as root inside a test VM. Plugs in a pretend Legion Go S controller
(same USB ID, interfaces and reports as the real one, over the kernel's dummy
USB bus), uses its buttons and gyro, and checks what the virtual Steam Deck
controller says. The report layout is from InputPlumber's own Go S driver."""
import glob, os, select, struct, subprocess, sys, threading, time
from pathlib import Path

def sh(c, check=True): return subprocess.run(c, shell=True, check=check, text=True, capture_output=True).stdout
def report(rid, size, out=None):          # a plain vendor-defined HID report
    d = b"\x06\x00\xff\x09\x01\xa1\x01"
    for r, n in rid: d += (bytes([0x85, r]) if r else b"") + b"\x09\x01\x15\x00\x26\xff\x00\x75\x08" + bytes([0x95, n]) + b"\x81\x02"
    if out: d += bytes([0x85, out[0]]) + b"\x09\x02\x95" + bytes([out[1]]) + b"\x91\x02"
    return d + b"\xc0"
# The real one has seven interfaces. Linux can only fake four HID ones, so the ones that
# don't matter here are serial ports, which take two numbers each: 0-1, [2], 3-4, [5], [6].
ORDER = ["acm.a", "hid.2", "acm.b", "hid.5", "hid.6"]
IFACES = {2: (report([(0x31, 9)], 10), 10), 5: (report([(1, 8), (2, 8)], 9), 9), 6: (report([(0, 32)], 32), 32)}
NODE = {2: 0, 5: 1, 6: 2}      # which /dev/hidgN each one is

def plug_in():
    for m in ("libcomposite", "dummy_hcd", "usb_f_hid", "usb_f_acm", "uhid"): sh(f"modprobe {m}")
    sh("mountpoint -q /sys/kernel/config || mount -t configfs none /sys/kernel/config")
    g = Path("/sys/kernel/config/usb_gadget/legion"); g.mkdir()
    (g / "idVendor").write_text("0x1a86"); (g / "idProduct").write_text("0xe310"); (g / "bcdUSB").write_text("0x0200")
    st = g / "strings/0x409"; st.mkdir(parents=True, exist_ok=True); (st / "manufacturer").write_text("wch.cn"); (st / "product").write_text("Legion Go S")
    c = g / "configs/c.1"; c.mkdir(parents=True)
    for name in ORDER:
        f = g / f"functions/{name}"; f.mkdir(parents=True)
        if name.startswith("hid"):
            d, n = IFACES[int(name[4:])]; (f / "report_length").write_text(str(n)); (f / "report_desc").write_bytes(d)
            if (f / "no_out_endpoint").exists(): (f / "no_out_endpoint").write_text("1")
        (c / name).symlink_to(f)
    (g / "UDC").write_text(os.listdir("/sys/class/udc")[0]); time.sleep(2)

state = {"pad": bytearray(32), "gyro": (0, 0, 0), "touch": (0, 0, 0)}      # touch: finger down, x, y
def send(i, make):
    fd = os.open(f"/dev/hidg{NODE[i]}", os.O_RDWR | os.O_NONBLOCK)
    while True:
        try: os.write(fd, make())
        except (BlockingIOError, OSError): pass
        time.sleep(.008)

def deck_node():
    for h in glob.glob("/sys/class/hidraw/*"):
        if "28DE" in Path(h, "device/uevent").read_text().upper(): return "/dev/" + os.path.basename(h)

def bit(b, n): return bool(b[n // 8] & (0x80 >> (n % 8)))
seen = {}
def watch(node):
    fd = os.open(node, os.O_RDWR)
    while True:
        b = os.read(fd, 64)
        if len(b) == 64 and b[2] == 9: seen["last"] = b

def main():
    print("machine:", Path("/sys/class/dmi/id/sys_vendor").read_text().strip(), Path("/sys/class/dmi/id/product_name").read_text().strip())
    # The pretend pad can't answer the settings driver, so leave that one out here.
    Path("/run/modprobe.d").mkdir(exist_ok=True); Path("/run/modprobe.d/test.conf").write_text("install hid-lenovo-go-s /bin/true\n")
    plug_in()
    threading.Thread(target=send, args=(6, lambda: bytes(state["pad"])), daemon=True).start()
    threading.Thread(target=send, args=(5, lambda: struct.pack("<BBBhhh", 2, 0, 0, *state["gyro"])), daemon=True).start()
    # In "absolute" mode, which udev asks the real one for: report 0x31, finger down, x, y, time, count, click
    threading.Thread(target=send, args=(2, lambda: struct.pack("<BBHHHBB", 0x31, 3 if state["touch"][0] else 0, *state["touch"][1:], 0, state["touch"][0], 0)), daemon=True).start()
    for _ in range(90):
        node = deck_node()
        if node: break
        time.sleep(1)
    print("inputplumber:", sh("systemctl is-active inputplumber", check=False).strip(), "| virtual Deck controller:", node)
    if not node: print(sh("journalctl -u inputplumber --no-pager | tail -n 40; ls -l /dev/hidraw*", check=False)); return 1
    threading.Thread(target=watch, args=(node,), daemon=True).start(); time.sleep(2)
    bad = 0
    # name on the Legion, byte and bit it sets, name on the Deck, bit it should set
    for name, byte, mask, deck, want in (("A", 1, 0x01, "A", 64), ("back button Y1", 2, 0x01, "L4", 110), ("back button Y2", 2, 0x02, "R4", 109),
                                         ("Legion button", 0, 0x01, "Steam", 74), ("quick menu button", 0, 0x02, "...", 117)):
        off = "last" in seen and not bit(seen["last"], want)
        state["pad"][byte] = mask; time.sleep(1); on = "last" in seen and bit(seen["last"], want)
        state["pad"][byte] = 0; time.sleep(1); back = "last" in seen and not bit(seen["last"], want)
        ok = off and on and back; bad += not ok; print(("ok  " if ok else "FAIL"), name, "->", deck, "" if ok else (off, on, back))
    gyro = lambda: struct.unpack_from("<hhh", seen.get("last", bytes(64)), 30)
    still = gyro()
    for n, axis in enumerate("xyz"):
        v = [0, 0, 0]; v[n] = 900; state["gyro"] = tuple(v); time.sleep(1); moved = gyro(); state["gyro"] = (0, 0, 0); time.sleep(.5)
        want = [0, 0, 0]; want[n] = -1475      # all three negated, as SteamOS sends them for a Go S
        ok = all(abs(m - w) < 10 for m, w in zip(moved, want)) and max(map(abs, still)) < 50; bad += not ok; print(("ok  " if ok else "FAIL"), f"gyro {axis}: {still} -> {moved}")
    where = lambda: (bit(seen.get("last", bytes(64)), 83), struct.unpack_from("<hh", seen.get("last", bytes(64)), 20))
    before = where(); state["touch"] = (1, 60, 60); time.sleep(.6); a = where(); state["touch"] = (1, 340, 340); time.sleep(.6); b = where(); state["touch"] = (0, 340, 340); time.sleep(.6); after = where()
    ok = not before[0] and a[0] and b[0] and not after[0] and abs(b[1][0] - a[1][0]) > 5000 and abs(b[1][1] - a[1][1]) > 5000; bad += not ok
    print(("ok  " if ok else "FAIL"), "trackpad -> right trackpad:", a, "->", b, "" if ok else (before, after))
    # Games must not see the original as well, or every press counts twice.
    real = ["/dev/" + os.path.basename(h) for h in glob.glob("/sys/class/hidraw/*") if "1A86" in Path(h, "device/uevent").read_text().upper()]
    ok = len(real) == 3 and all(os.stat(d).st_mode & 0o777 == 0 for d in real); bad += not ok
    print(("ok  " if ok else "FAIL"), "original controller is hidden", "" if ok else [(d, oct(os.stat(d).st_mode)) for d in real])
    # Valve's settings service: does it start, and does it know what it is running on?
    sh("systemctl start user@0", check=False); time.sleep(4)
    who = sh("busctl --user -M root@ get-property com.steampowered.SteamOSManager1 /com/steampowered/SteamOSManager1 com.steampowered.SteamOSManager1.Manager2 DeviceModel 2>&1", check=False).strip()
    up = sh("systemctl is-active steamos-manager", check=False).strip(); ok = up == "active" and "legion_go_s" in who; bad += not ok
    print(("ok  " if ok else "FAIL"), "SteamOS Manager:", up, who)
    if not ok: print(sh("journalctl -b --no-pager | grep -i steamos-manager | tail -n 25; busctl --user -M root@ introspect com.steampowered.SteamOSManager1 /com/steampowered/SteamOSManager1 | head -60", check=False))
    ppd = sh("systemctl start power-profiles-daemon; systemctl is-active power-profiles-daemon", check=False).strip(); ok = ppd != "active"; bad += not ok
    print(("ok  " if ok else "FAIL"), "nothing else sets the power profile:", ppd)
    want = {"vm.swappiness": "180", "kernel.split_lock_mitigate": "0", "vm.max_map_count": "2147483642", "net.ipv4.tcp_fin_timeout": "5", "kernel.sched_cfs_bandwidth_slice_us": "3000"}
    off = {k: v for k in want if (v := sh(f"sysctl -n {k}", check=False).strip()) != want[k]}; bad += bool(off)
    print("FAIL" if off else "ok  ", "tuning is applied", off or "")
    if bad: print(sh("journalctl -u inputplumber --no-pager | tail -n 40", check=False))
    return bad

try: r = main()
except Exception as e: import traceback; traceback.print_exc(); r = 1
print("LEGION-CONTROLS-" + ("BROKEN" if r else "WORK"), flush=True)

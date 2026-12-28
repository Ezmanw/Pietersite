#!/usr/bin/env python3
"""Drive a test VM.   vm.py start DIR [--iso FILE] [--sd FILE] [--secure] [--show]  |  shot DIR out.png  |  keys DIR down ret a:text  |  stop DIR"""
import json, os, socket, subprocess, sys, time
from pathlib import Path

def qmp(d, *cmds):
    s = socket.socket(socket.AF_UNIX); s.connect(str(d / "qmp")); f = s.makefile("rw"); f.readline()
    r = None
    for c, a in [("qmp_capabilities", {})] + list(cmds):
        if c == "sleep": time.sleep(a); continue
        f.write(json.dumps({"execute": c, "arguments": a}) + "\n"); f.flush()
        while True:
            r = json.loads(f.readline())
            if "return" in r or "error" in r: break
        if "error" in r: sys.exit(r["error"]["desc"])
    return r

def start(d, args):
    d.mkdir(parents=True, exist_ok=True)
    disk = d / "disk.qcow2"
    if not disk.exists(): subprocess.run(["qemu-img", "create", "-qf", "qcow2", disk, "64G"], check=True)
    sec = "--secure" in args; vars_ = d / ("vars-sb.fd" if sec else "vars.fd")
    if not vars_.exists(): vars_.write_bytes(Path("/usr/share/OVMF/OVMF_VARS_4M.ms.fd" if sec else "/usr/share/OVMF/OVMF_VARS_4M.fd").read_bytes())
    code = "/usr/share/OVMF/OVMF_CODE_4M.secboot.fd" if sec else "/usr/share/OVMF/OVMF_CODE_4M.fd"
    kvm = os.access("/dev/kvm", os.W_OK)
    c = ["qemu-system-x86_64", "-machine", "q35" + (",smm=on" if sec else ""), "-m", "6G", "-smp", "4",
         *(["-enable-kvm", "-cpu", "host"] if kvm else ["-accel", "tcg,thread=multi,tb-size=1024", "-cpu", "max"]),
         "-drive", f"if=pflash,format=raw,readonly=on,file={code}", "-drive", f"if=pflash,format=raw,file={vars_}",
         "-drive", f"file={disk},if=none,id=d,cache=unsafe", "-device", "nvme,drive=d,serial=pietersite,bootindex=2",
         "-device", "virtio-vga,xres=1920,yres=1200", "-device", "qemu-xhci", "-device", "usb-kbd", "-device", "usb-tablet",
         "-nic", "user,model=virtio-net-pci", "-device", "virtio-rng-pci", "-audiodev", f"wav,id=a,path={d}/audio.wav", "-device", "ich9-intel-hda", "-device", "hda-output,audiodev=a",
         "-display", "gtk" if "--show" in args else "none", "-serial", f"file:{d}/serial.log", "-qmp", f"unix:{d}/qmp,server,nowait", "-daemonize"]
    if "--iso" in args: c += ["-drive", f"file={args[args.index('--iso')+1]},if=none,id=u,format=raw,readonly=on", "-device", "usb-storage,drive=u,bootindex=1"]
    if "--sd" in args: c += ["-device", "sdhci-pci", "-drive", f"file={args[args.index('--sd')+1]},if=none,id=sd,format=raw", "-device", "sd-card,drive=sd"]
    subprocess.run(list(map(str, c)), check=True)

NAMES = {" ": "spc", ".": "dot", "-": "minus", "/": "slash", "=": "equal", ";": "semicolon", ",": "comma", "'": "apostrophe"}
SHIFT = {"!": "1", "|": "backslash", ">": "dot", "_": "minus", "&": "7", "*": "8", '"': "apostrophe", ":": "semicolon", "$": "4", "(": "9", ")": "0", "~": "grave_accent", "?": "slash"}
def keys(d, ks):
    cmds = []
    def press(*q): cmds.extend([("send-key", {"keys": [{"type": "qcode", "data": x} for x in q], "hold-time": 60}), ("sleep", .16)])
    for k in ks:
        if k.startswith("a:"):
            for ch in k[2:]:
                if ch in SHIFT: press("shift", SHIFT[ch])
                elif ch.isupper(): press("shift", ch.lower())
                else: press(NAMES.get(ch, ch))
        elif k.startswith("hold:"):
            cmds += [("send-key", {"keys": [{"type": "qcode", "data": k.split(":")[1]}], "hold-time": int(k.split(":")[2])}), ("sleep", int(k.split(":")[2]) / 1000)]
        elif k.startswith("wait:"): cmds.append(("sleep", float(k[5:])))
        else: press(*k.split("+")); cmds.append(("sleep", .5))
    qmp(d, *cmds)

d = Path(sys.argv[2]).resolve(); a = sys.argv[3:]
match sys.argv[1]:
    case "start": start(d, a)
    case "shot": qmp(d, ("screendump", {"filename": str(Path(a[0]).resolve()), "format": "png"}))
    case "keys": keys(d, a)
    case "stop": qmp(d, ("quit", {}))

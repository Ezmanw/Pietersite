#!/usr/bin/env python3
"""Can a message from the internet wake this handheld? Run on a real one: sudo python3 wake-test.py

It sleeps twice, for up to two minutes each, with the clock set to wake it whatever happens:
  1. the Wi-Fi card is told to wake for a server that never writes. It should sleep until the clock.
  2. the card is told to wake for ntfy.sh, which sends a few bytes every 45 seconds on an open connection.
     If the card works, that wakes it early.
Everything is put back at the end, and nothing is saved.
"""
import glob, os, re, socket, ssl, subprocess, sys, time
from pathlib import Path

HOST, NAP = "ntfy.sh", 110
def sh(*c): return subprocess.run(c, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
def die(m): sys.exit("\n" + m)

def pattern(ip, port, mine):
    """The start of an Ethernet frame carrying TCP over IPv4 from that server to our connection. '-' is anything."""
    b = ["-"] * 38
    b[12:14] = ["08", "00"]; b[23] = "06"; b[26:30] = [f"{int(x):02x}" for x in ip.split(".")]
    b[34:36] = [f"{port >> 8:02x}", f"{port & 255:02x}"]; b[36:38] = [f"{mine >> 8:02x}", f"{mine & 255:02x}"]
    return ":".join(b)

def listen():
    ip = socket.getaddrinfo(HOST, 443, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
    s = ssl.create_default_context().wrap_socket(socket.create_connection((ip, 443), timeout=20), server_hostname=HOST)
    s.sendall(f"GET /pietersite-wake-test-{os.urandom(8).hex()}/json HTTP/1.1\r\nHost: {HOST}\r\n\r\n".encode())
    # Read everything it says at first, or the tail of it would wake us at once.
    s.settimeout(3)
    try:
        while s.recv(4096): pass
    except TimeoutError: pass
    return s, ip, s.getsockname()[1]

def main():
    if os.geteuid(): die("Run it with sudo.")
    wifi = [Path(p).parent.name for p in glob.glob("/sys/class/net/*/wireless")]
    if not wifi: die("No Wi-Fi found.")
    dev = wifi[0]; card = Path(f"/sys/class/net/{dev}/device/power/wakeup"); alarm = Path("/sys/class/rtc/rtc0/wakealarm")
    if not sh("sh", "-c", "command -v iw").stdout.strip():
        print("Installing iw, which sets up the Wi-Fi card..."); r = sh("apt-get", "install", "-y", "iw")
        if r.returncode: die("Could not install iw:\n" + r.stdout[-500:])
    phy = "phy" + re.search(r"wiphy (\d+)", sh("iw", "dev", dev, "info").stdout)[1]
    had = card.read_text().strip() if card.exists() else None

    def nap(what, spot):
        r = sh("iw", "phy", phy, "wowlan", "enable", "patterns", spot)
        if r.returncode: die("The Wi-Fi card refused: " + r.stdout.strip())
        alarm.write_text("0"); alarm.write_text(f"+{NAP}")
        t = time.clock_gettime(time.CLOCK_BOOTTIME); m = time.monotonic()
        r = sh("/usr/lib/systemd/systemd-sleep", "suspend")
        gone = time.clock_gettime(time.CLOCK_BOOTTIME) - t; slept = gone - (time.monotonic() - m)
        alarm.write_text("0")
        if r.returncode: die("It couldn't sleep: " + r.stdout.strip())
        link = "still connected" if "Connected to" in sh("iw", "dev", dev, "link").stdout else "disconnected"
        print(f"  {what}: slept {slept:.0f} s of {NAP}, Wi-Fi {link}", flush=True); time.sleep(8)
        return slept

    print("Save your work. This sleeps twice, about 2 minutes each. Don't touch anything until it says Result.\nStarting in 10 seconds, Ctrl+C to stop."); time.sleep(10)
    try:
        if had: card.write_text("enabled")
        # 192.0.2.1 is reserved for examples: nothing is ever sent from it.
        quiet = nap("1. told to ignore everything", pattern("192.0.2.1", 443, 1))
        s, ip, mine = listen(); rang = nap("2. told to wake for the server ", pattern(ip, 443, mine)); s.close()
    finally:
        sh("iw", "phy", phy, "wowlan", "disable"); alarm.write_text("0")
        if had: card.write_text(had)
    asleep = quiet > NAP - 15
    print("\nResult: " + ("YES, a message woke it early." if asleep and rang < NAP - 30 else
          "NO, the message didn't wake it." if asleep else "UNCLEAR, something else kept waking it."))
    print("Copy the lines above to Claude.")

if __name__ == "__main__": main()

import os
from pathlib import Path
import re
import struct
import subprocess
import time
import xml.etree.ElementTree as ET
import zlib

EVIDENCE = Path("evidence")
PACKAGE = "com.fitoscan.ai"
PROVIDER = "com.google.android.documentsui"
COLORS = [(193, 35, 155), (31, 188, 215), (228, 104, 28), (75, 46, 217), (172, 194, 35)]
DUMP = "/data/local/tmp/fitoscan-window.xml"

def adb(*args):
    run = subprocess.run(["adb", *args], capture_output=True, timeout=45)
    if run.returncode:
        raise RuntimeError(f"adb {args}: {run.stderr.decode(errors='replace')}")
    return run.stdout

def shell(*args):
    return adb("shell", *args)

def snapshot():
    shell("uiautomator", "dump", DUMP)
    xml = adb("exec-out", "cat", DUMP)
    (EVIDENCE / "last-window.xml").write_bytes(xml)
    return list(ET.fromstring(xml).iter("node"))

def value(node):
    return " ".join(node.get(k, "") for k in ("text", "content-desc")).strip()

def wait_for(match, description):
    last = []
    for _ in range(7):
        last = snapshot()
        found = next((n for n in last if match(n)), None)
        if found is not None:
            return found
        time.sleep(0.6)
    raise AssertionError(f"{description}: missing. Visible labels: {[value(n) for n in last if value(n)]}")

def tap(node, long=False):
    x1, y1, x2, y2 = map(int, re.findall(r"\d+", node.get("bounds", "")))
    assert x2 > x1 and y2 > y1, node.attrib
    x, y = str((x1 + x2) // 2), str((y1 + y2) // 2)
    if long:
        shell("input", "swipe", x, y, x, y, "800")
    else:
        shell("input", "tap", x, y)

def label(text, exact=False, package=None):
    return wait_for(
        lambda n: (package is None or n.get("package") == package)
        and (value(n).casefold() == text.casefold() if exact else text.casefold() in value(n).casefold()),
        text,
    )

def result(case):
    print(f"PASS {case}", flush=True)
    with (EVIDENCE / "result.txt").open("a") as stream:
        stream.write(f"PASS {case}\n")

def fixture(number):
    width, height = 96, 72
    color = bytes(COLORS[number - 1])
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    image = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    image += chunk(b"IDAT", zlib.compress((b"\x00" + color * width) * height)) + chunk(b"IEND", b"")
    path = Path(os.environ["RUNNER_TEMP"]) / f"FitoTest-{number:02}.png"
    path.write_bytes(image)
    return path

def verify(count):
    wait_for(lambda n: n.get("package") == PACKAGE and value(n) == f"Fotografii selectate: {count}/4", f"counter {count}/4")
    button = label("ANALIZEAZĂ PLANTA", package=PACKAGE)
    assert button.get("enabled") == str(count != 0).lower(), button.attrib

def verify_previews(numbers):
    data = adb("exec-out", "screencap")
    width, height, pixel_format = struct.unpack_from("<III", data)
    assert pixel_format in (1, 2), pixel_format
    pixel_bytes = width * height * 4
    assert len(data) - pixel_bytes in (12, 16), (width, height, len(data))
    pixels = data[-pixel_bytes:]
    for number in numbers:
        assert pixels.count(bytes(COLORS[number - 1])) >= 1500, f"Preview for fixture {number} missing"

def open_picker():
    tap(label("Alege din galerie", package=PACKAGE))
    picker = wait_for(lambda n: "documentsui" in n.get("package", ""), "system DocumentsUI")
    global PROVIDER
    PROVIDER = picker.get("package")
    nodes = snapshot()
    if not any("FitoTest-01" in value(n) for n in nodes):
        tap(wait_for(lambda n: "show roots" in value(n).casefold()
                     or "open navigation drawer" in value(n).casefold(), "DocumentsUI navigation"))
        tap(label("Downloads", exact=True, package=PROVIDER))
    label("FitoTest-01", package=PROVIDER)

def select(numbers):
    open_picker()
    first, *other = numbers
    tap(label(f"FitoTest-{first:02}", package=PROVIDER), long=bool(other))
    if other:
        for number in other:
            tap(label(f"FitoTest-{number:02}", package=PROVIDER))
        tap(wait_for(lambda n: n.get("package") == PROVIDER
                     and (value(n).casefold() == "open"
                          or n.get("resource-id", "").endswith(":id/action_menu_select")),
                     "Open selected images"))

def clear():
    tap(label("Șterge toate fotografiile", package=PACKAGE))
    verify(0)

EVIDENCE.mkdir(exist_ok=True)
# The API 26 test emulator needs a system UID for the protected broadcast.
adb("root")
adb("wait-for-device")
assert shell("id", "-u").strip() == b"0", "API 26 emulator did not enable root ADB"
shell("settings", "put", "global", "airplane_mode_on", "1")
shell("am", "broadcast", "-a", "android.intent.action.AIRPLANE_MODE", "--ez", "state", "true")
shell("svc", "wifi", "disable")
shell("svc", "data", "disable")
shell("wm", "size", "900x1500")
shell("wm", "density", "200")
shell("mkdir", "-p", "/sdcard/Download")
for i in range(1, 6):
    image = fixture(i)
    path = f"/sdcard/Download/{image.name}"
    adb("push", str(image), path)
    shell("am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", f"file://{path}")
shell("am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity")
tap(label("SCANEAZĂ PLANTA", package=PACKAGE))
verify(0)
for count in range(1, 5):
    numbers = list(range(1, count + 1))
    select(numbers)
    verify(count)
    verify_previews(numbers)
    result(f"select-{count}-with-visible-previews")
    clear()
select([1, 2, 3, 4, 5])
verify(4)
tap(label("Alege din galerie", package=PACKAGE))
verify(4)
result("limit-five-and-full-picker-block")
clear()
select([1, 2])
select([3, 4, 5])
verify(4)
verify_previews([1, 2])
result("limit-with-two-existing")
clear()
select([1])
select([1, 2])
verify(2)
verify_previews([1, 2])
result("duplicate-across-selections")
open_picker()
shell("input", "keyevent", "BACK")
verify(2)
result("cancel-with-images")
clear()
open_picker()
shell("input", "keyevent", "BACK")
verify(0)
result("cancel-empty")
select([1, 2, 3, 4])
tap(label("Elimină", package=PACKAGE))
verify(3)
select([1])
verify(4)
verify_previews([1, 2, 3, 4])
result("remove-one-and-readd")
assert shell("settings", "get", "global", "airplane_mode_on").strip() == b"1"
result("airplane-mode")

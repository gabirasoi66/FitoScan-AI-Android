"""Exercise the real external camera on a CI emulator; do not mock a PASS."""
import re
import time
from pathlib import Path
import importlib.util
spec = importlib.util.spec_from_file_location("gallery", Path(__file__).with_name("gallery-acceptance.py"))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
g.EVIDENCE = Path("evidence/camera")
g.EVIDENCE.mkdir(parents=True, exist_ok=True)

def files():
    return set(g.shell("run-as", g.PACKAGE, "ls", "-1", "cache/camera").decode().splitlines())

def camera_open():
    g.tap(g.label("Fotografiază", package=g.PACKAGE))
    def is_camera(n):
        p = n.get("package", "")
        return p != g.PACKAGE and "camera" in p.lower() and "permissioncontroller" not in p
    node = g.wait_for(is_camera, "external camera application")
    return node.get("package")

def screen(name):
    (g.EVIDENCE / name).write_bytes(g.adb("exec-out", "screencap", "-p"))

# Reset only the test emulator's app data and exercise the real UI.
g.shell("pm", "clear", g.PACKAGE)
g.shell("am", "start", "-W", "-n", f"{g.PACKAGE}/com.fitoscan.ai.MainActivity")
g.tap(g.label("SCANEAZĂ PLANTA", package=g.PACKAGE))
g.verify(0)
camera = camera_open()
screen("camera-open.png")
g.result("delegated-camera-open")
g.shell("input", "keyevent", "BACK")
g.verify(0)
assert not files(), "Cancelled capture left a file"
g.result("camera-cancel-cleans-pending-file")

camera = camera_open()
def shutter(n):
    v = g.value(n).casefold()
    rid = n.get("resource-id", "").casefold()
    return n.get("package") == camera and (rid.endswith((":id/shutter_button", ":id/shutter", ":id/capture_button")) or v in ("take photo", "take picture", "shutter", "capture"))
g.tap(g.wait_for(shutter, "camera shutter"))
def confirmation(n):
    v = g.value(n).casefold()
    rid = n.get("resource-id", "").casefold()
    return n.get("package") == camera and (rid.endswith((":id/done_button", ":id/btn_done", ":id/confirm_button", ":id/accept_button")) or v in ("done", "ok", "use photo", "accept", "save"))
# Some camera handlers return immediately; others show a confirmation UI.
for _ in range(10):
    nodes = g.snapshot()
    if any(n.get("package") == g.PACKAGE and g.value(n) == "Fotografii selectate: 1/4" for n in nodes):
        break
    node = next((n for n in nodes if confirmation(n)), None)
    if node is not None:
        g.tap(node)
        break
    time.sleep(0.6)
g.verify(1)
stored = files()
assert len(stored) == 1, stored
name = next(iter(stored))
assert re.fullmatch(r"fitoscan_[A-Za-z0-9_-]+\.jpg", name), name
jpeg = g.adb("exec-out", "run-as", g.PACKAGE, "cat", f"cache/camera/{name}")
assert len(jpeg) > 4 and jpeg.startswith(b"\xff\xd8") and jpeg.endswith(b"\xff\xd9"), "Camera output is not a complete JPEG"
screen("camera-return.png")
g.result("camera-capture-jpeg-and-counter")
g.select([1, 2, 3])
g.verify(4)
g.tap(g.label("Fotografiază", package=g.PACKAGE))
g.verify(4)
g.result("mixed-camera-gallery-limit")

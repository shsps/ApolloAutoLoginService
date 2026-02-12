import subprocess
import shlex
import time
import xml.etree.ElementTree as ET

class adb_utils:
    def __init__(self, config):
        self.SERIAL = config.get("serial", "127.0.0.1:5555")
        self.PKG = config["app"]["package"]
        self.ACT = config["app"].get("activity", "")
        self.SELECTORS = config["selectors"]              # 保序字典（Python 3.7+）
        self.INPUT_METHOD = (config.get("input_method", "adbkeyboard") or "adbkeyboard").lower()

    def _run(self, args):
        if isinstance(args, str):
            args = shlex.split(args)
        return subprocess.run(args, capture_output=True, text=True)
    
    def adb(self, args):
        if isinstance(args, str):
            args = shlex.split(args)
        if self.SERIAL is None:
            raise Exception("SERIAL is null")
        print("adb", *args)
        return self._run(["adb", "-s", self.SERIAL, *args])
    
    def sh(self, cmd):
        return self.adb(["shell", cmd])

    def adb_connect_if_needed(self):
        # 對於 127.0.0.1:5555 類型才需 connect；emulator-xxxx 不需要
        if self.SERIAL.startswith("127.0.0.1"):
            self._run(["adb", "connect", self.SERIAL])
    
    def launch_app(self):
        if self.PKG:
            if self.ACT:
                self.sh(f"am start -n {self.PKG}/{self.ACT}")
            else:
                self.sh(f"monkey -p {self.PKG} -c android.intent.category.LAUNCHER 1")
    
    def disable_animations(self):
        self.sh("settings put global window_animation_scale 0")
        self.sh("settings put global transition_animation_scale 0")
        self.sh("settings put global animator_duration_scale 0")
    
    def set_adb_keyboard_if_needed(self):
        if self.INPUT_METHOD == "adbkeyboard":
            self.sh("ime set com.android.adbkeyboard/.AdbIME")
    
    def input_text(self, txt):
        time.sleep(1)
        if self.INPUT_METHOD == "adbkeyboard":
            # 支援中文/空白/符號
            self.sh(f"am broadcast -a ADB_INPUT_TEXT --es msg {shlex.quote(txt)}")
        else:
            # 僅 ASCII；空白要用 %s
            safe = txt.replace(" ", "%s")
            self.sh(f"input text {safe}")

    def input_key_event(self, keycode):
        if keycode is None:
            raise ValueError("keycode is null")
        if keycode < 0 or keycode > 10000:
            raise ValueError("keycode is out of range")
        self.sh(f"am broadcast -a ADB_INPUT_CODE --ei code {keycode}")
    
    def tap(self, x, y):
        self.sh(f"input tap {int(x)} {int(y)}")
    
    def swipe(self, x1, y1, x2, y2, ms=300):
        self.sh(f"input swipe {int(x1)} {int(y1)} {int(x2)} {int(y2)} {int(ms)}")

    def capture_screen_texts(self):
        self.adb("shell uiautomator dump")
        self.adb("pull /sdcard/window_dump.xml window_dump.xml")

        tree = ET.parse("window_dump.xml")
        root = tree.getroot()
        texts = []
        for n in root.iter():
            t = n.attrib.get("text", "")
            d = n.attrib.get("content-desc", "")
            if t.strip():
                texts.append(t.strip())
            if d.strip():
                texts.append(d.strip())

        return texts

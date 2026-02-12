import json
import time
import re
from datetime import datetime, time as dtime, timedelta
import encrypt_utils
from adb_utils import adb_utils

class step_controller:
    def __init__(self, acc, cfg, adb: adb_utils):
        self._placeholder_pattern = re.compile(r"\{([^\{\}]+)\}")
        self.ACC = acc
        self.CFG = cfg
        self.adb = adb

    def _sleep_ms(self, ms):
        if ms:
            time.sleep(int(ms) / 1000.0)
 
    def init_adb(self):
        # 環境準備一次即可
        if hasattr(self.adb, "adb_connect_if_needed"):
            self.adb.adb_connect_if_needed()
        if hasattr(self.adb, "disable_animations"):
            self.adb.disable_animations()
        if hasattr(self.adb, "launch_app"):
            self.adb.launch_app()
        if hasattr(self.adb, "set_adb_keyboard_if_needed"):
            self.adb.set_adb_keyboard_if_needed()
    
    def render_text_with_profile(self, template: str, profile: dict, need_to_decrypt: bool = False) -> str:
        """
        將 template 內的 {var} 以 profile['var'] 替換。
        - 未提供的變數：預設報錯（避免誤把敏感字串打出去）。
        若你想改成保留原樣或替換成空字串，可調整下面的行為。
        """
        def repl(m):
            key = m.group(1)
            if key in profile:
                if need_to_decrypt == True:
                    return encrypt_utils.decrypt(str(profile[key]))
                else:
                    return str(profile[key])
            # 允許常見別名
            alias_map = {
                "user": "account",
                "username": "account",
                "pwd": "password",
            }
            if key in alias_map and alias_map[key] in profile:
                if need_to_decrypt == True:
                    return encrypt_utils.decrypt(profile[alias_map[key]])
                else:
                    return str(profile[alias_map[key]])
            raise KeyError(f"未知模板變數: '{key}'（來源: '{template}'）")
        return self._placeholder_pattern.sub(repl, template)
    
    def _get_all_screen_texts_once(self):
        """
        嘗試以 adb.capture_screen_text() 或 adb.capture_screen_texts() 抓畫面文字。
        兼容不同版本的 adb_utils 回傳型態（list 或 (list, ...)）。
        """
        texts = []
        texts = self.adb.capture_screen_texts()
    
        if isinstance(texts, tuple):
            texts = texts[0]
        return texts or []
    
    def wait_for_text(self, text: str, timeout_ms: int) -> bool:
        """
        在 timeout 內輪詢 XML 文字是否包含指定片段（子字串比對，區分大小寫）。
        若你希望不區分大小寫，可改為 'text.lower() in t.lower()'。
        """
        deadline = time.time() + max(0.05, timeout_ms / 1000.0)
        while time.time() < deadline:
            try:
                texts = self._get_all_screen_texts_once()
            except Exception:
                texts = []
            if any(text in t for t in texts):
                return True
            print(texts)
            time.sleep(0.4)
        return False
    
    def exec_click(self, selector_key: str, step_wait_ms: int | None):
        sel = self.CFG["selectors"].get(selector_key)
        if not sel:
            raise KeyError(f"找不到 selector '{selector_key}'")
    
        x, y = sel.get("x"), sel.get("y")
        if x is None or y is None:
            raise ValueError(f"selector '{selector_key}' 需要 x,y")
    
        self.adb.tap(x, y)
        self._sleep_ms(step_wait_ms)

    def exec_double_click(self, selector_key: str, step_wait_ms: int | None):
        sel = self.CFG["selectors"].get(selector_key)
        if not sel:
            raise KeyError(f"找不到 selector '{selector_key}'")
    
        x, y = sel.get("x"), sel.get("y")
        if x is None or y is None:
            raise ValueError(f"selector '{selector_key}' 需要 x,y")
    
        self.adb.tap(x, y)
        self.adb.tap(x, y)
        self._sleep_ms(step_wait_ms)

    def exec_triple_click(self, selector_key: str, step_wait_ms: int | None):
        sel = self.CFG["selectors"].get(selector_key)
        if not sel:
            raise KeyError(f"找不到 selector '{selector_key}'")
    
        x, y = sel.get("x"), sel.get("y")
        if x is None or y is None:
            raise ValueError(f"selector '{selector_key}' 需要 x,y")
    
        self.adb.tap(x, y)
        self.adb.tap(x, y)
        self.adb.tap(x, y)
        self._sleep_ms(step_wait_ms)
    
    def exec_scroll(self, selector_key: str, step_wait_ms: int | None, duration_ms: int | None):
        sel = self.CFG["selectors"].get(selector_key)
        if not sel:
            raise KeyError(f"找不到 selector '{selector_key}'")
    
        x1, y1, x2, y2 = sel.get("x1"), sel.get("y1"), sel.get("x2"), sel.get("y2")
        if None in (x1, y1, x2, y2):
            raise ValueError(f"selector '{selector_key}' 需要 x1,y1,x2,y2")
    
        # ✅ swipe 的 duration 來源：step.duration（若未提供則 300ms）
        dur = duration_ms if duration_ms and duration_ms > 0 else 300
        self.adb.swipe(x1, y1, x2, y2, dur)
    
        # ✅ 動作後的穩定等待仍然使用 step.waitMs（若有提供）
        self._sleep_ms(step_wait_ms)
    
    def exec_type(self, text: str, step_wait_ms: int | None):
        self.adb.input_text(text)
        self._sleep_ms(step_wait_ms)
    
    def exec_check_text(self, target_text: str, timeout_ms: int):
        ok = self.wait_for_text(target_text, timeout_ms=timeout_ms)
        print(f"  - checkText: '{target_text}' -> {ok}")
        return ok
        # if not ok:
        #     raise TimeoutError(f"等待文字 '{target_text}' 逾時（{timeout_ms} ms）")

    def exec_input_key_event(self, keycode: int, step_wait_ms: int | None):
        self.adb.input_key_event(keycode)
        self._sleep_ms(step_wait_ms)
    
    def run_step(self, actionType: str, key: str, waitMs: int, dutation: int | None = None, value: str | None = None, timeout: int | None = None):
        if actionType == "click":
            self.exec_click(key, waitMs)

        elif actionType == "doubleClick":
            self.exec_double_click(key, waitMs)

        elif actionType == "tripleClick":
            self.exec_triple_click(key, waitMs)

        elif actionType == "scroll":
            self.exec_scroll(key, waitMs, dutation)

        elif actionType == "type" or actionType == "typeWithSource":
            if value is None:
                raise ValueError("type 或 typeWithSource 步驟需要提供 text")
            self.exec_type(value, waitMs)

        elif actionType == "checkText":
            if value is None:
                raise ValueError("checkText 步驟需要提供 text")
            if timeout is None:
                raise ValueError("checkText 步驟需要提供 timeout")
            self.exec_check_text(value, timeout)

        elif actionType == "inputKeyEvent":
            if value is None:
                raise ValueError("inputKeyEvent 步驟需要提供 keycode")
            self.exec_input_key_event(value, waitMs)

        else:
            raise ValueError(f"不支援的 actionType='{actionType}'")
    
    def run_steps_for_profile(self, profile: dict, steps: list):
        if type(steps) is not list:
            raise ValueError("steps 必須是 list")

        self.init_adb()
        step_now = None
        step_index = 0
        print(f"\n==== 開始執行 alias={profile.get('alias', '(no-alias)')} ====")

        try:
            for i, step in enumerate(steps, start=1):
                step_now = step
                step_index = i
                actionType = (step.get("actionType") or "")
                selectors_key = step.get("selectors") 
                wait_ms = int(step.get("waitMs", 0) or 0)
                dutation = None
                value = None
                timeout = None
                print(f"[STEP {i:02d}] actionType={actionType} selectors={selectors_key} waitMs={wait_ms}")
        
                if actionType == "type":
                    value = step.get("text", "")
                elif actionType == "typeWithSource":
                    value = self.render_text_with_profile(step.get("text", ""), profile, step.get("needToDecrypt", False))
                elif actionType == "checkText":
                    value = step.get("text", "")
                    timeout = int(step.get("timeout", 3000) or 3000)
                elif actionType == "inputKeyEvent":
                    value = int(step.get("keycode", 0))

                self.run_step(actionType, selectors_key, wait_ms, dutation, value, timeout)
        except Exception as e:
            if step_now.get("timeoutStepName"):
                self.run_steps_for_profile(profile, self.CFG.get("stepsLibrary", {}).get(step_now.get("timeoutStepName"), {}).get("steps", []))
            else:
                print(f"**** 失敗 alias={profile.get('alias', '(no-alias)')} step={i} error={e}")
        else:
            print(f"==== 成功 alias={profile.get('alias', '(no-alias)')} ====")
    
    def run_all_profiles_once(self):
        profiles = self.ACC.get("profiles", [])
        for p in profiles:
            self.run_steps_for_profile(p, self.CFG.get("stepsLibrary", {}).get("clockInAndClockOut", {}).get("steps", []))
            time.sleep(0.3)
            


if __name__ == "__main__":
    # ===== 讀取設定與帳號 =====
    CFG = json.load(open("config.json", "r", encoding="utf-8"))
    ACC = json.load(open("accounts.json", "r", encoding="utf-8"))
    
    # 依你目前的 adb_utils 用法建立實例
    from adb_utils import adb_utils
    adb = adb_utils(CFG)
    _step_controller = step_controller(ACC, CFG, adb)
    _step_controller.init_adb()
    texts = _step_controller._get_all_screen_texts_once()
    print(texts)
    

'''
目前登入完後會有兩種狀況
情況一: 要去打上班卡
如果沒有出現「你已經打過上班卡」就正常執行步驟
如果出現「你已經打過上班卡」就執行登出步驟換下一個人

情況二: 要去打下班卡
如果沒有出現「你已經打過上下班卡」就正常執行步驟
如果出現「你已經打過上下班卡」就執行登出步驟換下一個人

TODO:
1. checkText 要找文字，如果找到會繼續往下執行
2. checkText 要找文字，如果找到就跳到別的步驟
3. checkText 不要找到某段文字，如果找到了就跳到別的步驟
4. checkText 不要找到某段文字，如果沒找到就繼續往下執行
'''
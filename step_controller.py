import json
import time
import re
from datetime import datetime, time as dtime, timedelta
from adb_utils import adb_utils
from backend_client import BackendClient

class step_controller:
    def __init__(self, acc, cfg, adb: adb_utils, backend_client: BackendClient):
        self._placeholder_pattern = re.compile(r"\{([^\{\}]+)\}")
        self.ACC = acc
        self.CFG = cfg
        self.adb = adb
        self.backend_client: BackendClient = backend_client

    def _sleep_ms(self, ms):
        if ms:
            time.sleep(int(ms) / 1000.0)

    def set_acc(self, acc):
        self.ACC = acc
 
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
                return str(profile[key])
            # 允許常見別名
            alias_map = {
                "user": "account",
                "username": "account",
                "pwd": "password",
            }
            if key in alias_map and alias_map[key] in profile:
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

    def _normalize_text(self, s: str) -> str:
        """
        模糊比對用的正規化：
        - strip 前後空白
        - 將各種空白（空格/換行/Tab）壓成單一空格
        - 可視需求：轉小寫（目前先不做大小寫，避免中文/英文混雜誤判）
        """
        if s is None:
            return ""
        s = s.strip()
        s = re.sub(r"\s+", " ", s)  # 把 \n \r \t 連續空白壓成空格
        return s
    
    def wait_for_text(self, text: str, timeout_ms: int, fuzzy: bool = False) -> bool:
        """
        在 timeout 內輪詢 XML 文字是否符合指定片段。
        - fuzzy=False：維持舊行為（子字串包含）
        - fuzzy=True ：做正規化後的子字串包含（忽略換行/多空白）
        """
        deadline = time.time() + max(0.05, timeout_ms / 1000.0)

        # 預先準備 target
        target = text or ""
        target_norm = self._normalize_text(target) if fuzzy else target

        while time.time() < deadline:
            try:
                texts = self._get_all_screen_texts_once()
            except Exception:
                texts = []

            # 你原本會 print(texts)，我保留
            print(texts)

            if not texts:
                time.sleep(0.4)
                continue

            if not fuzzy:
                # 舊行為：target 是某段文字，只要出現在任何 t 中就算找到
                if any(target in t for t in texts):
                    return True
            else:
                # 模糊：把來源文字也 normalize 後再做包含比對
                for t in texts:
                    if target_norm and target_norm in self._normalize_text(t):
                        return True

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
    
    def exec_check_text(self, target_text: str, timeout_ms: int, fuzzy: bool = False):
        ok = self.wait_for_text(target_text, timeout_ms=timeout_ms, fuzzy=fuzzy)
        print(f" - checkText: '{target_text}' (fuzzy={fuzzy}) -> {ok}")
        return ok

    def exec_input_key_event(self, keycode: int, step_wait_ms: int | None):
        self.adb.input_key_event(keycode)
        self._sleep_ms(step_wait_ms)
    
    def run_step(
        self,
        actionType: str,
        key: str,
        waitMs: int,
        duration: int | None = None,
        value: str | None = None,
        timeout: int | None = None,
        step: dict | None = None,
    ) -> dict:
        """
        回傳流程控制：
        {"action": "continue"} 或 {"action": "goto", "stepsName": "..."}
        """
        if actionType == "click":
            self.exec_click(key, waitMs)
            return {"action": "continue"}

        elif actionType == "doubleClick":
            self.exec_double_click(key, waitMs)
            return {"action": "continue"}

        elif actionType == "tripleClick":
            self.exec_triple_click(key, waitMs)
            return {"action": "continue"}

        elif actionType == "scroll":
            self.exec_scroll(key, waitMs, duration)
            return {"action": "continue"}

        elif actionType in ("type", "typeWithSource"):
            if value is None:
                raise ValueError("type / typeWithSource 需要提供 text")
            self.exec_type(value, waitMs)
            return {"action": "continue"}

        elif actionType == "checkText":
            if value is None:
                raise ValueError("checkText 需要提供 text")
            if timeout is None:
                raise ValueError("checkText 需要提供 timeout")

            found = self.exec_check_text(value, timeout, fuzzy=bool(step.get("isFuzzyMatching", False)))
            cond = (step.get("condition") or "exists").lower()
            if cond not in ("exists", "notexists"):
                raise ValueError("checkText.condition 僅允許 'exists' 或 'notExists'")

            condition_met = found if cond == "exists" else (not found)
            branch = step.get("onTrue") if condition_met else step.get("onFalse")

            if isinstance(branch, dict) and branch.get("action") == "goto":
                steps_name = branch.get("stepsName")
                if not steps_name:
                    raise ValueError("onTrue/onFalse.action=goto 需要提供 stepsName")
                return {"action": "goto", "stepsName": steps_name}

            # 預設：繼續
            return {"action": "continue"}

        elif actionType == "inputKeyEvent":
            if value is None:
                raise ValueError("inputKeyEvent 需要提供 keycode")
            self.exec_input_key_event(value, waitMs)
            return {"action": "continue"}

        else:
            raise ValueError(f"不支援的 actionType='{actionType}'")
    
    def run_steps_for_profile(self, profile: dict, stepsName: str) -> bool:
        """
        執行 stepsName 流程，回傳 True=正常執行完畢，False=執行過程中發生錯誤
        """
        self.init_adb()
        print(f"\n==== 開始執行 alias={profile.get('alias', '(no-alias)') if profile else '(no-profile)'} stepsName={stepsName} ====")
        errorStepNames = ["errorIfLoginFailed", "logoutFromClockIn", "justSendFailReport", "simulatorLaunchFailed"]
        try:
            steps = self.CFG.get("stepsLibrary", {}).get(stepsName, {}).get("steps", [])
            if type(steps) is not list:
                raise ValueError(f"stepsLibrary '{stepsName}' 不存在或 steps 為空")
            i = 0
            while i < len(steps):
                step = steps[i]
                actionType = (step.get("actionType") or "")
                selectors_key = step.get("selectors")
                wait_ms = int(step.get("waitMs", 0) or 0)

                # 解析參數
                value = None
                timeout = None
                duration_ms = None

                if actionType == "type":
                    value = step.get("text", "")

                elif actionType == "typeWithSource":
                    value = self.render_text_with_profile(
                        step.get("text", ""),
                        profile,
                        step.get("needToDecrypt", False)
                    )

                elif actionType == "checkText":
                    value = step.get("text", "")
                    timeout = int(step.get("timeout", 3000) or 3000)

                elif actionType == "inputKeyEvent":
                    value = int(step.get("keycode", 0))

                elif actionType == "scroll":
                    duration_ms = int(step.get("duration", 0) or 0)  # ✅ 改用正確拼字

                print(f"[STEP {i+1:02d}]({datetime.now().strftime('%Y-%m-%d %H:%M:%S')}) actionType={actionType} selectors={selectors_key} waitMs={wait_ms}")

                ctrl = self.run_step(
                    actionType, selectors_key, wait_ms,
                    duration=duration_ms,
                    value=value,
                    timeout=timeout,
                    step=step,
                )

                if ctrl.get("action") == "goto":
                    target = ctrl.get("stepsName")
                    lib = self.CFG.get("stepsLibrary", {}).get(target, {})
                    next_steps = lib.get("steps", [])
                    if not next_steps:
                        raise KeyError(f"stepsLibrary '{target}' 不存在或 steps 為空")
                    
                    # 遞迴執行後直接返回，避免繼續跑當前流程
                    return self.run_steps_for_profile(profile, target)

                # 繼續下一步
                i += 1

            if stepsName in errorStepNames:
                print(f"**** 失敗 alias={profile.get('alias', '(no-alias)') if profile else '(no-profile)'} stepsName={stepsName}")
                return False
            print(f"==== 成功 alias={profile.get('alias', '(no-alias)') if profile else '(no-profile)'} stepsName={stepsName} ====")
            return True

        except Exception as e:
            print(f"**** 錯誤 alias={profile.get('alias', '(no-alias)') if profile else '(no-profile)'} stepsName={stepsName} error={e}")
            return False

    
    def run_all_profiles_once(self, isClockIn: bool):
        profiles = self.ACC.get("profiles", [])
        for p in profiles:
            self.run_steps_for_profile(p, "signIn")
            if isClockIn:
                clock_in_result = self.run_steps_for_profile(p, "clockIn")
                if clock_in_result:
                    self.backend_client.report_punch_result(p.get("id"), datetime.now().strftime("%Y-%m-%d"), "morning", "success", reason="ok", message="...")
            else:
                clock_out_result = self.run_steps_for_profile(p, "clockOut")
                if clock_out_result:
                    self.backend_client.report_punch_result(p.get("id"), datetime.now().strftime("%Y-%m-%d"), "evening", "success", reason="ok", message="...")

            time.sleep(0.3)    
    
    def run_profile_once(self, profile: dict, isClockIn: bool) -> bool:
        """
        單一 profile 執行一次（signIn + clockIn/clockOut），並回報後端結果。
        回傳 True=clockIn/clockOut 成功，False=失敗
        """
        try:
            self.run_steps_for_profile(profile, "signIn")
            if isClockIn:
                ok = self.run_steps_for_profile(profile, "clockIn")
                if ok:
                    self.backend_client.report_punch_result(
                        profile.get("id"),
                        datetime.now().strftime("%Y-%m-%d"),
                        "morning",
                        "success",
                        reason="ok",
                        message="...",
                    )
                else:
                    self.backend_client.report_punch_result(
                        profile.get("id"),
                        datetime.now().strftime("%Y-%m-%d"),
                        "morning",
                        "fail",
                        reason="clockIn_failed",
                        message="...",
                    )
                return bool(ok)
            else:
                ok = self.run_steps_for_profile(profile, "clockOut")
                if ok:
                    self.backend_client.report_punch_result(
                        profile.get("id"),
                        datetime.now().strftime("%Y-%m-%d"),
                        "evening",
                        "success",
                        reason="ok",
                        message="...",
                    )
                else:
                    self.backend_client.report_punch_result(
                        profile.get("id"),
                        datetime.now().strftime("%Y-%m-%d"),
                        "evening",
                        "fail",
                        reason="clockOut_failed",
                        message="...",
                    )
                return bool(ok)
        except Exception as e:
            # 這裡保守再回報一次
            self.backend_client.report_punch_result(
                profile.get("id"),
                datetime.now().strftime("%Y-%m-%d"),
                "morning" if isClockIn else "evening",
                "fail",
                reason=str(e),
                message="...",
            )
            return False

if __name__ == "__main__":
    # ===== 讀取設定與帳號 =====
    CFG = json.load(open("config.json", "r", encoding="utf-8"))
    ACC = None
    test_profile = {'alias': 'cliffchu', 'account': 'sunghua.chu@centific.com', 'password': '123', 'id': 2, 'scheduled_at': '2026-04-13 08:51:00'}
    
    # 依你目前的 adb_utils 用法建立實例
    from adb_utils import adb_utils
    adb = adb_utils(CFG)
    from settings import BACKEND_BASE_URL, BACKEND_SERVICE_TOKEN
    backend_client = BackendClient(BACKEND_BASE_URL, BACKEND_SERVICE_TOKEN)
    _step_controller = step_controller(ACC, CFG, adb, backend_client=backend_client)
    _step_controller.init_adb()
    # 測試抓取畫面上的文字
    # texts = _step_controller._get_all_screen_texts_once()
    # print(texts)

    # 測試執行流程
    # ok = _step_controller.run_profile_once(test_profile, isClockIn=True)
    # print(ok)

    # 測試執行流程
    # ok = _step_controller.run_steps_for_profile(test_profile, "errorIfLoginFailed")
    # print(ok)

    # 測試流程+抓取測試人員
    test_punch = _step_controller.backend_client.get_test_punch(2)
    test_profile = test_punch.get("profiles")[0]
    ok = _step_controller.run_steps_for_profile(test_profile, "signIn")
    print(ok)
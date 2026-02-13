import json
import re
import time
from datetime import datetime, time as dtime, timedelta
import encrypt_utils
 
# ===== 讀取設定與帳號 =====
CFG = json.load(open("config.json", "r", encoding="utf-8"))
ACC = json.load(open("accounts.json", "r", encoding="utf-8"))
 
# 依你目前的 adb_utils 用法建立實例
from adb_utils import adb_utils
adb = adb_utils(CFG)

MORNING_START = dtime(8, 30)
MORNING_END = dtime(9, 30)
# 怕工作時間不足，下班時間多延後五分鐘
EVENING_START = dtime(17, 35) 
EVENING_END = dtime(18, 30)

# 每日執行狀態
_last_morning_run_date = None
_last_evening_run_date = None


# NEW: 引入台灣假日套件
from taiwan_holidays.taiwan_calendar import TaiwanCalendar
TW_CAL = TaiwanCalendar()
 
# ===== 小工具 =====
def _now():
    return datetime.now()

def _in_window(now: datetime, start: dtime, end: dtime) -> bool:
    t = now.time()
    return (t >= start) and (t < end)

def _sleep_ms(ms):
    if ms:
        time.sleep(int(ms) / 1000.0)
 
_placeholder_pattern = re.compile(r"\{([^\{\}]+)\}")
 
def render_text_with_profile(template: str, profile: dict, need_to_decrypt: bool = False) -> str:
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
    return _placeholder_pattern.sub(repl, template)
 
 
def _get_all_screen_texts_once():
    """
    嘗試以 adb.capture_screen_text() 或 adb.capture_screen_texts() 抓畫面文字。
    兼容不同版本的 adb_utils 回傳型態（list 或 (list, ...)）。
    """
    texts = []
    texts = adb.capture_screen_texts()
 
    if isinstance(texts, tuple):
        texts = texts[0]
    return texts or []
 
 
def wait_for_text(text: str, timeout_ms: int) -> bool:
    """
    在 timeout 內輪詢 XML 文字是否包含指定片段（子字串比對，區分大小寫）。
    若你希望不區分大小寫，可改為 'text.lower() in t.lower()'。
    """
    deadline = time.time() + max(0.05, timeout_ms / 1000.0)
    while time.time() < deadline:
        try:
            texts = _get_all_screen_texts_once()
        except Exception:
            texts = []
        if any(text in t for t in texts):
            return True
        print(texts)
        time.sleep(0.4)
    return False
 
 
# ===== 依 steps 執行（完全依照你新的 config） =====
def exec_click(selector_key: str, step_wait_ms: int | None):
    sel = CFG["selectors"].get(selector_key)
    if not sel:
        raise KeyError(f"找不到 selector '{selector_key}'")
 
    x, y = sel.get("x"), sel.get("y")
    if x is None or y is None:
        raise ValueError(f"selector '{selector_key}' 需要 x,y")
 
    adb.tap(x, y)
    _sleep_ms(step_wait_ms)
 
 
def exec_scroll(selector_key: str, step_wait_ms: int | None, duration_ms: int | None):
    sel = CFG["selectors"].get(selector_key)
    if not sel:
        raise KeyError(f"找不到 selector '{selector_key}'")
 
    x1, y1, x2, y2 = sel.get("x1"), sel.get("y1"), sel.get("x2"), sel.get("y2")
    if None in (x1, y1, x2, y2):
        raise ValueError(f"selector '{selector_key}' 需要 x1,y1,x2,y2")
 
    # ✅ swipe 的 duration 來源：step.duration（若未提供則 300ms）
    dur = duration_ms if duration_ms and duration_ms > 0 else 300
    adb.swipe(x1, y1, x2, y2, dur)
 
    # ✅ 動作後的穩定等待仍然使用 step.waitMs（若有提供）
    _sleep_ms(step_wait_ms)
 
 
def exec_type(text_template: str, profile: dict, step_wait_ms: int | None, need_to_decrypt: bool = False):
    text = render_text_with_profile(text_template, profile, need_to_decrypt)
    adb.input_text(text)
    _sleep_ms(step_wait_ms)
 
 
def exec_check_text(target_text: str, timeout_ms: int):
    ok = wait_for_text(target_text, timeout_ms=timeout_ms)
    print(f"  - checkText: '{target_text}' -> {ok}")
    if not ok:
        raise TimeoutError(f"等待文字 '{target_text}' 逾時（{timeout_ms} ms）")
 
 
def run_steps_for_profile(profile: dict):
    # 環境準備一次即可
    if hasattr(adb, "adb_connect_if_needed"):
        adb.adb_connect_if_needed()
    if hasattr(adb, "disable_animations"):
        adb.disable_animations()
    if hasattr(adb, "launch_app"):
        adb.launch_app()
    if hasattr(adb, "set_adb_keyboard_if_needed"):
        adb.set_adb_keyboard_if_needed()
 
    for i, step in enumerate(CFG.get("steps", []), start=1):
        at = (step.get("actionType") or "").lower()
        key = step.get("selectors")  # 你的 steps 欄位名稱目前是 "selectors"（單一鍵值）
        wait_ms = int(step.get("waitMs", 0) or 0)
 
        print(f"[STEP {i:02d}] actionType={at} selectors={key} waitMs={wait_ms}")
 
        if at == "click":
            if not key:
                raise ValueError("click 步驟需要提供 selectors（selector key）")
            exec_click(key, wait_ms)
 
        elif at == "scroll":
            if not key:
                raise ValueError("scroll 步驟需要提供 selectors（selector key）")
            duration = int(step.get("duraion", 0) or 0)
            exec_scroll(key, wait_ms, duration)
 
        elif at == "type":
            tpl = step.get("text", "")
            exec_type(tpl, profile, wait_ms, need_to_decrypt=step.get("needToDecrypt") or False)
 
        elif at == "checktext":
            target = step.get("text", "")
            timeout = int(step.get("timeout", 3000) or 3000)
            exec_check_text(target, timeout)
 
        else:
            raise ValueError(f"不支援的 actionType='{at}'")
 
 
def run_all_profiles_once():
    profiles = ACC.get("profiles", [])
    for p in profiles:
        alias = p.get("alias", "(no-alias)")
        try:
            print(f"\n==== 開始執行 alias={alias} ====")
            run_steps_for_profile(p)
            print(f"==== 完成 alias={alias} ====")
            time.sleep(0.3)
        except Exception as e:
            print(f"**** 失敗 alias={alias} error={e}")
 
# ===== 排程（每日 08:30、17:30）=====
def next_run_time(now):
    cands = [
        now.replace(hour=8, minute=30, second=0, microsecond=0),
        now.replace(hour=17, minute=30, second=0, microsecond=0)
    ]
    cands = [t for t in cands if t > now]
    if cands:
        return min(cands)
    # 今日都過了 → 明天 08:30
    t = (now + timedelta(days=1)).replace(hour=8, minute=30, second=0, microsecond=0)
    return t

def _should_skip_today(now: datetime) -> bool:
    """
    使用 taiwan-holidays 的 TaiwanCalendar 判定今天是否「非工作日」。
    這裡改用 iter_workdays(start_dt, end_dt) 並傳入同一天的起訖 datetime，
    避免直接餵 date 造成型別錯誤。
    """
    d = now.date()
    start_dt = datetime.combine(d, dtime.min)  # 00:00:00
    end_dt   = datetime.combine(d, dtime.max)  # 23:59:59.999999

    try:
        # 若今天是工作日，iter_workdays 會在 [start_dt, end_dt] 範圍內吐出該日一次
        is_workday = any(TW_CAL.iter_workdays(start_dt, end_dt))
        return not is_workday  # True → 今天要跳過（假日/周末/調整放假）
    except Exception:
        # 保守處理：發生例外時視為跳過，避免誤打卡
        return True
 
def main():
    global _last_morning_run_date, _last_evening_run_date
 
    print("Scheduler started: will run once in 08:30–09:30 and once in 17:30–18:30 daily. (Ctrl+C to exit)")
 
    while True:
        now = _now()
        today = now.date()
        print("The time is ", now)

        # ==== 新增：若今天不是工作日（含周末/國定假日/調整放假），整天跳過 ====
        if _should_skip_today(now):
            # 睡到明天 00:05 再繼續（避開跨日瞬間抖動）
            tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
            sleep_s = max(30, int((tomorrow - now).total_seconds()))
            print(f"[{now:%Y-%m-%d %H:%M:%S}] Skip day (TW holiday/weekend). Sleep {sleep_s}s.")
            time.sleep(sleep_s)
            continue
 
        # ==== 新增：跨天重置（確保隔天能再跑一次） ====
        if _last_morning_run_date is not None and _last_morning_run_date != today:
            _last_morning_run_date = None
        if _last_evening_run_date is not None and _last_evening_run_date != today:
            _last_evening_run_date = None
 
        # 早上視窗
        if _in_window(now, MORNING_START, MORNING_END):
            if _last_morning_run_date != today:
                print(f"[{now:%Y-%m-%d %H:%M:%S}] Morning window hit. Running once...")
                run_all_profiles_once()
                _last_morning_run_date = today
            else:
                time.sleep(15)
                continue
 
        # 晚上視窗
        if _in_window(now, EVENING_START, EVENING_END):
            if _last_evening_run_date != today:
                print(f"[{now:%Y-%m-%d %H:%M:%S}] Evening window hit. Running once...")
                run_all_profiles_once()
                _last_evening_run_date = today
            else:
                time.sleep(15)
                continue
 
        # 非視窗：計算下一個邊界，睡一段時間以省資源
        candidates = []
        for h, m in [(MORNING_START.hour,MORNING_START.minute), (MORNING_END.hour,MORNING_END.minute), (EVENING_START.hour,EVENING_START.minute), (EVENING_END.hour,EVENING_END.minute)]:
            t = now.replace(hour=h, minute=m, second=0, microsecond=0)
            if t <= now:
                t += timedelta(days=1)
            candidates.append(t)
        next_tick = min(candidates)
        sleep_s = max(30, int((next_tick - now).total_seconds() // 2))
        print("Next run will start after ", sleep_s, "second")
        time.sleep(sleep_s)
 
 
if __name__ == "__main__":
    main()
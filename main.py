import json
import time
from datetime import datetime, time as dtime, timedelta
 
# ===== 讀取設定與帳號 =====
CFG = json.load(open("config.json", "r", encoding="utf-8"))
ACC = json.load(open("accounts.json", "r", encoding="utf-8"))
 
# 依你目前的 adb_utils 用法建立實例
from adb_utils import adb_utils
adb = adb_utils(CFG)

from step_controller import step_controller
step_controller_instance = step_controller(ACC, CFG, adb)

TEST_RUN = False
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

def _is_in_period(now: datetime, start: dtime, end: dtime) -> bool:
    t = now.time()
    return (t >= start) and (t < end)
 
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
    if TEST_RUN:
        step_controller_instance.run_all_profiles_once(False)
        pass
 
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
        if _is_in_period(now, MORNING_START, MORNING_END):
            if _last_morning_run_date != today:
                print(f"[{now:%Y-%m-%d %H:%M:%S}] Morning window hit. Running once...")
                step_controller_instance.run_all_profiles_once(True)
                _last_morning_run_date = today
            else:
                time.sleep(15)
                continue
 
        # 晚上視窗
        if _is_in_period(now, EVENING_START, EVENING_END):
            if _last_evening_run_date != today:
                print(f"[{now:%Y-%m-%d %H:%M:%S}] Evening window hit. Running once...")
                step_controller_instance.run_all_profiles_once(False)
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
        next_run_time = (now + timedelta(seconds=sleep_s)).strftime("%Y-%m-%d %H:%M:%S")
        print(f"Next run will start after {sleep_s} second, next run time: {next_run_time}")
        time.sleep(sleep_s)
 
 
if __name__ == "__main__":
    main()
import json
import time
from datetime import datetime, time as dtime, timedelta
from settings import BACKEND_BASE_URL, BACKEND_SERVICE_TOKEN
from backend_client import BackendClient
 
backend_client = BackendClient(BACKEND_BASE_URL, BACKEND_SERVICE_TOKEN)
# ===== 讀取設定與帳號 =====
CFG = json.load(open("config.json", "r", encoding="utf-8"))
ACC = None
 
# 依你目前的 adb_utils 用法建立實例
from adb_utils import adb_utils
adb = adb_utils(CFG)

from step_controller import step_controller
step_controller_instance = step_controller(ACC, CFG, adb, backend_client=backend_client)

TEST_RUN = False
MORNING_WINDOW_START = dtime(8, 30)
MORNING_WINDOW_END   = dtime(9, 30)

EVENING_WINDOW_START = dtime(17, 30)
EVENING_WINDOW_END   = dtime(18, 30)

POLL_SECONDS = 5  # 每 5 秒掃一次

# 每日執行狀態
LAST_MORNING_RUN_DATE = None
LAST_EVENING_RUN_DATE = None
 
# ===== 小工具 =====
def _now():
    return datetime.now()

def _is_in_period(now: datetime, start: dtime, end: dtime) -> bool:
    t = now.time()
    return (t >= start) and (t < end)

def parse_scheduled_at(s: str) -> datetime:
    # 支援 "YYYY-MM-DD HH:MM:SS" 或 "HH:MM" / "HH:MM:SS"
    s = (s or "").strip()
    if not s:
        raise ValueError("scheduled_at is empty")

    if len(s) <= 8 and ":" in s and "-" not in s:
        # only time -> assume today local
        today = datetime.now().strftime("%Y-%m-%d")
        if len(s) == 5:
            s = s + ":00"
        s = f"{today} {s}"

    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S")

def in_window(now: datetime, start: dtime, end: dtime) -> bool:
    t = now.time()
    return start <= t <= end
 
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

def fetch_acc_from_backend(now: datetime, period: str = "morning"):
    """
    向後端 /service/punch-today 取得今日可打卡清單，直接代替 ACC。
    你說你已經修改過後端 punch-today 的回應格式，所以這裡就直接回傳 resp.json() 當 ACC。
    """
    date_str = now.strftime("%Y-%m-%d")
    try:
        acc = backend_client.get_punch_today_list(date_str, period)  # or backend_client.get_punch_today_list()
        if acc is None:
            return []
        return acc
    except Exception as e:
        print(f"[Backend] fetch punch-today failed: {e}")
        return []

def backend_should_punch_today(now: datetime) -> bool:
    """
    透過後端 should-punch-today 判斷是否需要整天跑打卡。
    True = 今天要打卡；False = 週末/台灣假日整天跳過
    """
    date_str = now.strftime("%Y-%m-%d")
    try:
        gate = backend_client.should_punch_today(date_str)  # {"should_punch": bool, "reason": "..."}
        print('Gate', gate)
        return bool(gate.get("should_punch", False))
    except Exception as e:
        print(f"[Backend] should-punch-today failed: {e}")
        # 保守：失敗就跳過，避免誤打卡
        return False

def run_window(period: str, start: dtime, end: dtime):
    """
    period: "morning" | "evening"
    視窗內輪詢 scheduled_at <= now 的人，逐個執行一次。
    """
    isClockIn = (period == "morning")
    done_ids = set()

    now = datetime.now()
    date_str = now.strftime("%Y-%m-%d")

    # 1) 拿排程清單（含 scheduled_at）
    payload = backend_client.get_punch_today_list(date_str, period)
    step_controller_instance.set_acc(payload)
    profiles = payload.get("profiles", []) if isinstance(payload, dict) else payload

    # 2) 預先整理：每個人的 scheduled_at
    schedule = []
    for p in profiles:
        if "scheduled_at" not in p:
            # 如果後端還沒加 scheduled_at，這裡直接報錯比較好
            raise RuntimeError("Backend punch-today response missing scheduled_at")

        dt = parse_scheduled_at(p["scheduled_at"])
        schedule.append((dt, p))

    # 依 scheduled_at 排序（順序自然隨機）
    schedule.sort(key=lambda x: x[0])

    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {period} loaded: {len(schedule)} users")

    # 3) 視窗內循環，到點才跑
    while True:
        now = datetime.now()
        if not in_window(now, start, end):
            print(f"[{now:%Y-%m-%d %H:%M:%S}] leave {period} window")
            break

        # 找出已到點且未執行的
        runnable = [p for (dt, p) in schedule if dt <= now and p.get("id") not in done_ids]

        for profile in runnable:
            uid = profile.get("id")
            if uid in done_ids:
                continue

            print(f"[{datetime.now():%H:%M:%S}] run {period} uid={uid} alias={profile.get('alias')} scheduled_at={profile.get('scheduled_at')}")
            ok = step_controller_instance.run_profile_once(profile, isClockIn=isClockIn)
            if not ok:
                print(f"[{datetime.now():%H:%M:%S}] run {period} uid={uid} alias={profile.get('alias')} scheduled_at={profile.get('scheduled_at')} failed")
            
            done_ids.add(uid)

            # 避免同一台模擬器瞬間連續操作太密
            time.sleep(1)

        # 視窗結束前若全跑完，可提早退出省資源
        if len(done_ids) == len(schedule):
            print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {period} done all users")
            break

        time.sleep(POLL_SECONDS)

def main():
    print("Scheduler started: will run once in 08:30–09:30 and once in 17:30–18:30 daily. (Ctrl+C to exit)")
    if TEST_RUN:
        now = _now()
        run_window("morning", dtime(17, 28), dtime(18, 0))
        exit(0)

    checkApolloLaunch = step_controller_instance.run_steps_for_profile(None, "simulatorLaunch")
    if not checkApolloLaunch:
        print("Apollo Launch Failed")
        exit(0)
 
    while True:
        now = datetime.now()

        # 先用後端 gate 判斷今天要不要打卡（週末/假日跳過）
        if not backend_should_punch_today(now):
            tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
            sleep_s = max(30, int((tomorrow - now).total_seconds()))
            print(f"[{now:%Y-%m-%d %H:%M:%S}] Skip day. Sleep {sleep_s}s")
            time.sleep(sleep_s)
            continue

        # morning 視窗：到了才進
        now = datetime.now()
        if now.time() < MORNING_WINDOW_START:
            t = now.replace(hour=MORNING_WINDOW_START.hour, minute=MORNING_WINDOW_START.minute, second=0, microsecond=0)
            sleep_s = max(1, int((t - now).total_seconds()))
            print(f"Wait for morning window {sleep_s}s")
            time.sleep(sleep_s)

        run_window("morning", MORNING_WINDOW_START, MORNING_WINDOW_END)

        # 等到 evening
        now = datetime.now()
        if now.time() < EVENING_WINDOW_START:
            t = now.replace(hour=EVENING_WINDOW_START.hour, minute=EVENING_WINDOW_START.minute, second=0, microsecond=0)
            sleep_s = max(1, int((t - now).total_seconds()))
            print(f"Wait for evening window {sleep_s}s")
            time.sleep(sleep_s)

        run_window("evening", EVENING_WINDOW_START, EVENING_WINDOW_END)

        # 一天結束：睡到明天 08:30
        now = datetime.now()
        tomorrow_morning = (now + timedelta(days=1)).replace(hour=8, minute=30, second=0, microsecond=0)
        sleep_s = max(30, int((tomorrow_morning - now).total_seconds()))
        print(f"Day done. Sleep to next day: {sleep_s}s")
        time.sleep(sleep_s)
 
 
if __name__ == "__main__":
    try:
        main()
    finally:
        backend_client.close()
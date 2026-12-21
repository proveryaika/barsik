import time
import db_sync

def sync_periods(m, now_ts=None):
    now_ts = int(now_ts or time.time())
    dk = time.strftime("%Y-%m-%d", time.localtime(now_ts))
    wk = time.strftime("%Y-%W", time.localtime(now_ts))
    mk = time.strftime("%Y-%m", time.localtime(now_ts))

    if m.get("day_key") != dk:
        m["day_key"] = dk
        m["msgs_day"] = 0
        m["rep_day"] = 0
        m["iris_day"] = 0
    if m.get("week_key") != wk:
        m["week_key"] = wk
        m["msgs_week"] = 0
        m["rep_week"] = 0
        m["iris_week"] = 0
    if m.get("month_key") != mk:
        m["month_key"] = mk
        m["msgs_month"] = 0
        m["rep_month"] = 0
        m["iris_month"] = 0
    return m

def add_stat(m, field, delta):
    sync_periods(m)
    delta = int(delta)
    if field == "msgs":
        m["msgs_count"] = max(0, int(m.get("msgs_count", 0)) + delta)
        m["msgs_day"] = max(0, int(m.get("msgs_day", 0)) + delta)
        m["msgs_week"] = max(0, int(m.get("msgs_week", 0)) + delta)
        m["msgs_month"] = max(0, int(m.get("msgs_month", 0)) + delta)
    elif field == "rep":
        m["rep"] = int(m.get("rep", 0)) + delta
        if delta > 0:
            m["rep_day"] = int(m.get("rep_day", 0)) + delta
            m["rep_week"] = int(m.get("rep_week", 0)) + delta
            m["rep_month"] = int(m.get("rep_month", 0)) + delta
    elif field == "iris":
        m["iris"] = max(0, int(m.get("iris", 0)) + delta)
        if delta > 0:
            m["iris_day"] = int(m.get("iris_day", 0)) + delta
            m["iris_week"] = int(m.get("iris_week", 0)) + delta
            m["iris_month"] = int(m.get("iris_month", 0)) + delta

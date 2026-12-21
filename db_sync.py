import json, os, time, ssl, http.client, threading

SUPABASE_HOST = "xmmjbsguejbriymdosxi.supabase.co"
DATA_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_FILE = os.path.join(DATA_DIR, "iris_cache.json")
BACKUP_FILE = os.path.join(DATA_DIR, "iris_cache.bak.json")
SAFE_FILE = os.path.join(DATA_DIR, "iris_cache.safe.json")
SECRET_FILE = os.path.join(DATA_DIR, "iris_secret.json")

SSL_CTX = ssl._create_unverified_context()
_DB_LOCK = threading.Lock()
_MEM_DB = None
_SB_PULLED = False
_PREV_VALS = {}

def get_sb_key():
    try:
        with open(SECRET_FILE, "r", encoding="utf-8") as f:
            return json.load(f).get("supabase_key", "").strip()
    except Exception:
        return ""

def set_sb_key(key):
    with open(SECRET_FILE, "w", encoding="utf-8") as f:
        json.dump({"supabase_key": key.strip()}, f, indent=2)
    threading.Thread(target=sync_all_with_supabase, daemon=True).start()

def _sb_req(method, path, body_obj=None, key=None):
    key = key or get_sb_key()
    if not key:
        return None
    try:
        body = json.dumps(body_obj).encode("utf-8") if body_obj is not None else None
        headers = {
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates"
        }
        conn = http.client.HTTPSConnection(SUPABASE_HOST, timeout=8, context=SSL_CTX)
        conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", "ignore").strip()
        conn.close()
        return json.loads(raw) if raw else []
    except Exception:
        return None

def sb_upsert(table, row_dict):
    key = get_sb_key()
    if not key:
        return
    threading.Thread(target=_sb_req, args=("POST", f"/rest/v1/{table}", row_dict, key), daemon=True).start()

def sync_all_with_supabase():
    key = get_sb_key()
    if not key:
        return
    db = load_cache()
    for m in list(db.get("members", {}).values()):
        _sb_req("POST", "/rest/v1/chat_members", _member_to_sb_row(m), key)
    for cid, cdict in list(db.get("clans", {}).items()):
        for ckey, cobj in list(cdict.items()):
            _sb_req("POST", "/rest/v1/chat_clans", {"chat_id": int(cid), "clan_key": ckey, "clan_data": cobj}, key)

    remote_m = _sb_req("GET", "/rest/v1/chat_members?select=*", None, key)
    if isinstance(remote_m, list):
        members = db.setdefault("members", {})
        for r in remote_m:
            mk = f"{r['chat_id']}:{r['user_id']}"
            ext = r.get("extra_json") or {}
            if mk not in members:
                base = dict(ext)
                base.update({
                    "chat_id": int(r["chat_id"]),
                    "user_id": int(r["user_id"]),
                    "username": r.get("username", ""),
                    "first_name": r.get("first_name", "Участник"),
                    "rank": int(r.get("rank", 0)),
                    "warns": int(r.get("warns", 0)),
                    "rep": int(r.get("rep", 0)),
                    "iris": int(r.get("iris", 0)),
                    "msgs_count": int(r.get("msgs_count", 0)),
                    "partner_id": r.get("partner_id"),
                    "clan": r.get("clan", ""),
                    "clan_role": r.get("clan_role", "")
                })
                members[mk] = base
            else:
                cm = members[mk]
                cm["iris"] = max(int(cm.get("iris", 0)), int(r.get("iris", 0)))
                cm["rep"] = max(int(cm.get("rep", 0)), int(r.get("rep", 0)))
                cm["msgs_count"] = max(int(cm.get("msgs_count", 0)), int(r.get("msgs_count", 0)))
                cm["rank"] = max(int(cm.get("rank", 0)), int(r.get("rank", 0)))
                if not cm.get("clan") and r.get("clan"):
                    cm["clan"] = r["clan"]
                    cm["clan_role"] = r.get("clan_role", "")

    remote_c = _sb_req("GET", "/rest/v1/chat_clans?select=*", None, key)
    if isinstance(remote_c, list):
        clans = db.setdefault("clans", {})
        for rc in remote_c:
            cid = str(rc["chat_id"])
            ckey = rc["clan_key"]
            cdict = clans.setdefault(cid, {})
            if ckey not in cdict and isinstance(rc.get("clan_data"), dict):
                cdict[ckey] = rc["clan_data"]

    save_cache(db, push_clans=False)
def load_cache():
    global _MEM_DB, _SB_PULLED
    with _DB_LOCK:
        if isinstance(_MEM_DB, dict) and (_MEM_DB.get("members") or _MEM_DB.get("settings")):
            return _MEM_DB
        for path in (CACHE_FILE, BACKUP_FILE, SAFE_FILE):
            if os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if isinstance(data, dict) and ("members" in data or "settings" in data):
                        _MEM_DB = data
                        break
                except Exception:
                    continue
        if _MEM_DB is None:
            _MEM_DB = {"settings": {}, "members": {}}
    if not _SB_PULLED and get_sb_key():
        _SB_PULLED = True
        threading.Thread(target=sync_all_with_supabase, daemon=True).start()
    return _MEM_DB

def save_cache(data, push_clans=True):
    global _MEM_DB
    with _DB_LOCK:
        if os.path.exists(CACHE_FILE):
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as rf:
                    disk_db = json.load(rf)
                disk_m = disk_db.get("members", {})
                new_m = data.setdefault("members", {})
                if len(disk_m) > 0 and len(new_m) == 0:
                    return
                for mk, mv in disk_m.items():
                    if mk not in new_m:
                        new_m[mk] = mv
            except Exception:
                pass
        _MEM_DB = data
        try:
            tmp_file = CACHE_FILE + ".tmp"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_file, CACHE_FILE)
            if data.get("members"):
                for bpath in (BACKUP_FILE, SAFE_FILE):
                    with open(bpath, "w", encoding="utf-8") as bf:
                        json.dump(data, bf, ensure_ascii=False, indent=2)
        except Exception:
            pass
    if push_clans and get_sb_key() and data.get("clans"):
        for cid, cdict in list(data.get("clans", {}).items()):
            for ckey, cobj in list(cdict.items()):
                sb_upsert("chat_clans", {"chat_id": int(cid), "clan_key": ckey, "clan_data": cobj})

def is_creator(user_id, username=""):
    uid = str(user_id or "")
    uname = (username or "").lstrip("@").lower()
    return uid == "1780243353" or uname in ("anonim", "creator")

def get_chat_cfg(chat_id, title=""):
    db = load_cache()
    cid = str(chat_id)
    settings = db.setdefault("settings", {})
    if cid not in settings:
        settings[cid] = {
            "chat_id": int(chat_id),
            "title": title or f"Chat {cid}",
            "welcome_text": "Добро пожаловать в чат, {name}! 🐾",
            "antispam": False,
            "max_warns": 3,
            "rules": "Правила чата пока не установлены. Задать: установить правила [текст]"
        }
        save_cache(db, push_clans=False)
    elif title and settings[cid].get("title") != title:
        settings[cid]["title"] = title
    return settings[cid]

def update_chat_cfg(chat_id, **kwargs):
    db = load_cache()
    cid = str(chat_id)
    cfg = get_chat_cfg(chat_id)
    cfg.update(kwargs)
    db["settings"][cid] = cfg
    save_cache(db, push_clans=False)
    sb_upsert("chat_settings", {
        "chat_id": int(chat_id),
        "title": cfg.get("title", ""),
        "welcome_text": cfg.get("welcome_text", ""),
        "antispam": bool(cfg.get("antispam", False)),
        "max_warns": int(cfg.get("max_warns", 3))
    })
    return cfg
def get_member(chat_id, user_id, first_name="Участник", username=""):
    db = load_cache()
    key = f"{chat_id}:{user_id}"
    members = db.setdefault("members", {})
    if key not in members:
        members[key] = {
            "chat_id": int(chat_id),
            "user_id": int(user_id),
            "username": (username or "").lstrip("@").lower(),
            "first_name": first_name or "Участник",
            "rank": 5 if is_creator(user_id, username) else 0,
            "warns": 0,
            "rep": 0,
            "iris": 0,
            "msgs_count": 0,
            "partner_id": None,
            "partner_name": ""
        }
        save_cache(db, push_clans=False)
    m = members[key]
    if first_name:
        m["first_name"] = first_name
    if username:
        m["username"] = username.lstrip("@").lower()
    if is_creator(user_id, m.get("username", "")):
        m["rank"] = 5
    if key not in _PREV_VALS:
        _PREV_VALS[key] = (int(m.get("rep", 0)), int(m.get("iris", 0)))
    return m

def _member_to_sb_row(m):
    return {
        "chat_id": int(m["chat_id"]),
        "user_id": int(m["user_id"]),
        "username": m.get("username", ""),
        "first_name": m.get("first_name", ""),
        "rank": int(m.get("rank", 0)),
        "warns": int(m.get("warns", 0)),
        "rep": int(m.get("rep", 0)),
        "iris": int(m.get("iris", 0)),
        "msgs_count": int(m.get("msgs_count", 0)),
        "partner_id": m.get("partner_id"),
        "clan": m.get("clan", ""),
        "clan_role": m.get("clan_role", ""),
        "extra_json": m
    }

def save_member(m):
    import stats_tracker
    db = load_cache()
    key_chk = f"{m['chat_id']}:{m['user_id']}"
    prev_rep, prev_iris = _PREV_VALS.get(key_chk, (0, 0))
    stats_tracker.sync_periods(m)
    d_rep = int(m.get("rep", 0)) - prev_rep
    d_iris = int(m.get("iris", 0)) - prev_iris
    if d_rep > 0:
        m["rep_day"] = int(m.get("rep_day", 0)) + d_rep
        m["rep_week"] = int(m.get("rep_week", 0)) + d_rep
        m["rep_month"] = int(m.get("rep_month", 0)) + d_rep
    if d_iris > 0:
        m["iris_day"] = int(m.get("iris_day", 0)) + d_iris
        m["iris_week"] = int(m.get("iris_week", 0)) + d_iris
        m["iris_month"] = int(m.get("iris_month", 0)) + d_iris
    _PREV_VALS[key_chk] = (int(m.get("rep", 0)), int(m.get("iris", 0)))
    db.setdefault("members", {})[key_chk] = m
    save_cache(db, push_clans=False)
    sb_upsert("chat_members", _member_to_sb_row(m))

def list_chat_members(chat_id):
    db = load_cache()
    cid = int(chat_id)
    return [v for v in db.get("members", {}).values() if int(v.get("chat_id", 0)) == cid]

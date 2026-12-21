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

def get_sb_key():
    try:
        with open(SECRET_FILE, "r", encoding="utf-8") as f:
            return json.load(f).get("supabase_key", "").strip()
    except Exception:
        return ""

def set_sb_key(key):
    with open(SECRET_FILE, "w", encoding="utf-8") as f:
        json.dump({"supabase_key": key.strip()}, f, indent=2)

def load_cache():
    global _MEM_DB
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
                        return _MEM_DB
                except Exception:
                    continue
        _MEM_DB = {"settings": {}, "members": {}}
        return _MEM_DB

def save_cache(data):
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

def _sb_worker(table, row_dict, key):
    try:
        body = json.dumps(row_dict).encode("utf-8")
        conn = http.client.HTTPSConnection(SUPABASE_HOST, timeout=6, context=SSL_CTX)
        conn.request("POST", f"/rest/v1/{table}", body=body, headers={
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates"
        })
        resp = conn.getresponse()
        resp.read()
        conn.close()
    except Exception:
        pass

def sb_upsert(table, row_dict):
    key = get_sb_key()
    if not key:
        return
    threading.Thread(target=_sb_worker, args=(table, row_dict, key), daemon=True).start()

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
        save_cache(db)
    elif title and settings[cid].get("title") != title:
        settings[cid]["title"] = title
    return settings[cid]

def update_chat_cfg(chat_id, **kwargs):
    db = load_cache()
    cid = str(chat_id)
    cfg = get_chat_cfg(chat_id)
    cfg.update(kwargs)
    db["settings"][cid] = cfg
    save_cache(db)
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
        save_cache(db)
    m = members[key]
    if first_name:
        m["first_name"] = first_name
    if username:
        m["username"] = username.lstrip("@").lower()
    if is_creator(user_id, m.get("username", "")):
        m["rank"] = 5
    return m

def save_member(m):
    import stats_tracker
    db = load_cache()
    key_chk = f"{m['chat_id']}:{m['user_id']}"
    prev = db.get("members", {}).get(key_chk)
    stats_tracker.sync_periods(m)
    if prev:
        d_rep = int(m.get("rep", 0)) - int(prev.get("rep", 0))
        d_iris = int(m.get("iris", 0)) - int(prev.get("iris", 0))
        if d_rep > 0:
            m["rep_day"] = int(m.get("rep_day", 0)) + d_rep
            m["rep_week"] = int(m.get("rep_week", 0)) + d_rep
            m["rep_month"] = int(m.get("rep_month", 0)) + d_rep
        if d_iris > 0:
            m["iris_day"] = int(m.get("iris_day", 0)) + d_iris
            m["iris_week"] = int(m.get("iris_week", 0)) + d_iris
            m["iris_month"] = int(m.get("iris_month", 0)) + d_iris
    key = f"{m['chat_id']}:{m['user_id']}"
    db.setdefault("members", {})[key] = m
    save_cache(db)
    sb_upsert("chat_members", {
        "chat_id": int(m["chat_id"]),
        "user_id": int(m["user_id"]),
        "username": m.get("username", ""),
        "first_name": m.get("first_name", ""),
        "rank": int(m.get("rank", 0)),
        "warns": int(m.get("warns", 0)),
        "rep": int(m.get("rep", 0)),
        "iris": int(m.get("iris", 0)),
        "msgs_count": int(m.get("msgs_count", 0)),
        "partner_id": m.get("partner_id")
    })

def list_chat_members(chat_id):
    db = load_cache()
    cid = int(chat_id)
    return [v for v in db.get("members", {}).values() if int(v.get("chat_id", 0)) == cid]

import json, os, time, ssl, http.client

SUPABASE_HOST = "xmmjbsguejbriymdosxi.supabase.co"
CACHE_FILE = "iris_cache.json"
SECRET_FILE = "iris_secret.json"
SSL_CTX = ssl._create_unverified_context()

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
    if not os.path.exists(CACHE_FILE):
        return {"settings": {}, "members": {}}
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"settings": {}, "members": {}}

def save_cache(data):
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def sb_upsert(table, row_dict):
    key = get_sb_key()
    if not key:
        return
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

def get_chat_cfg(chat_id, title=""):
    db = load_cache()
    cid = str(chat_id)
    cfg = db["settings"].setdefault(cid, {
        "chat_id": int(chat_id),
        "title": title or f"Chat {cid}",
        "welcome_text": "Добро пожаловать в чат, {name}! 🐾",
        "antispam": False,
        "max_warns": 3,
        "rules": "Правила чата пока не установлены. Задать: `установить правила [текст]`"
    })
    if title:
        cfg["title"] = title
    save_cache(db)
    return cfg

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

def is_creator(user_id, username=""):
    uid = str(user_id or "")
    uname = (username or "").lstrip("@").lower()
    return uid == "1780243353" or uname in ("anonim", "creator")

def get_member(chat_id, user_id, first_name="Участник", username=""):
    db = load_cache()
    key = f"{chat_id}:{user_id}"
    m = db["members"].setdefault(key, {
        "chat_id": int(chat_id),
        "user_id": int(user_id),
        "username": (username or "").lstrip("@").lower(),
        "first_name": first_name or "Участник",
        "rank": 5 if is_creator(user_id, username) else 0,
        "warns": 0,
        "rep": 0,
        "msgs_count": 0,
        "partner_id": None,
        "partner_name": ""
    })
    if first_name:
        m["first_name"] = first_name
    if username:
        m["username"] = username.lstrip("@").lower()
    if is_creator(user_id, m.get("username", "")):
        m["rank"] = 5
    save_cache(db)
    return m

def save_member(m):
    db = load_cache()
    key = f"{m['chat_id']}:{m['user_id']}"
    db["members"][key] = m
    save_cache(db)
    sb_upsert("chat_members", {
        "chat_id": int(m["chat_id"]),
        "user_id": int(m["user_id"]),
        "username": m.get("username", ""),
        "first_name": m.get("first_name", ""),
        "rank": int(m.get("rank", 0)),
        "warns": int(m.get("warns", 0)),
        "rep": int(m.get("rep", 0)),
        "msgs_count": int(m.get("msgs_count", 0)),
        "partner_id": m.get("partner_id")
    })

def list_chat_members(chat_id):
    db = load_cache()
    cid = int(chat_id)
    return [v for v in db["members"].values() if int(v.get("chat_id", 0)) == cid]

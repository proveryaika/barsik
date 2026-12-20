import time, json, ssl, http.client
import db_sync, mod_commands, social_commands, iris_extra

BOT_TOKEN = "1780244044:jKZgFyCBMuvnUTc6BGTTLoc-8H5sO1A3VSU"
PG_HOST = "".join(["my-peargram-bot", ".duckdns.org"])
BOT_PATH = f"/bot{BOT_TOKEN}"

SSL_CTX = ssl._create_unverified_context()
_conn = None

def pg_call(method, data=None):
    global _conn
    if data and isinstance(data.get("text"), str):
        data = dict(data)
        data["text"] = data["text"].replace("**", "").replace("`", "")
    body = json.dumps(data or {}).encode("utf-8")
    headers = {"Content-Type": "application/json", "Connection": "keep-alive"}
    for attempt in range(2):
        try:
            if _conn is None:
                _conn = http.client.HTTPSConnection(PG_HOST, timeout=8, context=SSL_CTX)
            _conn.request("POST", f"{BOT_PATH}/{method}", body=body, headers=headers)
            resp = _conn.getresponse()
            raw = resp.read().decode("utf-8", "ignore").strip()
            if not raw:
                return {"ok": False, "result": []}
            return json.loads(raw)
        except Exception:
            try:
                if _conn:
                    _conn.close()
            except Exception:
                pass
            _conn = None
            if attempt == 1:
                raise

HELP_TEXT = (
    "🛡 **Полный справочник команд @irisl_bot (1:1):**\n\n"
    "**👤 Профиль и социалка (для всех):**\n"
    "• `кто я` / `профиль` / `кто ты` / `инфо` — карточка участника\n"
    "• `+ник [имя]` / `-ник` / `о себе [текст]` — ник и описание в чате\n"
    "• `+` / `спасибо` / `-` (реплаем) — репутация участника\n"
    "• `брак` (реплаем) / `да` / `нет` / `развод` / `браки` — свадьбы и пары\n"
    "• `дуэль` (реплаем или `@user`) — дуэль на репутацию 🔫\n"
    "• `награды` — посмотреть награды участника 🏅\n\n"
    "**🍬 Экономика и кланы (для всех):**\n"
    "• `ферма` / `собрать` — добыть ириски (раз в 4 часа)\n"
    "• `мешок` / `передать [сумма]` / `топ мешок` — баланс и переводы\n"
    "• `создать клан [имя]` / `вступить в клан [имя]` / `выйти из клана` / `клан` / `топ кланов`\n\n"
    "**📊 Топы и мини-команды:**\n"
    "• `топ` / `топ реп` / `кто админ` / `правила` / `заметки` / `!имя`\n"
    "• `выбери А или Б` / `вероятность ...` / `шар ...` / `кубик` / `айди`\n\n"
    "**👮 Модерация и власть (только `@anonim`, `@creator` и их модеры):**\n"
    "• `повысить [1-5]` / `понизить` — ранги модераторов (только `@anonim` и `@creator`)\n"
    "• `варн [причина]` / `снять варн` — предупреждения (3/3 = автобан)\n"
    "• `мут [мин]` / `размут` / `бан` / `кик` / `разбан` / `-смс`\n"
    "• `выдать награду [текст]` / `заметка имя = текст` / `триггер фраза = ответ`\n"
    "• `+антиспам` / `-антиспам` / `закрыть чат` / `открыть чат` / `приветствие [текст]` / `установить правила [текст]`"
)

MSG_AUTHORS = {}

def extract_reply_to(chat_id, msg):
    rt = msg.get("reply_to_message")
    if isinstance(rt, dict) and rt:
        if not (rt.get("from") or {}).get("id"):
            mid = rt.get("message_id") or rt.get("id")
            cached = MSG_AUTHORS.get(f"{chat_id}:{mid}") if mid else None
            if cached:
                rt = dict(rt)
                rt["from"] = cached
        return rt
    rid = (
        msg.get("reply_to_msg_id")
        or msg.get("reply_to_message_id")
        or (msg.get("reply_to") or {}).get("reply_to_msg_id")
        or (msg.get("reply_to") or {}).get("message_id")
    )
    if rid:
        cached = MSG_AUTHORS.get(f"{chat_id}:{rid}")
        if cached:
            return {"message_id": rid, "from": cached}
    return {}

def run():
    try:
        pg_call("deleteWebhook", {"drop_pending_updates": False})
    except Exception:
        pass
    offset = 0
    try:
        me = pg_call("getMe").get("result", {})
        print(f"Чат-менеджер @{me.get('username')} (ID: {me.get('id')}) успешно запущен!", flush=True)
    except Exception as e:
        print("getMe warn:", e, flush=True)

    while True:
        try:
            upd = pg_call("getUpdates", {"offset": offset, "timeout": 0})
            results = upd.get("result", [])
            for item in results:
                offset = item["update_id"] + 1
                msg = item.get("message") or {}
                chat = msg.get("chat") or {}
                chat_id = chat.get("id")
                sender = msg.get("from") or {}
                if not chat_id:
                    continue

                if chat.get("type") in ("group", "supergroup"):
                    cfg = db_sync.get_chat_cfg(chat_id, chat.get("title") or "")
                    for nu in (msg.get("new_chat_members") or []):
                        if not nu.get("is_bot"):
                            db_sync.get_member(chat_id, nu["id"], nu.get("first_name") or "Новичок", nu.get("username") or "")
                            w_msg = cfg.get("welcome_text", "Добро пожаловать, {name}!").replace("{name}", nu.get("first_name") or "друг")
                            pg_call("sendMessage", {"chat_id": chat_id, "text": w_msg})

                if sender.get("is_bot"):
                    continue

                text = str(msg.get("text") or msg.get("caption") or "").strip()
                low = text.lower()
                if not text:
                    mid_m = msg.get("message_id") or msg.get("id")
                    if mid_m and chat.get("type") in ("group", "supergroup"):
                        m_chk = db_sync.get_member(chat_id, sender["id"], sender.get("first_name") or "Участник", sender.get("username") or "")
                        if not db_sync.is_creator(sender["id"], sender.get("username") or "") and (m_chk.get("is_banned") or time.time() < float(m_chk.get("muted_until", 0))):
                            r_del = pg_call("deleteMessage", {"chat_id": chat_id, "message_id": mid_m})
                            print("DEL_MEDIA:", r_del, flush=True)
                    continue
                print("IRIS_IN:", chat_id, sender.get("username"), repr(text), "KEYS:", list(msg.keys()), flush=True)
                mid_cur = msg.get("message_id") or msg.get("id")
                if mid_cur and sender.get("id"):
                    MSG_AUTHORS[f"{chat_id}:{mid_cur}"] = sender
                    if len(MSG_AUTHORS) > 2000:
                        MSG_AUTHORS.pop(next(iter(MSG_AUTHORS)))
                reply_to = extract_reply_to(chat_id, msg)

                if db_sync.is_creator(sender.get("id"), sender.get("username") or "") and low.startswith("/setdbkey "):
                    k = text.split(None, 1)[1].strip()
                    db_sync.set_sb_key(k)
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "✅ Ключ Supabase сохранён! Синхронизация активна."})
                    continue

                if low in ("пинг", "ping", "бот", "ирис"):
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "✅ На месте! Все модули работают."})
                    continue

                if low in ("/start", "/help", "хелп", "помощь", "команды", "все команды"):
                    pg_call("sendMessage", {"chat_id": chat_id, "text": HELP_TEXT})
                    continue

                if chat.get("type") in ("group", "supergroup"):
                    m_obj = db_sync.get_member(chat_id, sender["id"], sender.get("first_name") or "Участник", sender.get("username") or "")
                    m_obj["msgs_count"] = m_obj.get("msgs_count", 0) + 1
                    db_sync.save_member(m_obj)

                mod_res = mod_commands.handle_moderation(pg_call, chat_id, msg, sender, text, low, reply_to)
                if mod_res is not None:
                    if mod_res:
                        pg_call("sendMessage", {"chat_id": chat_id, "text": mod_res})
                    continue

                ext_res = iris_extra.handle_extra(pg_call, chat_id, msg, sender, text, low, reply_to)
                if ext_res:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": ext_res})
                    continue

                soc_res = social_commands.handle_social(chat_id, sender, text, low, reply_to)
                if soc_res:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": soc_res})
                    continue

            time.sleep(0.05 if results else 0.15)
        except Exception as err:
            print("Loop err:", err, flush=True)
            time.sleep(1)

if __name__ == "__main__":
    run()

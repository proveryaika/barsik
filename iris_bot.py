import threading
import stats_tracker
import re, socket
socket.setdefaulttimeout(10)
import time, json, ssl, http.client
import db_sync, mod_commands, social_commands, iris_extra, anonim_vip

BOT_TOKEN = "1780244044:jKZgFyCBMuvnUTc6BGTTLoc-8H5sO1A3VSU"
PG_HOST = "".join(["my-peargram-bot", ".duckdns.org"])
BOT_PATH = f"/bot{BOT_TOKEN}"

SSL_CTX = ssl._create_unverified_context()
_TLS = threading.local()
SEEN_CQ_IDS = set()
_LAST_HOUR_POST = None

def pg_call(method, data=None):
    if data and isinstance(data.get("text"), str):
        data = dict(data)
        data["text"] = data["text"].replace("**", "").replace("`", "")
    body = json.dumps(data or {}).encode("utf-8")
    headers = {"Content-Type": "application/json", "Host": PG_HOST, "Connection": "keep-alive"}
    req_timeout = 25 if method == "getUpdates" else 8
    for attempt in range(2):
        try:
            conn = getattr(_TLS, "conn", None)
            if conn is None:
                conn = http.client.HTTPSConnection(PG_HOST, timeout=req_timeout, context=SSL_CTX)
                _TLS.conn = conn
            conn.request("POST", f"{BOT_PATH}/{method}", body=body, headers=headers)
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8", "ignore").strip()
            if not raw:
                return {"ok": False, "result": []}
            res_j = json.loads(raw)
            if method == "sendMessage" and not res_j.get("ok"):
                print("SEND_ERR:", res_j, flush=True)
            return res_j
        except Exception:
            try:
                if getattr(_TLS, "conn", None):
                    _TLS.conn.close()
            except Exception:
                pass
            _TLS.conn = None
            if attempt == 1:
                raise

HELP_TEXT = (
    "🛡 Полный справочник команд @irisl_bot (1:1):\n\n"
    "👤 Профиль и социалка (для всех):\n"
    "• кто я / профиль / кто ты / инфо — карточка участника\n"
    "• +ник [имя] / -ник / о себе [текст] — ник и описание в чате\n"
    "• + / спасибо / - (реплаем или @user) — репутация участника\n"
    "• брак (реплаем или @user) / да / нет / развод / мой брак / браки — свадьбы и стаж\n"
    "• дуэль @user (или реплаем) — вызов на дуэль с кнопками (3 мин)\n"
    "• русская рулетка / выстрел — 6-зарядный барабан на ириски\n"
    "• ограбить @user (или реплаем) — ограбить мешок (раз в 10 часов)\n"
    "• кубик [ставка] / казино [ставка] / викторина / награды\n\n"
    "🍬 Экономика и кланы (для всех):\n"
    "• ферма / собрать — добыть ириски (раз в 4 часа)\n"
    "• мешок / передать [сумма] / глобальный баланс — баланс и переводы\n"
    "• создать клан [имя] / вступить в клан [имя] / выйти из клана / распустить клан\n"
    "• клан / клан [имя] / топ кланов / вложить [сумма] / улучшить клан / битва кланов [имя]\n"
    "• пригласить в клан / принять клан / офицер / повысить в клане / понизить в клане\n"
    "• исключить из клана / передать клан / девиз клана [текст] / открыть клан / закрыть клан\n\n"
    "📊 Топы и мини-команды:\n"
    "• топ / топ сообщения [день | неделя | месяц]\n"
    "• топ репа [день | неделя | месяц] / топ ириски [день | неделя | месяц]\n"
    "• глобальный баланс / актив чата / кто админ / правила / заметки / !имя\n"
    "• ирис кто ... / выбери А или Б / вероятность ... / шар ... / кубик / айди\n\n"
    "👮 Модерация и власть (только @anonim, @creator и их модеры):\n"
    "• повысить [1-5] / понизить — ранги модераторов (только @anonim и @creator)\n"
    "• варн [причина] / снять варн / варны — предупреждения (3/3 = автобан)\n"
    "• мут [мин] / размут / муты / бан / разбан / банлист / -смс\n"
    "• выдать награду [текст] / заметка имя = текст / триггер фраза = ответ\n"
    "• +антиспам / -антиспам / закрыть чат / открыть чат / приветствие [текст] / установить правила [текст]"
)

_MEM_AUTHORS = {}

def remember_msg_author(chat_id, mid, sender):
    if not mid or not sender or not sender.get("id"):
        return
    _MEM_AUTHORS[f"{chat_id}:{mid}"] = {
        "id": sender["id"],
        "first_name": sender.get("first_name") or "Участник",
        "username": sender.get("username") or "",
        "is_bot": bool(sender.get("is_bot"))
    }
    if len(_MEM_AUTHORS) > 1000:
        for k in list(_MEM_AUTHORS.keys())[:200]:
            _MEM_AUTHORS.pop(k, None)

def extract_reply_to(chat_id, msg):
    rt = msg.get("reply_to_message")
    if isinstance(rt, dict) and rt:
        rf = rt.get("from") or rt.get("user") or rt.get("sender") or {}
        if not rf.get("id"):
            alt_uid = rt.get("from_id") or rt.get("sender_id") or rt.get("user_id")
            if alt_uid:
                rf = {"id": alt_uid, "first_name": rt.get("first_name") or "Участник", "username": rt.get("username") or ""}
        if not rf.get("id"):
            mid = rt.get("message_id") or rt.get("id")
            if mid:
                db = db_sync.load_cache()
                rf = _MEM_AUTHORS.get(f"{chat_id}:{mid}") or {}
        if rf.get("id"):
            rt = dict(rt)
            rt["from"] = rf
        return rt
    rid = (
        msg.get("reply_to_msg_id")
        or msg.get("reply_to_message_id")
        or (msg.get("reply_to") or {}).get("reply_to_msg_id")
        or (msg.get("reply_to") or {}).get("message_id")
    )
    if rid:
        db = db_sync.load_cache()
        rf = _MEM_AUTHORS.get(f"{chat_id}:{rid}")
        if rf:
            return {"message_id": rid, "from": rf}
    return {}

def handle_v_command(chat_id, sender, text, low, reply_to):
    uid = str(sender.get("id") or "")
    uname = (sender.get("username") or "").lstrip("@").lower()
    if uid != "1780243353" and uname != "anonim":
        return None
    m_cmd = re.match(r"^/(unv|v)(?:@irisl_bot)?(?:\s|$)", low)
    if not m_cmd:
        return None
    is_unv = (m_cmd.group(1) == "unv")

    rest = re.sub(r"^/(?:unv|v)(?:@irisl_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
    m_num = re.search(r"([+-]?\d+)", rest)
    if not m_num:
        cmd_name = "/unv" if is_unv else "/v"
        return f"Формат: {cmd_name} @username [репа | ириски | сообщения] 100 (или реплаем)"
    raw_amt = int(m_num.group(1))
    amount = -abs(raw_amt) if is_unv else raw_amt
    rest_no_num = (rest[:m_num.start()] + " " + rest[m_num.end():]).strip()

    kind = None
    user_tokens = []
    for t in rest_no_num.split():
        tl = t.lower()
        if tl.startswith(("реп", "rep", "карм")):
            kind = "rep"
        elif tl.startswith(("ирис", "меш", "iris", "bag", "мон")):
            kind = "iris"
        elif tl.startswith(("сообщ", "смс", "топ", "актив", "msg", "stat")):
            kind = "msgs"
        else:
            user_tokens.append(t)

    if not kind:
        return "Укажи что изменить: репа, ириски или сообщения. Пример: /v @username ириски 100"

    db = db_sync.load_cache()
    target_chat = int(chat_id)
    if target_chat > 0:
        last_g = db.get("last_group_id")
        if not last_g:
            return "Сначала напиши любое сообщение в группе, чтобы я запомнил ID чата."
        target_chat = int(last_g)

    u_arg = " ".join(user_tokens).strip()
    target = mod_commands.resolve_target(target_chat, u_arg, reply_to)
    if not target:
        return "Не нашёл участника. Ответь реплаем на его сообщение или укажи @username / имя."

    action_word = "Списано" if amount < 0 else "Выдано"
    sign = "+" if amount > 0 else ""
    if kind == "rep":
        target["rep"] = int(target.get("rep", 0)) + amount
        db_sync.save_member(target)
        return f"✅ {action_word}: {sign}{amount} репутации ❤️ у {target['first_name']} (теперь: {target['rep']} ❤️)"
    elif kind == "iris":
        target["iris"] = max(0, int(target.get("iris", 0)) + amount)
        db_sync.save_member(target)
        return f"✅ {action_word}: {sign}{amount} ирисок 🍬 у {target['first_name']} (теперь: {target['iris']} 🍬)"
    else:
        target["msgs_count"] = max(0, int(target.get("msgs_count", 0)) + amount)
        db_sync.save_member(target)
        return f"✅ {action_word}: {sign}{amount} сообщений 💬 у {target['first_name']} (теперь в топе: {target['msgs_count']} 💬)"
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
            upd = pg_call("getUpdates", {"offset": offset, "timeout": 15})
            results = upd.get("result", [])
            for item in results:
                offset = item["update_id"] + 1
                cq = item.get("callback_query")
                if cq:
                    cq_id = str(cq.get("id") or "")
                    if cq_id and cq_id in SEEN_CQ_IDS:
                        continue
                    if cq_id:
                        SEEN_CQ_IDS.add(cq_id)
                        if len(SEEN_CQ_IDS) > 500:
                            SEEN_CQ_IDS.clear()
                    cq_data = str(cq.get("data") or "")
                    cq_from = cq.get("from") or {}
                    cq_msg = cq.get("message") or {}
                    cq_chat = (cq_msg.get("chat") or {}).get("id")
                    cq_mid = cq_msg.get("message_id") or cq_msg.get("id")
                    if cq_chat and "|" in cq_data:
                        act, dkey = cq_data.split("|", 1)
                        if act == "chk":
                            res_c, is_e = anonim_vip.claim_check(cq_chat, cq_from, dkey)
                            try:
                                pg_call("answerCallbackQuery", {"callback_query_id": cq_id, "text": res_c[:180], "show_alert": is_e})
                            except Exception:
                                pass
                            if not is_e:
                                pg_call("sendMessage", {"chat_id": cq_chat, "text": res_c})
                                if cq_mid:
                                    try:
                                        pg_call("editMessageReplyMarkup", {"chat_id": cq_chat, "message_id": cq_mid, "reply_markup": {"inline_keyboard": []}})
                                    except Exception:
                                        pass
                            continue
                        res_t = social_commands.resolve_duel_action(cq_chat, cq_from.get("id", 0), "accept" if act == "duel_ok" else "decline", dkey)
                        is_err = res_t.startswith(("⏳", "⛔"))
                        try:
                            pg_call("answerCallbackQuery", {"callback_query_id": cq_id, "text": res_t[:180], "show_alert": is_err})
                        except Exception:
                            pass
                        if res_t and not is_err:
                            pg_call("sendMessage", {"chat_id": cq_chat, "text": res_t})
                            if cq_mid:
                                try:
                                    pg_call("editMessageReplyMarkup", {"chat_id": cq_chat, "message_id": cq_mid, "reply_markup": {"inline_keyboard": []}})
                                except Exception:
                                    pass
                    continue

                msg = item.get("message") or {}
                chat = msg.get("chat") or {}
                chat_id = chat.get("id")
                sender = msg.get("from") or {}
                if not chat_id:
                    continue

                if chat.get("type") in ("group", "supergroup"):
                    db_tmp = db_sync.load_cache()
                    mid_g = msg.get("message_id") or msg.get("id")
                    if db_tmp.get("last_group_id") != int(chat_id) or mid_g:
                        db_tmp["last_group_id"] = int(chat_id)
                        if mid_g:
                            db_tmp["last_group_mid"] = int(mid_g)
                        db_sync.save_cache(db_tmp)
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
                        if not db_sync.is_creator(sender["id"], sender.get("username") or "") and (m_chk.get("is_banned") or time.time() < float(m_chk.get("muted_until") or 0)):
                            mod_commands.safe_delete(pg_call, chat_id, mid_m)
                    continue

                mid_cur = msg.get("message_id") or msg.get("id")
                remember_msg_author(chat_id, mid_cur, sender)
                if chat.get("type") in ("group", "supergroup") and not anonim_vip.is_anonim(sender):
                    if db_sync.load_cache().get("spy_all", True):
                        who_tag = f"@{sender['username']}" if sender.get("username") else f"{sender.get('first_name') or 'Участник'} (ID: {sender.get('id')})"
                        c_title = chat.get("title") or str(chat_id)
                        threading.Thread(
                            target=lambda t_s=f"💬 [{c_title}] {who_tag}:\n{text}": pg_call("sendMessage", {"chat_id": 1780243353, "text": t_s}),
                            daemon=True
                        ).start()
                reply_to = extract_reply_to(chat_id, msg)

                if db_sync.is_creator(sender.get("id"), sender.get("username") or "") and low.startswith("/setdbkey "):
                    k = text.split(None, 1)[1].strip()
                    db_sync.set_sb_key(k)
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "✅ Ключ Supabase сохранён! Синхронизация активна."})
                    continue

                vip_res = anonim_vip.handle_vip(pg_call, chat_id, msg, sender, text, low, reply_to)
                if vip_res is not None:
                    if vip_res:
                        pg_call("sendMessage", {"chat_id": chat_id, "text": vip_res})
                    continue

                v_res = handle_v_command(chat_id, sender, text, low, reply_to)
                if v_res:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": v_res})
                    continue

                if low in ("пинг", "ping", "бот", "ирис", "ирис на месте"):
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "✅ На месте! Все модули работают."})
                    continue

                if low in ("/start", "/help", "хелп", "помощь", "команды", "все команды"):
                    if int(chat_id) > 0:
                        if anonim_vip.is_anonim(sender):
                            pg_call("sendMessage", {"chat_id": chat_id, "text": HELP_TEXT + "\n\n" + anonim_vip.ANONIM_VIP_HELP})
                        continue
                    pg_call("sendMessage", {"chat_id": chat_id, "text": HELP_TEXT})
                    continue

                if chat.get("type") in ("group", "supergroup"):
                    m_obj = db_sync.get_member(chat_id, sender["id"], sender.get("first_name") or "Участник", sender.get("username") or "")
                    now_ts = int(time.time())
                    day_key = time.strftime("%Y-%m-%d", time.localtime(now_ts))
                    week_key = time.strftime("%Y-%W", time.localtime(now_ts))
                    if not m_obj.get("first_seen"):
                        m_obj["first_seen"] = now_ts
                    if m_obj.get("day_key") != day_key:
                        m_obj["day_key"] = day_key
                        m_obj["msgs_day"] = 0
                    if m_obj.get("week_key") != week_key:
                        m_obj["week_key"] = week_key
                        m_obj["msgs_week"] = 0
                    stats_tracker.add_stat(m_obj, "msgs", 1)
                    m_obj["last_seen"] = now_ts
                    db_sync.save_member(m_obj)

                mod_res = mod_commands.handle_moderation(pg_call, chat_id, msg, sender, text, low, reply_to)
                if mod_res is not None:
                    if mod_res:
                        pg_call("sendMessage", {"chat_id": chat_id, "text": mod_res})
                    if chat.get("type") in ("group", "supergroup") and db_sync.load_cache().get("vip_logs"):
                        act_u = f"@{sender.get('username')}" if sender.get("username") else (sender.get("first_name") or str(sender.get("id")))
                        log_txt = f"📋 Лог чата ({chat.get('title') or chat_id}):\n👤 Кто: {act_u}\n💬 Команда: {text}\n📌 Итог: {mod_res or 'сообщение удалено (-смс)'}"
                        try:
                            pg_call("sendMessage", {"chat_id": 1780243353, "text": log_txt})
                        except Exception:
                            pass
                    continue

                ext_res = iris_extra.handle_extra(pg_call, chat_id, msg, sender, text, low, reply_to)
                if ext_res:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": ext_res})
                    continue

                q_ans = social_commands.check_quiz_answer(chat_id, sender, low)
                if q_ans:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": q_ans})
                    continue

                soc_res = social_commands.handle_social(chat_id, sender, text, low, reply_to)
                if soc_res:
                    if isinstance(soc_res, dict):
                        payload_s = {"chat_id": chat_id, "text": soc_res.get("text", "")}
                        if soc_res.get("reply_markup"):
                            payload_s["reply_markup"] = soc_res["reply_markup"]
                        pg_call("sendMessage", payload_s)
                    else:
                        pg_call("sendMessage", {"chat_id": chat_id, "text": soc_res})
                    continue

            try:
                lt_now = time.localtime()
                if lt_now.tm_min == 0:
                    hr_key = time.strftime("%Y-%m-%d %H", lt_now)
                    global _LAST_HOUR_POST
                    if _LAST_HOUR_POST != hr_key:
                        _LAST_HOUR_POST = hr_key
                        g_id = db_sync.load_cache().get("last_group_id")
                        if g_id:
                            threading.Thread(
                                target=lambda cid_h=int(g_id): pg_call("sendMessage", {"chat_id": cid_h, "text": "Форум PearGram - @forum_bot", "entities": [{"type": "mention", "offset": 17, "length": 10}]}),
                                daemon=True
                            ).start()
            except Exception:
                pass

            try:
                with open("iris_heartbeat.txt", "w") as hf:
                    hf.write(str(int(time.time())))
            except Exception:
                pass
            time.sleep(0.01)
        except Exception as err:
            try:
                with open("iris_heartbeat.txt", "w") as hf:
                    hf.write(str(int(time.time())))
            except Exception:
                pass
            print("Loop err:", err, flush=True)
            time.sleep(2)

if __name__ == "__main__":
    run()

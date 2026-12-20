import time, json, os, re, random, ssl, http.client, subprocess, uuid
import cat_games, barsik_ai

BOT_TOKEN = "1780244033:1uDsPt-6YONHgrjtwFQ3Hvspv7FVbaZlKYN"
PG_HOST = "".join(["my-peargram-bot", ".duckdns.org"])
BOT_PATH = f"/bot{BOT_TOKEN}"

OWNER_ID = "1780243353"
OWNER_USER = "anonim"

SSL_CTX = ssl._create_unverified_context()
_conn = None

def pg_call(method, data=None):
    global _conn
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

def send_reply(chat_id, text, msg_id=None):
    payload = {"chat_id": chat_id, "text": text}
    if msg_id:
        payload["reply_to_message_id"] = msg_id
    res = pg_call("sendMessage", payload)
    if not res.get("ok") and msg_id:
        res = pg_call("sendMessage", {"chat_id": chat_id, "text": text})
    return res

def pg_send_file(method, chat_id, field_name, file_path, filename, mime_type):
    boundary = "----BarsikBoundary" + uuid.uuid4().hex
    with open(file_path, "rb") as f:
        fb = f.read()
    body = b"".join([
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{chat_id}\r\n".encode("utf-8"),
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field_name}\"; filename=\"{filename}\"\r\nContent-Type: {mime_type}\r\n\r\n".encode("utf-8") + fb + b"\r\n",
        f"--{boundary}--\r\n".encode("utf-8")
    ])
    conn = http.client.HTTPSConnection(PG_HOST, timeout=25, context=SSL_CTX)
    conn.request("POST", f"{BOT_PATH}/{method}", body=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "Content-Length": str(len(body))})
    raw = conn.getresponse().read().decode("utf-8", "ignore")
    conn.close()
    return json.loads(raw) if raw.strip() else {"ok": False}

def build_profile_track(file_id, raw_title):
    uid = uuid.uuid4().hex[:8]
    in_f = f"raw_{uid}.bin"
    artist, title = [x.strip() for x in raw_title.split(" - ", 1)] if " - " in raw_title else ("Barsik Records", raw_title.strip())
    safe_name = re.sub(r'[\\/:*?"<>|]', "", f"{artist} - {title}").strip() or "track"
    out_mp3 = f"{safe_name}_{uid}.mp3"
    try:
        info = pg_call("getFile", {"file_id": file_id})
        fpath = (info.get("result") or {}).get("file_path")
        if not fpath:
            raise RuntimeError("Не удалось получить файл от сервера")
        conn = http.client.HTTPSConnection(PG_HOST, timeout=25, context=SSL_CTX)
        conn.request("GET", f"/file/bot{BOT_TOKEN}/{fpath}")
        data = conn.getresponse().read()
        conn.close()
        with open(in_f, "wb") as f:
            f.write(data)
        subprocess.run([
            "ffmpeg", "-y", "-i", in_f, "-vn", "-c:a", "libmp3lame", "-b:a", "320k",
            "-metadata", f"title={title}", "-metadata", f"artist={artist}", "-metadata", "album=PearGram Music", out_mp3
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=30)
        return out_mp3, f"{safe_name}.mp3"
    finally:
        if os.path.exists(in_f):
            try:
                os.remove(in_f)
            except Exception:
                pass

CITIES = [
    "Абакан", "Адлер", "Азов", "Актау", "Актобе", "Алматы", "Альметьевск", "Анапа", "Ангарск", "Арзамас", "Армавир", "Архангельск", "Астана", "Астрахань", "Амстердам", "Афины",
    "Балаково", "Балашиха", "Барнаул", "Батайск", "Белгород", "Бердск", "Берлин", "Бийск", "Бишкек", "Благовещенск", "Братск", "Брест", "Брянск", "Баку", "Барселона",
    "Великий Новгород", "Вена", "Видное", "Вильнюс", "Владивосток", "Владикавказ", "Владимир", "Волгоград", "Волгодонск", "Волжский", "Вологда", "Воркута", "Воронеж", "Выборг", "Варшава",
    "Гатчина", "Геленджик", "Гомель", "Гродно", "Грозный", "Гамбург", "Гонконг",
    "Дербент", "Дзержинск", "Дмитров", "Долгопрудный", "Домодедово", "Донецк", "Дубна", "Душанбе", "Дубай",
    "Евпатория", "Ейск", "Екатеринбург", "Елец", "Ессентуки", "Ереван",
    "Железногорск", "Жуковский", "Женева",
    "Зеленоград", "Златоуст",
    "Иваново", "Ижевск", "Иркутск", "Истра", "Йошкар-Ола",
    "Казань", "Калининград", "Калуга", "Камышин", "Каспийск", "Кемерово", "Керчь", "Киров", "Кисловодск", "Клин", "Ковров", "Коломна", "Королёв", "Кострома", "Красногорск", "Краснодар", "Красноярск", "Курган", "Курск", "Кызыл", "Киев",
    "Липецк", "Лобня", "Луганск", "Люберцы", "Лондон", "Лиссабон",
    "Магадан", "Магнитогорск", "Майкоп", "Махачкала", "Миасс", "Минск", "Москва", "Мурманск", "Муром", "Мытищи", "Мадрид", "Милан",
    "Набережные Челны", "Назрань", "Нальчик", "Находка", "Нефтекамск", "Нижневартовск", "Нижнекамск", "Нижний Новгород", "Нижний Тагил", "Новокузнецк", "Новороссийск", "Новосибирск", "Новый Уренгой", "Ногинск", "Норильск", "Ноябрьск",
    "Обнинск", "Одинцово", "Омск", "Орёл", "Оренбург", "Орск", "Одесса", "Осло",
    "Пенза", "Пермь", "Петрозаводск", "Подольск", "Псков", "Пушкино", "Пятигорск", "Париж", "Пекин", "Прага",
    "Раменское", "Реутов", "Ростов-на-Дону", "Рыбинск", "Рязань", "Рига", "Рим",
    "Салават", "Самара", "Санкт-Петербург", "Саранск", "Саратов", "Севастополь", "Северодвинск", "Сергиев Посад", "Серпухов", "Симферополь", "Смоленск", "Сочи", "Ставрополь", "Старый Оскол", "Стерлитамак", "Сургут", "Сызрань", "Сыктывкар", "Сеул", "Стамбул",
    "Таганрог", "Тамбов", "Тверь", "Тобольск", "Тольятти", "Томск", "Туапсе", "Тула", "Тюмень", "Таллин", "Ташкент", "Тбилиси", "Токио",
    "Улан-Удэ", "Ульяновск", "Уссурийск", "Уфа", "Ухта",
    "Феодосия", "Фрязино",
    "Хабаровск", "Ханты-Мансийск", "Химки", "Харьков", "Хельсинки",
    "Чебоксары", "Челябинск", "Череповец", "Черкесск", "Чехов", "Чита",
    "Шахты", "Щёлково", "Электросталь", "Элиста", "Энгельс", "Южно-Сахалинск", "Якутск", "Ялта", "Ярославль"
]

def normalize_city(w):
    return re.sub(r"[^а-я\- ]", "", w.lower().replace("ё", "е").replace("—", "-").replace("–", "-")).strip()

CITY_MAP = {normalize_city(c): c for c in CITIES}

def last_valid_letter(w):
    s = re.sub(r"[^а-я]", "", normalize_city(w))
    for ch in reversed(s):
        if ch not in ("ь", "ъ", "ы", "й"):
            return ch
    return s[-1] if s else ""

def is_owner_user(sender):
    if not sender:
        return False
    return str(sender.get("id") or "") == OWNER_ID or str(sender.get("username") or "").lstrip("@").lower() == OWNER_USER

local_chats = {}
known_groups = {}
owner_target_chat = None
bot_enabled = True

def load_groups_state():
    global known_groups, owner_target_chat
    try:
        db = cat_games.load_db()
        known_groups = dict(db.get("known_groups") or {})
        owner_target_chat = db.get("owner_target_chat") or (next(iter(known_groups)) if known_groups else None)
    except Exception:
        pass

def save_groups_state():
    try:
        db = cat_games.load_db()
        db["known_groups"] = known_groups
        db["owner_target_chat"] = owner_target_chat
        cat_games.save_db(db)
    except Exception:
        pass

def get_chat_state(cid):
    return local_chats.setdefault(str(cid), {"active": False, "used": set(), "need": "", "score": 0, "dialog_until": 0.0, "last_user": 0})
def run():
    global owner_target_chat, bot_enabled
    load_groups_state()
    try:
        pg_call("deleteWebhook", {"drop_pending_updates": False})
    except Exception:
        pass
    offset, bot_id = 0, None
    try:
        me = pg_call("getMe").get("result", {})
        bot_id = me.get("id")
        print(f"Бот @{me.get('username')} (ID: {bot_id}) успешно запущен!", flush=True)
    except Exception as e:
        print("getMe warn:", e, flush=True)

    while True:
        try:
            upd = pg_call("getUpdates", {"offset": offset, "timeout": 0})
            results = upd.get("result", [])
            for item in results:
                offset = item["update_id"] + 1
                mc = item.get("my_chat_member")
                if mc:
                    co = mc.get("chat") or {}
                    cid = co.get("id")
                    if cid and co.get("type") in ("group", "supergroup"):
                        known_groups[str(cid)] = co.get("title") or f"Чат {cid}"
                        if not owner_target_chat:
                            owner_target_chat = str(cid)
                        if (mc.get("new_chat_member") or {}).get("status") in ("member", "administrator"):
                            pg_call("sendMessage", {"chat_id": cid, "text": "Мяу всем! Я Барсик 🐱 Пишите `/tail` (хвост), `/battle` (битва) или просто болтайте со мной!"})
                    continue

                msg = item.get("message") or {}
                chat = msg.get("chat") or {}
                chat_id = chat.get("id")
                sender = msg.get("from") or {}
                if not chat_id or sender.get("is_bot"):
                    continue

                if chat.get("type") in ("group", "supergroup"):
                    old_t = known_groups.get(str(chat_id))
                    new_t = chat.get("title") or f"Чат {chat_id}"
                    if old_t != new_t or not owner_target_chat:
                        known_groups[str(chat_id)] = new_t
                        if not owner_target_chat:
                            owner_target_chat = str(chat_id)
                        save_groups_state()

                text = str(msg.get("text") or msg.get("caption") or "").strip()
                media_obj = msg.get("audio") or msg.get("document") or msg.get("voice") or msg.get("video")
                if not text and not media_obj:
                    continue

                print("INCOMING:", chat_id, chat.get("type"), repr(text), flush=True)
                sender_id = sender.get("id")
                sender_name = sender.get("first_name") or "друг"
                low = text.lower()
                reply_to = msg.get("reply_to_message") or {}
                is_reply_to_bot = (bot_id and (reply_to.get("from") or {}).get("id") == bot_id)
                mentions_barsik = ("барсик" in low) or ("barsik" in low) or low.startswith("/barsik") or low.startswith("/b")

                st = get_chat_state(chat_id)
                recent = st.setdefault("recent_msgs", [])
                if text and not text.startswith("/"):
                    recent.append({"id": str(sender_id), "uname": str(sender.get("username") or "").lstrip("@").lower(), "name": sender_name, "text": text})
                    if len(recent) > 25:
                        del recent[:-25]

                now = time.time()
                owner_flag = is_owner_user(sender)
                ignored = st.setdefault("ignored", set())
                suname = str(sender.get("username") or "").lstrip("@").lower()
                if not owner_flag and (str(sender_id) in ignored or (suname and suname in ignored)):
                    continue

                if owner_flag:
                    pending_title = st.get("pending_track_title")
                    if media_obj and (pending_title or low.startswith("/track") or low.startswith("/song")):
                        tt = re.sub(r"^/(?:track|song)(?:@barsik_bot)?\s*", "", text, flags=re.IGNORECASE).strip() or pending_title
                        if not tt:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Напиши: `/track Исполнитель - Название` 🎵"})
                            continue
                        st["pending_track_title"] = None
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"🎧 Собираю трек «{tt}» (320 kbps + ID3-теги)..."})
                        op = None
                        try:
                            op, cfn = build_profile_track(media_obj["file_id"], tt)
                            r = pg_send_file("sendDocument", chat_id, "document", op, cfn, "audio/mpeg")
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"✅ Готово! Трек **{cfn}** можно добавлять в профиль 🎶" if r.get("ok") else f"Ошибка: {r}"})
                        except Exception as te:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Ошибка сборки трека 😿 {te}"})
                        finally:
                            if op and os.path.exists(op):
                                try:
                                    os.remove(op)
                                except Exception:
                                    pass
                        continue

                    if low.startswith("/track") or low.startswith("/song"):
                        tn = re.sub(r"^/(?:track|song)(?:@barsik_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        if not tn:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Напиши: `/track Исполнитель - Название песни`, затем скинь файл 🎵"})
                            continue
                        st["pending_track_title"] = tn
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"🎵 Название «{tn}» запомнил! Теперь закинь аудио или видео файл 🐾"})
                        continue

                    if low.startswith("/off"):
                        bot_enabled = False
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "💤 Барсик выключен. Команды `/say` и `/on` работают, бро!"})
                        continue

                    if low.startswith("/on"):
                        bot_enabled = True
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "☀️ Мяу! Барсик проснулся и снова в строю, бро! 🐱"})
                        continue

                    if low.startswith("/chats"):
                        if not known_groups:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Пока не вижу групп. Напиши что-нибудь в группе с Барсиком 🐾"})
                            continue
                        gl = [f"{i}. {gt} (ID: {gid}){' ✅' if str(owner_target_chat) == str(gid) else ''}" for i, (gid, gt) in enumerate(known_groups.items(), 1)]
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "📋 Чаты Барсика:\n" + "\n".join(gl) + "\n\nВыбрать: `/chat 1`"})
                        continue

                    if low.startswith("/chat "):
                        arg = text[6:].strip()
                        gi = list(known_groups.items())
                        cid_sel = gi[int(arg) - 1][0] if (arg.isdigit() and 1 <= int(arg) <= len(gi)) else (arg if (arg in known_groups or arg.lstrip("-").isdigit()) else None)
                        if cid_sel:
                            known_groups.setdefault(cid_sel, f"Чат {cid_sel}")
                            owner_target_chat = cid_sel
                            save_groups_state()
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"🎯 Целевой чат: {known_groups[cid_sel]} ({cid_sel})"})
                        else:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Не нашёл такой чат. Список: `/chats` 🐾"})
                        continue

                    if low.startswith("/say"):
                        if chat.get("type") != "private":
                            try:
                                pg_call("deleteMessage", {"chat_id": chat_id, "message_id": msg["message_id"]})
                            except Exception:
                                pass
                            pg_call("sendMessage", {"chat_id": OWNER_ID, "text": "Бро, `/say` пиши мне сюда в личку 🐱"})
                            continue
                        stxt = re.sub(r"^/say(?:@barsik_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        tgid = owner_target_chat or (next(iter(known_groups)) if known_groups else None)
                        if not stxt or not tgid:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Напиши `/say текст` (и убедись, что группа есть в `/chats`) 🐾"})
                            continue
                        pg_call("sendMessage", {"chat_id": int(tgid) if str(tgid).lstrip("-").isdigit() else tgid, "text": stxt})
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"✅ Отправлено в «{known_groups.get(str(tgid), tgid)}»: {stxt}"})
                        continue

                    if low.startswith("/chatmode"):
                        cm = re.sub(r"^/chatmode(?:@barsik_bot)?\s*", "", low).strip()
                        if cm not in ("all", "auto"):
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Выбери: `/chatmode all` (отвечать на КАЖДОЕ сообщение в чате) или `/chatmode auto` (умный режим: вопросы + половина сообщений) 🐾"})
                            continue
                        st["chatmode"] = cm
                        if owner_target_chat:
                            get_chat_state(owner_target_chat)["chatmode"] = cm
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"💬 Режим общения в чате: **{cm.upper()}** ✅"})
                        continue

                    if low.startswith("/mood"):
                        ma = re.sub(r"^/mood(?:@barsik_bot)?\s*", "", low).strip().replace("ё", "е")
                        lbs = {"добрый": "Ласковый мурлыка 😻", "дерзкий": "Дерзкий уличный кот 😼", "ученый": "Учёный профессор 🎓", "база": "Стандартный Барсик 🐱"}
                        if ma not in lbs:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Выбери: `/mood добрый`, `/mood дерзкий`, `/mood ученый` или `/mood база` 🐾"})
                            continue
                        st["mood_name"] = ma
                        st["history"] = []
                        if owner_target_chat:
                            gst = get_chat_state(owner_target_chat)
                            gst["mood_name"] = ma
                            gst["history"] = []
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"Характер переключён на: **{lbs[ma]}** 🐾"})
                        continue
                    if low.startswith("/language") or low.startswith("/lang"):
                        la = re.sub(r"^/(?:language|lang)(?:@barsik_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        if not la:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"🌍 Язык сейчас: **{st.get('lang') or 'русский'}**\nПример: `/language немецкий` | Сброс: `/language русский`"})
                            continue
                        val = "" if la.lower() in ("русский", "ru", "сброс", "база", "off") else la
                        st["lang"] = val
                        st["history"] = []
                        if owner_target_chat:
                            gst = get_chat_state(owner_target_chat)
                            gst["lang"] = val
                            gst["history"] = []
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"🌍 Язык переключён на: **{val or 'русский'}**!"})
                        continue

                    if low.startswith("/roast"):
                        tgid = owner_target_chat if (chat.get("type") == "private" and owner_target_chat) else chat_id
                        tst = get_chat_state(tgid)
                        arg = re.sub(r"^/roast(?:@barsik_bot)?\s*", "", low).strip().lstrip("@")
                        if not arg and reply_to:
                            rf = reply_to.get("from") or {}
                            arg = str(rf.get("username") or rf.get("id") or "").lstrip("@").lower()
                        rec = tst.get("recent_msgs", [])
                        ul = [m["text"] for m in rec if arg and (m["uname"] == arg or m["id"] == arg or m["name"].lower() == arg)]
                        tl = f"@{arg}" if arg else (rec[-1]["name"] if rec else "участника")
                        if not ul and rec:
                            ul = [rec[-1]["text"]]
                        ans = barsik_ai.ask_barsik(tst, "бро", f"Сделай смешную стендап-прожарку для {tl} по фразам: {' | '.join(ul[-6:])}", True)
                        pg_call("sendMessage", {"chat_id": tgid, "text": f"🔥 Прожарка для {tl}:\n\n{ans}"})
                        continue

                    if low.startswith("/judge"):
                        tgid = owner_target_chat if (chat.get("type") == "private" and owner_target_chat) else chat_id
                        tst = get_chat_state(tgid)
                        rec = tst.get("recent_msgs", [])[-15:]
                        dump = "\n".join(f"{m['name']}: {m['text']}" for m in rec)
                        ans = barsik_ai.ask_barsik(tst, "бро", f"Разбери спор по фактам и скажи кто прав:\n{dump}", True)
                        pg_call("sendMessage", {"chat_id": tgid, "text": f"⚖️ Вердикт Барсика:\n\n{ans}"})
                        continue

                    if low.startswith("/ignore") or low.startswith("/unignore"):
                        is_u = low.startswith("/unignore")
                        tgid = owner_target_chat if (chat.get("type") == "private" and owner_target_chat) else chat_id
                        t_ign = get_chat_state(tgid).setdefault("ignored", set())
                        arg = re.sub(r"^/(?:un)?ignore(?:@barsik_bot)?\s*", "", low).strip().lstrip("@")
                        if not arg and reply_to:
                            rf = reply_to.get("from") or {}
                            arg = str(rf.get("username") or rf.get("id") or "").lstrip("@").lower()
                        if not arg:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"В игноре целевого чата: {', '.join(t_ign) if t_ign else 'пусто'} 🐾"})
                            continue
                        if is_u or arg in t_ign:
                            t_ign.discard(arg)
                            ignored.discard(arg)
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Снял игнор с @{arg} 🐱"})
                        else:
                            t_ign.add(arg)
                            ignored.add(arg)
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Игнорирую @{arg} в группе 😼"})
                        continue

                    if low.startswith("/addkey"):
                        nk = re.sub(r"^/addkey(?:@barsik_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        if nk:
                            lbl = barsik_ai.save_new_api_key(nk)
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"✅ Ключ добавлен ({lbl})!"})
                        continue

                    if low.startswith("/status"):
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"🐾 Статус Барсика:\n• Состояние: {'включён ✅' if bot_enabled else 'выключен 💤'}\n• Режим: {st.get('mood_name', 'база')} | Язык: {st.get('lang') or 'русский'}\n• Групп: {len(known_groups)}"})
                        continue

                    if low.startswith("/reset"):
                        st.update({"history": [], "active": False, "used": set(), "need": "", "score": 0, "guess_num": None})
                        if owner_target_chat:
                            get_chat_state(owner_target_chat).update({"history": [], "active": False, "used": set(), "need": "", "score": 0, "guess_num": None})
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "Память и игры очищены (и в личке, и в группе), бро! 🐱"})
                        continue

                    if low.startswith("/leave"):
                        tgid = owner_target_chat if (chat.get("type") == "private" and owner_target_chat) else chat_id
                        if str(tgid) == str(OWNER_ID):
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Из лички выйти нельзя, выбери группу через `/chats` 🐾"})
                            continue
                        pg_call("sendMessage", {"chat_id": tgid, "text": "Слушаюсь, бро! Ухожу 🐾"})
                        pg_call("leaveChat", {"chat_id": tgid})
                        known_groups.pop(str(tgid), None)
                        if str(owner_target_chat) == str(tgid):
                            owner_target_chat = next(iter(known_groups)) if known_groups else None
                        save_groups_state()
                        if chat.get("type") == "private":
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"✅ Вышел из группы `{tgid}`"})
                        continue
                if not bot_enabled or not text:
                    continue

                gr = cat_games.handle_game_command(text, low, sender, reply_to)
                if gr:
                    send_reply(chat_id, gr, msg.get("message_id") if chat.get("type") != "private" else None)
                    continue

                smap = st.setdefault("user_stats", {})
                us = smap.setdefault(str(sender_id), {"name": sender_name, "msgs": 0})
                us["name"] = sender_name
                us["msgs"] += 1

                if low.startswith("/stats"):
                    top = sorted(smap.values(), key=lambda x: x["msgs"], reverse=True)[:7]
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "📊 Активность чата:\n" + "\n".join(f"{i+1}. {u['name']} — {u['msgs']}" for i, u in enumerate(top))})
                    continue

                if low.startswith("/start"):
                    st["dialog_until"] = now + 240
                    st["last_user"] = sender_id
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "Мяу! Я Барсик 🐱 Пиши `/tail` (хвост), `/battle` (кошачья битва), `/shop` (магазин), `/top` (топ) или просто общайся со мной!"})
                    continue

                if low.startswith("/guess") or (mentions_barsik and "угадай число" in low):
                    st["guess_num"] = random.randint(1, 100)
                    st["guess_tries"] = 0
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"Загадал число от 1 до 100! 🎲 Пиши вариант, {sender_name}"})
                    continue

                if st.get("guess_num"):
                    if "стоп число" in low:
                        st["guess_num"] = None
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "Закрыли угадайку 🐾"})
                        continue
                    if re.fullmatch(r"\d{1,3}", text.strip()):
                        num = int(text.strip())
                        st["guess_tries"] = st.get("guess_tries", 0) + 1
                        sec = st["guess_num"]
                        if num == sec:
                            tr = st["guess_tries"]
                            st["guess_num"] = None
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"В точку, {sender_name}! 🎉 Это {sec}! Угадал с {tr}-й попытки 🏆"})
                        else:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Моё число {'БОЛЬШЕ' if num < sec else 'МЕНЬШЕ'}, чем {num}"})
                        continue

                if st["active"] and any(w in low for w in ("стоп игра", "хватит играть", "/stop", "сдаюсь")):
                    sc = st["score"]
                    st.update({"active": False, "used": set(), "need": "", "score": 0})
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"Заканчиваем! Счёт: {sc} 🏆"})
                    continue

                if low.startswith("/play") or (mentions_barsik and any(w in low for w in ("поиграем", "играть", "в города"))):
                    fc = random.choice(CITIES)
                    nd = last_valid_letter(fc)
                    st.update({"active": True, "used": {normalize_city(fc)}, "need": nd, "score": 1})
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"Погнали в «Города»! 🏙 Я начинаю: {fc}. Тебе на «{nd.upper()}»!"})
                    continue

                if st["active"]:
                    cr = re.sub(r"^/c(?:@barsik_bot)?\s*", "", low)
                    cand = normalize_city(cr)
                    if cand and len(cand.split()) <= 3 and "?" not in text and not mentions_barsik:
                        if cand not in CITY_MAP:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Города «{cr.strip()}» не знаю 🐱 Назови на «{st['need'].upper()}»"})
                            continue
                        rc = CITY_MAP[cand]
                        if st["need"] and not cand.startswith(st["need"]):
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Нужен город на «{st['need'].upper()}» 🐾"})
                            continue
                        if cand in st["used"]:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"{rc} уже был! Назови другой 🐱"})
                            continue
                        st["used"].add(cand)
                        st["score"] += 1
                        nl = last_valid_letter(rc)
                        opts = [c for c in CITIES if normalize_city(c).startswith(nl) and normalize_city(c) not in st["used"]]
                        if not opts:
                            sc = st["score"]
                            st.update({"active": False, "used": set(), "need": "", "score": 0})
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Сдаюсь! Ты победил (счёт: {sc}) 🏆"})
                            continue
                        bc = random.choice(opts)
                        st["used"].add(normalize_city(bc))
                        st["score"] += 1
                        st["need"] = last_valid_letter(bc)
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"Принято: {rc} ✅ Мой город: {bc} (счёт: {st['score']}). Тебе на «{st['need'].upper()}» 🐾"})
                        continue

                in_dlg = (now < st.get("dialog_until", 0) and st.get("last_user") == sender_id)
                is_q_or_hi = ("?" in text) or any(w in low for w in ("привет", "здаров", "ку", "хай", "кот", "барс", "помоги", "скажи", "кто", "что", "как", "почему", "зачем"))
                cmode = st.get("chatmode", "auto")
                should_reply = (
                    mentions_barsik or is_reply_to_bot or chat.get("type") == "private" or in_dlg
                    or (cmode == "all")
                    or (is_q_or_hi and random.random() < 0.75)
                    or (random.random() < 0.45)
                )
                if should_reply:
                    st["dialog_until"] = now + (600 if owner_flag else 240)
                    st["last_user"] = sender_id
                    try:
                        pg_call("sendChatAction", {"chat_id": chat_id, "action": "typing"})
                    except Exception:
                        pass
                    ans = barsik_ai.ask_barsik(st, sender_name, text, owner_flag)
                    res_s = send_reply(chat_id, ans, msg.get("message_id") if chat.get("type") != "private" else None)
                    print("SENT_RES:", chat_id, res_s, flush=True)
                    continue

                if random.random() < 0.05:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "мяу"})

            time.sleep(0.05 if results else 0.15)
        except Exception as err:
            print("Loop err:", err, flush=True)
            time.sleep(1)

if __name__ == "__main__":
    run()

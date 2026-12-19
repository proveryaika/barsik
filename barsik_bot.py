import time, json, os, re, random, ssl, urllib.request

BOT_TOKEN = "1780244009:mDwDIz9fKr2zfrmFnXropa25239f-PSsxLH"
PG_HOST = "".join(["https://", "my-peargram-bot", ".duckdns.org"])
PG_API = f"{PG_HOST}/bot{BOT_TOKEN}"

# ВСТАВЬ СЮДА URL И КЛЮЧ НОВОГО SUPABASE (из Settings -> API)
SB_URL = ""
SB_KEY = ""

SSL_CTX = ssl._create_unverified_context()

CITIES = [
    "Астрахань", "Архангельск", "Анапа", "Алматы", "Астана", "Абакан", "Адлер",
    "Барнаул", "Белгород", "Брянск", "Берлин", "Баку", "Брест", "Бишкек",
    "Воронеж", "Владивосток", "Волгоград", "Вологда", "Вена", "Варшава",
    "Грозный", "Гомель", "Гродно", "Геленджик", "Гамбург",
    "Донецк", "Дербент", "Дубай", "Душанбе", "Дмитров",
    "Екатеринбург", "Ереван", "Ейск", "Ессентуки", "Елец",
    "Железногорск", "Жуковский", "Женева",
    "Зеленоград", "Златоуст", "Загреб",
    "Иркутск", "Ижевск", "Иваново", "Йошкар-Ола",
    "Казань", "Калининград", "Краснодар", "Красноярск", "Киров", "Курск", "Каир",
    "Липецк", "Лондон", "Лиссабон", "Луганск", "Люберцы",
    "Москва", "Мурманск", "Минск", "Магадан", "Махачкала", "Мадрид", "Милан",
    "Новосибирск", "Нижний Новгород", "Норильск", "Нальчик", "Новокузнецк",
    "Омск", "Оренбург", "Орёл", "Одесса", "Осло",
    "Пермь", "Пенза", "Псков", "Париж", "Прага", "Пятигорск", "Подольск",
    "Ростов-на-Дону", "Рязань", "Рим", "Рига", "Рыбинск",
    "Самара", "Саратов", "Сочи", "Смоленск", "Ставрополь", "Сургут", "Севастополь", "Стамбул",
    "Тверь", "Тула", "Тюмень", "Томск", "Ташкент", "Токио", "Тамбов", "Тольятти",
    "Уфа", "Ульяновск", "Улан-Удэ", "Уссурийск",
    "Хабаровск", "Химки", "Хельсинки", "Харьков",
    "Челябинск", "Чебоксары", "Чита", "Череповец",
    "Шахты", "Шанхай", "Штутгарт",
    "Элиста", "Электросталь", "Энгельс",
    "Южно-Сахалинск", "Юрга",
    "Ярославль", "Якутск", "Ялта"
]

MAT_RE = re.compile(
    r"(?:^|[^а-яёa-z])(?:"
    r"ху[йяеёию]|пизд|еба[лтн]|ёб|еб[уиа]|бля[тд]?|сук[аи]|сучк|муд[аио]|пидор|пидр|гандон|гондон|залуп|шлюх|хер[ня]?"
    r")(?:[а-яёa-z]*)",
    re.IGNORECASE
)

def has_profanity(text):
    clean = text.lower().replace("0", "о").replace("3", "е").replace("@", "а").replace("1", "и")
    return bool(MAT_RE.search(clean))
def pg_call(method, data=None):
    req = urllib.request.Request(
        f"{PG_API}/{method}",
        data=json.dumps(data or {}).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=15, context=SSL_CTX) as r:
        return json.loads(r.read().decode("utf-8"))

def sb_call(path, method="GET", body=None):
    if not SB_URL or not SB_KEY:
        return None
    try:
        req = urllib.request.Request(
            f"{SB_URL.rstrip('/')}/rest/v1/{path}",
            data=json.dumps(body).encode("utf-8") if body is not None else None,
            method=method,
            headers={
                "apikey": SB_KEY,
                "Authorization": f"Bearer {SB_KEY}",
                "Content-Type": "application/json",
                "Prefer": "return=representation"
            }
        )
        with urllib.request.urlopen(req, timeout=10, context=SSL_CTX) as r:
            txt = r.read().decode("utf-8")
            return json.loads(txt) if txt else []
    except Exception as e:
        print("SB warn:", e)
        return None

local_chats = {}

def get_chat_state(chat_id):
    cid = str(chat_id)
    if SB_URL and SB_KEY:
        rows = sb_call(f"barsik_chats?chat_id=eq.{cid}&select=*")
        if isinstance(rows, list) and rows:
            r = rows[0]
            return {
                "active": bool(r.get("game_active")),
                "used": set(r.get("used_cities") or []),
                "need": str(r.get("need_letter") or ""),
                "score": int(r.get("score") or 0),
                "msgs": int(r.get("messages_count") or 0)
            }
    return local_chats.setdefault(cid, {"active": False, "used": set(), "need": "", "score": 0, "msgs": 0})

def save_chat_state(chat_id, st):
    cid = str(chat_id)
    local_chats[cid] = st
    if SB_URL and SB_KEY:
        payload = {
            "chat_id": cid,
            "game_active": st["active"],
            "used_cities": list(st["used"]),
            "need_letter": st["need"],
            "score": st["score"],
            "messages_count": st["msgs"],
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        }
        upd = sb_call(f"barsik_chats?chat_id=eq.{cid}", "PATCH", payload)
        if isinstance(upd, list) and not upd:
            sb_call("barsik_chats", "POST", payload)

def last_valid_letter(word):
    w = re.sub(r"[^а-яё]", "", word.lower())
    for ch in reversed(w):
        if ch not in ("ь", "ъ", "ы", "й"):
            return ch
    return w[-1] if w else ""

def normalize_city(word):
    return re.sub(r"[^а-яё\- ]", "", word.lower()).strip()

def get_barsik_reply(text, sender_name):
    t = text.lower()
    if any(w in t for w in ("привет", "здаров", "даров", "ку", "хай", "хелло", "доброе утро", "добрый вечер", "добрый день")):
        return random.choice([
            f"Мяу, {sender_name}! Как сам?",
            f"Привет-привет, {sender_name}! Погладишь за ушком? 🐾",
            f"Здарова, {sender_name}! Я как раз проснулся после третьего сна.",
            f"Мур! Привет, {sender_name}, чем занимаешься?"
        ])
    if any(w in t for w in ("как дела", "как ты", "че как", "чё как", "как жизнь", "как сам")):
        return random.choice([
            "Поел вискаса, поспал на клавиатуре — жизнь удалась 🐱",
            "Нормально, хвост трубой! А у тебя как?",
            "Да потихоньку, лежу пузом кверху. Рассказывай, что нового?",
            "Отлично! Только вот мышку поймать не могу, лень..."
        ])
    if any(w in t for w in ("что делаешь", "че делаешь", "чё делаешь", "чем занят")):
        return random.choice([
            "Делаю вид, что я очень занятой кот 🐾",
            "Смотрю в пустую стену и думаю о смысле колбасы.",
            "Готовлюсь к ночному тыгыдыку по квартире!",
            "С тобой вот болтаю, мур."
        ])
    if any(w in t for w in ("кто ты", "ты кто", "расскажи о себе")):
        return "Я Барсик — главный кот этого чата! Могу поболтать или сыграть с тобой в «Города» (напиши: Барсик давай поиграем)."
    if any(w in t for w in ("хороший", "красава", "молодец", "люблю", "милый", "крутой", "лучший")):
        return random.choice([
            "Мур-мур-мур, спасибо 😻",
            "Засмущал кота... давай ещё комплиментов!",
            "Мяу! Ты тоже топчик 🐾"
        ])
    if any(w in t for w in ("дурак", "тупой", "лох", "бесишь", "плохой", "идиот")):
        return random.choice([
            "Сам такой! Сейчас в тапки нассу 😾",
            "Фыр-фыр! Не зли кота, минус вайб.",
            "Обидно вообще-то, я же просто кот..."
        ])
    if "?" in text:
        return random.choice([
            "Мяу, сложный вопрос... Дай подумать за миской сметаны.",
            "Хм, я думаю да! Но это не точно 🐾",
            "Кот говорит: действуй, всё получится!",
            "А ты сам как думаешь? Мур."
        ])
    return random.choice([
        "Мяу? Я весь во внимании 🐱",
        "Мур-мур, рассказывай дальше!",
        "Согласен, по-кошачьи одобряю 🐾",
        "Интересно стелешь... А давай в «Города» сыграем? Напиши: Барсик давай поиграем!"
    ])
def run():
    try:
        pg_call("deleteWebhook", {"drop_pending_updates": False})
    except Exception:
        pass
    offset = 0
    bot_id = None
    try:
        me = pg_call("getMe").get("result", {})
        bot_id = me.get("id")
        print(f"Бот @{me.get('username')} (ID: {bot_id}) успешно запущен!", flush=True)
    except Exception as e:
        print("getMe warn:", e, flush=True)

    while True:
        try:
            upd = pg_call("getUpdates", {"offset": offset, "timeout": 0})
            for item in upd.get("result", []):
                offset = item["update_id"] + 1
                msg = item.get("message") or {}
                chat = msg.get("chat") or {}
                chat_id = chat.get("id")
                sender = msg.get("from") or {}
                if not chat_id or sender.get("is_bot"):
                    continue

                text = str(msg.get("text") or "").strip()
                if not text:
                    continue

                sender_name = sender.get("first_name") or "друг"
                print(f"[IN] chat={chat_id} type={chat.get('type')} from={sender_name}: {text}", flush=True)
                low = text.lower()
                reply_to = msg.get("reply_to_message") or {}
                is_reply_to_bot = (bot_id and (reply_to.get("from") or {}).get("id") == bot_id)
                mentions_barsik = ("барсик" in low) or ("barsik" in low)

                st = get_chat_state(chat_id)
                st["msgs"] += 1

                if has_profanity(text):
                    save_chat_state(chat_id, st)
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"{sender_name}, смастерился, -аура"})
                    continue

                                if low.startswith("/leave") and str(sender.get("id")) == "1780243353":
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "Мяу, ухожу спать 🐾"})
                    pg_call("leaveChat", {"chat_id": chat_id})
                    continue

                if low.startswith("/start"):
                    save_chat_state(chat_id, st)
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": "Мяу! Я Барсик 🐱\nДобавляй меня в чаты — поболтаем! А если захочешь сыграть в «Города», просто напиши: Барсик давай поиграем"
                    })
                    continue

                if st["active"] and any(w in low for w in ("стоп игра", "хватит играть", "/stop", "выход из игры")):
                    score = st["score"]
                    st.update({"active": False, "used": set(), "need": "", "score": 0})
                    save_chat_state(chat_id, st)
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"Окей, заканчиваем! Мы назвали {score} городов. Было круто, мяу 🐾"})
                    continue

                if mentions_barsik and any(w in low for w in ("поиграем", "играть", "в города", "го в игру", "давай игру")):
                    first_city = random.choice(CITIES)
                    need = last_valid_letter(first_city)
                    st.update({"active": True, "used": {normalize_city(first_city)}, "need": need, "score": 1})
                    save_chat_state(chat_id, st)
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": f"Давай в «Города»! 🏙\nЯ начинаю: {first_city}.\nТебе на букву «{need.upper()}»! (Чтобы закончить, напиши: стоп игра)"
                    })
                    continue

                if st["active"]:
                    cand = normalize_city(re.sub(r"^/c(?:@barsik_chat_bot)?\s*", "", low))
                    if cand and len(cand.split()) <= 2 and not mentions_barsik:
                        if st["need"] and not cand.startswith(st["need"]):
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Не-а, мяу! Нужен город на букву «{st['need'].upper()}» 🐾"})
                            continue
                        if cand in st["used"]:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Этот город уже был! Назови другой 🐱"})
                            continue
                        st["used"].add(cand)
                        st["score"] += 1
                        next_letter = last_valid_letter(cand)
                        options = [c for c in CITIES if normalize_city(c).startswith(next_letter) and normalize_city(c) not in st["used"]]
                        if not options:
                            st.update({"active": False, "used": set(), "need": "", "score": 0})
                            save_chat_state(chat_id, st)
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Мяу... я сдаюсь, больше не знаю городов на «{next_letter.upper()}»! Ты победил! 🏆"})
                            continue
                        bot_city = random.choice(options)
                        st["used"].add(normalize_city(bot_city))
                        st["score"] += 1
                        st["need"] = last_valid_letter(bot_city)
                        save_chat_state(chat_id, st)
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"Принято! Мой город: {bot_city}.\nТебе на «{st['need'].upper()}» 🐾"})
                        continue

                if mentions_barsik or is_reply_to_bot or chat.get("type") == "private":
                    save_chat_state(chat_id, st)
                    pg_call("sendMessage", {"chat_id": chat_id, "text": get_barsik_reply(text, sender_name)})
                    continue

                save_chat_state(chat_id, st)
                if random.random() < 0.07:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "мяу"})

            time.sleep(1.2)
        except Exception as err:
            print("Loop err:", err, flush=True)
            time.sleep(2)

if __name__ == "__main__":
    run()

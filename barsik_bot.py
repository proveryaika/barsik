import time, json, os, re, random, ssl, http.client, urllib.parse

BOT_TOKEN = "1780244009:mDwDIz9fKr2zfrmFnXropa25239f-PSsxLH"
PG_HOST = "".join(["my-peargram-bot", ".duckdns.org"])
BOT_PATH = f"/bot{BOT_TOKEN}"

SB_URL = ""
SB_KEY = ""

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
            raw = resp.read().decode("utf-8")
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
def last_valid_letter(word):
    w = re.sub(r"[^а-яё]", "", word.lower())
    for ch in reversed(w):
        if ch not in ("ь", "ъ", "ы", "й"):
            return ch
    return w[-1] if w else ""

def normalize_city(word):
    return re.sub(r"[^а-яё\- ]", "", word.lower()).strip()

local_chats = {}

def get_chat_state(chat_id):
    cid = str(chat_id)
    return local_chats.setdefault(cid, {
        "active": False,
        "used": set(),
        "need": "",
        "score": 0,
        "topic": "",
        "dialog_until": 0.0,
        "last_user": 0
    })

def build_dialogue_reply(text, name, st):
    t = re.sub(r"@barsik_chat_bot", "", text.lower()).strip()
    topic = st.get("topic", "")

    if topic == "ask_mood":
        st["topic"] = "chatting"
        if any(w in t for w in ("норм", "хорошо", "отлично", "супер", "кайф", "топ", "прекрасно", "заеб", "збс")):
            return f"О, это по-нашему, {name}! Я тоже на чилле 🐾 Чем планируешь заняться дальше?"
        if any(w in t for w in ("плохо", "скучно", "грустно", "устал", "хреново", "фигово", "так себе")):
            return f"Эх, {name}, иди поглажу тебя лапкой 🐱 Хочешь развеселю или в «Города» рубанём?"
        return f"Понял тебя, {name}! А я вот думаю, поспать ещё часик или пойти тыгыдыкать 🐾 Ты как сам?"

    if topic == "ask_food":
        st["topic"] = "chatting"
        return f"Ммм, {t} звучит вкусно... Но сметанка и вискас всё равно вне конкуренции 😻 А ты готовить умеешь или чисто по доставкам?"

    if topic == "ask_activity":
        st["topic"] = "chatting"
        return f"Уважуха, {name}! А я весь день лежал на диване и контролировал, чтобы потолок не упал 🐱 Расскажи что-нибудь интересное из жизни!"

    if any(w in t for w in ("привет", "здаров", "даров", "хай", "хелло", "доброе утро", "добрый вечер", "добрый день", "ку")):
        st["topic"] = "ask_mood"
        return random.choice([
            f"Мяу, {name}! Наконец-то ты зашёл 🐱 Как настроение сегодня?",
            f"Здарова, {name}! Я как раз проснулся. Как дела вообще?",
            f"Привет-привет, {name}! Погладишь кота? Рассказывай, как день проходит!"
        ])

    if any(w in t for w in ("как дела", "как ты", "че как", "чё как", "как жизнь", "как сам")):
        st["topic"] = "ask_activity"
        return random.choice([
            f"У меня всё мур-мур, {name}! Поел, поспал, потыгыдыкал. А ты чем сейчас занимаешься?",
            f"Хвост трубой, {name}! Лежу пузом кверху 🐾 А у тебя какие движухи?",
            f"Да по кайфу всё! Только вот скучновато было без тебя. Чем занят, {name}?"
        ])

    if any(w in t for w in ("есть", "еда", "жрать", "голод", "кушать", "пицц", "шаурм", "пельмен", "чай", "кофе")):
        st["topic"] = "ask_food"
        return random.choice([
            f"О, про еду заговорили! У меня сразу ушки на макушке 😻 {name}, а какая твоя любимая еда?",
            "Мяу! Кто сказал «кушать»? Я первый в очереди к холодильнику! Что вкусного есть?"
        ])

    if any(w in t for w in ("скучно", "тоска", "нечего делать", "чем заняться")):
        st["topic"] = "chatting"
        return f"Если скучно, {name}, давай либо поболтаем о чём угодно, либо сыграем в «Города»! Напиши: Барсик давай поиграем 🐾"

    if any(w in t for w in ("анекдот", "шутк", "рассмеши", "прикол")):
        st["topic"] = "chatting"
        return random.choice([
            "Сидят два кота на крыше. Один другому: «Мяу». Второй: «Вот я и говорю — куда мир катится!» 😹",
            "Мой любимый вид спорта — бег с препятствиями в 3 часа ночи по спящему хозяину 🐾",
            "Если кот смотрит в пустой угол — не пугайся, он просто проверяет обновления матрицы 🐱"
        ])

    if any(w in t for w in ("спокойной ночи", "спать", "бай", "ушёл спать", "пока")):
        st["topic"] = ""
        st["dialog_until"] = 0.0
        return random.choice([
            f"Сладких снов, {name}! Я пойду поохраняю твой сон 🐾",
            f"Давай, {name}, отдыхай! А я как раз на ночной тыгыдык выхожу 🐱"
        ])

    if any(w in t for w in ("хороший", "красава", "молодец", "люблю", "милый", "крутой", "лучший", "топ")):
        st["topic"] = "chatting"
        return random.choice([
            f"Мур-мур-мур, {name}, засмущал кота 😻 Ты сам мега-хорош!",
            f"Ой всё, я растаял как пломбир на солнце 🐾 Расскажи ещё что-нибудь!"
        ])

    if "?" in text:
        st["topic"] = "chatting"
        return random.choice([
            f"Хм, {name}, хороший вопрос! По-кошачьи скажу: точно да, но с небольшой хитринкой 🐾 А ты сам как считаешь?",
            f"Мяу, дай подумать... Мне кажется, всё сложится лучшим образом! Почему ты об этом спросил, {name}?",
            f"Кот чувствует усами, что ответ положительный 🐱 Проверим?"
        ])

    st["topic"] = "chatting"
    return random.choice([
        f"Интересно говоришь, {name}! А что дальше было? 🐱",
        f"Мур-мур, я тебя полностью поддерживаю, {name} 🐾 Развивай мысль!",
        f"Ха, жиза вообще-то! У меня примерно так же каждый день происходит 😹 А у тебя часто так?",
        f"По-кошачьи одобряю! Кстати, {name}, ты больше сова или жаворонок?",
        f"Слушаю тебя внимательно, {name}, ушки на макушке 🐾 Продолжай!"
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
        print(f"Бот @{me.get('username')} (ID: {bot_id}) запущен на максимальной скорости!", flush=True)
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
                    c_obj = mc.get("chat") or {}
                    cid = c_obj.get("id")
                    st_new = (mc.get("new_chat_member") or {}).get("status", "")
                    if cid and c_obj.get("type") in ("group", "supergroup") and st_new in ("member", "administrator"):
                        pg_call("sendMessage", {
                            "chat_id": cid,
                            "text": "Мяу всем! Я Барсик 🐱 Пришёл поболтать и поиграть в «Города» (напишите: Барсик давай поиграем)."
                        })
                    continue

                msg = item.get("message") or {}
                chat = msg.get("chat") or {}
                chat_id = chat.get("id")
                sender = msg.get("from") or {}
                if not chat_id or sender.get("is_bot"):
                    continue

                text = str(msg.get("text") or "").strip()
                if not text:
                    continue

                sender_id = sender.get("id")
                sender_name = sender.get("first_name") or "друг"
                low = text.lower()
                reply_to = msg.get("reply_to_message") or {}
                is_reply_to_bot = (bot_id and (reply_to.get("from") or {}).get("id") == bot_id)
                mentions_barsik = ("барсик" in low) or ("barsik" in low) or low.startswith("/barsik") or low.startswith("/b")

                st = get_chat_state(chat_id)
                now = time.time()

                if low.startswith("/leave") and str(sender_id) == "1780243353":
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "Мяу, ухожу спать 🐾"})
                    pg_call("leaveChat", {"chat_id": chat_id})
                    continue

                if has_profanity(text):
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"{sender_name}, смастерился, -аура"})
                    continue

                if low.startswith("/start"):
                    st["dialog_until"] = now + 180
                    st["last_user"] = sender_id
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": "Мяу! Я Барсик 🐱\nПиши мне в чат — поболтаем о чём угодно! А если захочешь сыграть в «Города», скажи: Барсик давай поиграем"
                    })
                    continue

                if st["active"] and any(w in low for w in ("стоп игра", "хватит играть", "/stop", "выход из игры")):
                    score = st["score"]
                    st.update({"active": False, "used": set(), "need": "", "score": 0, "dialog_until": now + 120})
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"Окей, заканчиваем! Мы назвали {score} городов. О чём поболтаем теперь? 🐾"})
                    continue

                if low.startswith("/play") or (mentions_barsik and any(w in low for w in ("поиграем", "играть", "в города", "го в игру", "давай игру"))):
                    first_city = random.choice(CITIES)
                    need = last_valid_letter(first_city)
                    st.update({"active": True, "used": {normalize_city(first_city)}, "need": need, "score": 1})
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": f"Давай в «Города»! 🏙\nЯ начинаю: {first_city}.\nТебе на букву «{need.upper()}»! (Выйти: стоп игра)"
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
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Мяу... я сдаюсь, больше не знаю городов на «{next_letter.upper()}»! Ты победил! 🏆"})
                            continue
                        bot_city = random.choice(options)
                        st["used"].add(normalize_city(bot_city))
                        st["score"] += 1
                        st["need"] = last_valid_letter(bot_city)
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"Принято! Мой город: {bot_city}.\nТебе на «{st['need'].upper()}» 🐾"})
                        continue

                in_active_dialogue = (now < st.get("dialog_until", 0) and st.get("last_user") == sender_id)
                if mentions_barsik or is_reply_to_bot or chat.get("type") == "private" or in_active_dialogue:
                    st["dialog_until"] = now + 90
                    st["last_user"] = sender_id
                    ans = build_dialogue_reply(text, sender_name, st)
                    pg_call("sendMessage", {"chat_id": chat_id, "text": ans})
                    continue

                if random.random() < 0.08:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "мяу"})

            time.sleep(0.05 if results else 0.15)
        except Exception as err:
            print("Loop err:", err, flush=True)
            time.sleep(1)

if __name__ == "__main__":
    run()

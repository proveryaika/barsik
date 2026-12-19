import time, json, os, re, random, urllib.request

BOT_TOKEN = "1780244009:mDwDIz9fKr2zfrmFnXropa25239f-PSsxLH"
PG_HOST = "".join(["https://", "my-peargram-bot", ".duckdns.org"])
PG_API = f"{PG_HOST}/bot{BOT_TOKEN}"

CITIES = [
    "Астрахань", "Архангельск", "Анапа", "Алматы", "Астана", "Абакан", "Адлер",
    "Барнаул", "Белгород", "Брянск", "Берлин", "Баку", "Брест", "Бишкек",
    "Воронеж", "Владивосток", "Волгоград", "Вологда", "Вена", "Варшава", "Великий Новгород",
    "Грозный", "Гомель", "Гродно", "Геленджик", "Гамбург",
    "Донецк", "Дербент", "Дубай", "Душанбе", "Дмитров",
    "Екатеринбург", "Ереван", "Ейск", "Ессентуки", "Елец",
    "Железногорск", "Жуковский", "Женева",
    "Зеленоград", "Златоуст", "Загреб",
    "Иркутск", "Ижевск", "Иваново", "Йошкар-Ола",
    "Казань", "Калининград", "Краснодар", "Красноярск", "Киров", "Курск", "Киев", "Каир",
    "Липецк", "Лондон", "Лиссабон", "Луганск", "Люберцы",
    "Москва", "Мурманск", "Минск", "Магадан", "Махачкала", "Мадрид", "Милан",
    "Новосибирск", "Нижний Новгород", "Норильск", "Нальчик", "Новокузнецк", "Нью-Йорк",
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
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))

def last_valid_letter(word):
    w = re.sub(r"[^а-яё]", "", word.lower())
    for ch in reversed(w):
        if ch not in ("ь", "ъ", "ы", "й"):
            return ch
    return w[-1] if w else ""

def normalize_city(word):
    return re.sub(r"[^а-яё\- ]", "", word.lower()).strip()

# Состояние игры в города по chat_id: {"active": bool, "used": set(), "need": str, "score": int}
games = {}

def get_barsik_reply(text, sender_name):
    t = text.lower()
    if any(w in t for w in ("привет", "здаров", "даров", "ку ", "ку!", "хай", "хелло", "доброе утро", "добрый вечер", "добрый день")):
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
        print(f"Бот @{me.get('username')} (ID: {bot_id}) успешно запущен!")
    except Exception as e:
        print("getMe warn:", e)

    while True:
        try:
            upd = pg_call("getUpdates", {"offset": offset, "timeout": 10})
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
                low = text.lower()
                reply_to = msg.get("reply_to_message") or {}
                is_reply_to_bot = (bot_id and (reply_to.get("from") or {}).get("id") == bot_id)
                mentions_barsik = ("барсик" in low) or ("@barsik_chat_bot" in low)

                # 1. Реакция на мат
                if has_profanity(text):
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "reply_to_message_id": msg["message_id"],
                        "text": "смастерился, -аура"
                    })
                    continue

                # 2. Команда /start
                if low.startswith("/start"):
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": "Мяу! Я Барсик 🐱\nДобавляй меня в чаты — поболтаем! А если захочешь сыграть в «Города», просто напиши: Барсик давай поиграем"
                    })
                    continue

                # 3. Выход из игры в города
                g = games.get(chat_id)
                if g and g["active"] and any(w in low for w in ("стоп игра", "хватит играть", "/stop", "выход из игры")):
                    score = g["score"]
                    games[chat_id] = {"active": False, "used": set(), "need": "", "score": 0}
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": f"Окей, заканчиваем! Мы назвали {score} городов. Было круто, мяу 🐾"
                    })
                    continue

                # 4. Запуск игры в «Города»
                if mentions_barsik and any(w in low for w in ("поиграем", "играть", "в города", "го в игру", "давай игру")):
                    first_city = random.choice(CITIES)
                    need = last_valid_letter(first_city)
                    games[chat_id] = {"active": True, "used": {normalize_city(first_city)}, "need": need, "score": 1}
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "reply_to_message_id": msg["message_id"],
                        "text": f"Давай в «Города»! 🏙\nЯ начинаю: **{first_city}**.\nТебе на букву **«{need.upper()}»**! (Чтобы закончить, напиши: стоп игра)"
                    })
                    continue

                # 5. Ход игрока в «Города»
                if g and g["active"]:
                    cand = normalize_city(text)
                    # Проверяем, похоже ли сообщение на попытку назвать город (1-2 слова кириллицей)
                    if cand and len(cand.split()) <= 2 and not mentions_barsik:
                        if g["need"] and not cand.startswith(g["need"]):
                            pg_call("sendMessage", {
                                "chat_id": chat_id,
                                "reply_to_message_id": msg["message_id"],
                                "text": f"Не-а, мяу! Нужен город на букву **«{g['need'].upper()}»** 🐾"
                            })
                            continue
                        if cand in g["used"]:
                            pg_call("sendMessage", {
                                "chat_id": chat_id,
                                "reply_to_message_id": msg["message_id"],
                                "text": "Этот город уже был! Назови другой 🐱"
                            })
                            continue
                        g["used"].add(cand)
                        g["score"] += 1
                        next_letter = last_valid_letter(cand)
                        options = [c for c in CITIES if normalize_city(c).startswith(next_letter) and normalize_city(c) not in g["used"]]
                        if not options:
                            games[chat_id] = {"active": False, "used": set(), "need": "", "score": 0}
                            pg_call("sendMessage", {
                                "chat_id": chat_id,
                                "reply_to_message_id": msg["message_id"],
                                "text": f"Мяу... я сдаюсь, больше не знаю городов на «{next_letter.upper()}»! Ты победил! 🏆"
                            })
                            continue
                        bot_city = random.choice(options)
                        g["used"].add(normalize_city(bot_city))
                        g["score"] += 1
                        g["need"] = last_valid_letter(bot_city)
                        pg_call("sendMessage", {
                            "chat_id": chat_id,
                            "reply_to_message_id": msg["message_id"],
                            "text": f"Принято! Мой город: **{bot_city}**.\nТебе на **«{g['need'].upper()}»** 🐾"
                        })
                        continue

                # 6. Обычный разговор, если позвали Барсика или ответили ему
                if mentions_barsik or is_reply_to_bot or chat.get("type") == "private":
                    ans = get_barsik_reply(text, sender_name)
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "reply_to_message_id": msg["message_id"],
                        "text": ans
                    })
                    continue

                # 7. Случайное «мяу» в общем чате (~7% шанс)
                if random.random() < 0.07:
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": "мяу"
                    })

        except Exception as err:
            if "timed out" not in str(err):
                print("Loop err:", err)
            time.sleep(2)

if __name__ == "__main__":
    run()

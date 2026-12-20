import time, json, os, re, random, ssl, http.client
import cat_games

BOT_TOKEN = "1780244009:mDwDIz9fKr2zfrmFnXropa25239f-PSsxLH"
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

CITIES = [
    "Абакан", "Адлер", "Азов", "Актау", "Актобе", "Алматы", "Альметьевск", "Анадырь", "Анапа", "Ангарск", "Арзамас", "Армавир", "Архангельск", "Астана", "Астрахань", "Амстердам", "Афины",
    "Балаково", "Балашиха", "Барнаул", "Батайск", "Белгород", "Бердск", "Березники", "Берлин", "Бийск", "Бишкек", "Благовещенск", "Братск", "Брест", "Брянск", "Баку", "Барселона", "Будапешт",
    "Великий Новгород", "Вена", "Видное", "Вильнюс", "Владивосток", "Владикавказ", "Владимир", "Волгоград", "Волгодонск", "Волжский", "Вологда", "Воркута", "Воронеж", "Выборг", "Варшава", "Вашингтон",
    "Гатчина", "Геленджик", "Глазов", "Гомель", "Гродно", "Грозный", "Гамбург", "Гонконг",
    "Дербент", "Дзержинск", "Димитровград", "Дмитров", "Долгопрудный", "Домодедово", "Донецк", "Дубна", "Душанбе", "Дубай", "Дублин",
    "Евпатория", "Ейск", "Екатеринбург", "Елец", "Ессентуки", "Ереван",
    "Железногорск", "Жуковский", "Женева",
    "Зеленоград", "Златоуст", "Загреб",
    "Иваново", "Ижевск", "Иркутск", "Истра", "Йошкар-Ола",
    "Казань", "Калининград", "Калуга", "Камышин", "Каспийск", "Кемерово", "Керчь", "Киров", "Кисловодск", "Клин", "Ковров", "Коломна", "Королёв", "Кострома", "Красногорск", "Краснодар", "Красноярск", "Курган", "Курск", "Кызыл", "Каир", "Киев",
    "Липецк", "Лобня", "Луганск", "Люберцы", "Лондон", "Лиссабон", "Лос-Анджелес",
    "Магадан", "Магнитогорск", "Майкоп", "Махачкала", "Миасс", "Минск", "Москва", "Мурманск", "Муром", "Мытищи", "Мадрид", "Милан", "Мюнхен",
    "Набережные Челны", "Назрань", "Нальчик", "Находка", "Нефтекамск", "Нефтеюганск", "Нижневартовск", "Нижнекамск", "Нижний Новгород", "Нижний Тагил", "Новокузнецк", "Новороссийск", "Новосибирск", "Новый Уренгой", "Ногинск", "Норильск", "Ноябрьск", "Нью-Йорк",
    "Обнинск", "Одинцово", "Омск", "Орёл", "Оренбург", "Орск", "Одесса", "Осло",
    "Пенза", "Первоуральск", "Пермь", "Петрозаводск", "Подольск", "Псков", "Пушкино", "Пятигорск", "Париж", "Пекин", "Прага",
    "Раменское", "Реутов", "Ростов-на-Дону", "Рыбинск", "Рязань", "Рига", "Рим",
    "Салават", "Самара", "Санкт-Петербург", "Саранск", "Саратов", "Севастополь", "Северодвинск", "Сергиев Посад", "Серпухов", "Симферополь", "Смоленск", "Сочи", "Ставрополь", "Старый Оскол", "Стерлитамак", "Сургут", "Сызрань", "Сыктывкар", "Сеул", "Сидней", "Стамбул",
    "Таганрог", "Тамбов", "Тверь", "Тобольск", "Тольятти", "Томск", "Туапсе", "Тула", "Тюмень", "Таллин", "Ташкент", "Тбилиси", "Токио",
    "Улан-Удэ", "Ульяновск", "Уссурийск", "Уфа", "Ухта",
    "Феодосия", "Фрязино", "Флоренция",
    "Хабаровск", "Ханты-Мансийск", "Химки", "Харьков", "Хельсинки",
    "Чебоксары", "Челябинск", "Череповец", "Черкесск", "Чехов", "Чита", "Чикаго",
    "Шахты", "Шанхай",
    "Щёлково",
    "Электросталь", "Элиста", "Энгельс",
    "Южно-Сахалинск",
    "Якутск", "Ялта", "Ярославль"
]

def normalize_city(word):
    w = word.lower().replace("ё", "е").replace("—", "-").replace("–", "-")
    return re.sub(r"[^а-я\- ]", "", w).strip()

CITY_MAP = {normalize_city(c): c for c in CITIES}

def last_valid_letter(word):
    w = re.sub(r"[^а-я]", "", normalize_city(word))
    for ch in reversed(w):
        if ch not in ("ь", "ъ", "ы", "й"):
            return ch
    return w[-1] if w else ""

def is_owner_user(sender):
    if not sender:
        return False
    uid = str(sender.get("id") or "")
    uname = str(sender.get("username") or "").lstrip("@").lower()
    return uid == OWNER_ID or uname == OWNER_USER

def make_cat_reply(text, name, st, owner_flag=False):
    low = text.lower()
    mood = st.get("mood_name", "база")

    if any(w in low for w in ("привет", "здаров", "ку", "хай", "доброе утро", "добрый вечер")):
        if owner_flag:
            return random.choice([f"Мяу-салют, хозяин @anonim ({name})! 👑 Барсик на связи, хвост трубой!", f"Здравия желаю, хозяин @anonim! 🐱 Кого сегодня прожарим или в /battle пойдём?"])
        if mood == "дерзкий":
            return random.choice([f"Здарова, {name}, хули пришёл без вискаса? 😼", f"Чё надо, {name}? Кот отдыхает, но так и быть, базарь 🐾"])
        return random.choice([f"Мяу, {name}! Рад тебя видеть 🐱 Как сам?", f"Привет-привет, {name}! 🐾 Залетай в `/tail` или `/battle`!"])

    if any(w in low for w in ("как дела", "как ты", "чё делаешь", "что делаешь", "как жизнь")):
        if mood == "дерзкий":
            return random.choice([f"Заебись дела, {name}, лежу на диване, хвост отращиваю. У тебя чё за суета? 😼", f"Лучше всех, {name}, пока ты тут хуйнёй страдаешь 🐾"])
        if mood == "добрый":
            return f"Мур-мур-мур, {name}, у меня всё чудесно, особенно когда ты заходишь поболтать! 😻 А как твой день?"
        return random.choice([f"Да вот, {name}, лапки разминаю и слежу за порядком в чате 🐱 А у тебя как?", f"Всё чётко, {name}! Мечтаю о миске сметаны 🐾"])

    if any(w in low for w in ("кто ты", "что умеешь", "помощь", "команды", "/help")):
        return (
            f"Я Барсик 🐱 Вот чем можно заняться в чате:\n"
            f"• `/tail` (или «хвост») — отрастить хвост и получить монеты 🪙\n"
            f"• `/battle` (или «битва») — кошачья драка на монетки ⚔️\n"
            f"• `/shop` и `/bet 50` — прокачка когтей и казино 🎰\n"
            f"• `/top` и `/me` — топ котов и паспорт\n"
            f"• `/play` — игра в «Города» | `/guess` — «Угадай число»"
        )

    if "?" in text:
        if mood == "дерзкий":
            return random.choice([
                f"Блять, {name}, ну ты и спросил... Включи голову нахуй, ответ очевидный 😼",
                f"Хули тут гадать, {name}, делай по кайфу и не еби мозги 🐾",
                f"Сука, {name}, я тебе чё, оракул? Сначала накорми кота, потом спрашивай 😼"
            ])
        if mood == "ученый":
            return random.choice([
                f"С точки зрения кошачьей логики и теории вероятностей, {name}, ответ скорее положительный 🎓",
                f"Весьма любопытный вопрос, {name}. Если отбросить суету, истина кроется в деталях 🐾"
            ])
        return random.choice([
            f"Хм, дай подумать усами, {name}... Чувствую, что да! 🐱 А ты сам как считаешь?",
            f"Мур, хороший вопрос, {name}! Я бы выбрал тот вариант, где меньше головняка и больше вискаса 🐾",
            f"По-кошачьи скажу, {name}: всё сложится ровно, не парься 🐱"
        ])

    if mood == "дерзкий":
        return random.choice([
            f"Ебать ты выдал, {name}, аж усы дыбом встали 😼 Продолжай!",
            f"Блять, жиза пиздец, {name}! У меня на районе каждый день такая хуйня 🐾",
            f"Ну ты и тип, {name}, базаришь красиво, кот одобряет 😼"
        ])
    if mood == "добрый":
        return random.choice([
            f"Мур-мур, {name}, какой же ты хороший человек! Обнимаю лапками 😻",
            f"Как приятно тебя читать, {name}! Желаю тебе самого уютного дня 🐾"
        ])
    if mood == "ученый":
        return random.choice([
            f"Глубокое наблюдение, {name}. Подобные рассуждения редкость в наше время 🎓",
            f"Весьма аргументированная позиция, {name}, записываю в свой кошачий трактат 🐾"
        ])
    return random.choice([
        f"Мур, {name}, поддерживаю на все сто! Рассказывай дальше 🐱",
        f"Одобряю, {name}! Хвост трубой — двигаемся дальше 🐾",
        f"Интересная тема, {name}! Ушки на макушке 🐱"
    ])

local_chats = {}
known_groups = {}
owner_target_chat = None
bot_enabled = True

def get_chat_state(chat_id):
    return local_chats.setdefault(str(chat_id), {
        "active": False,
        "used": set(),
        "need": "",
        "score": 0,
        "dialog_until": 0.0,
        "last_user": 0
    })
def run():
    global owner_target_chat, bot_enabled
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
            results = upd.get("result", [])
            for item in results:
                offset = item["update_id"] + 1
                mc = item.get("my_chat_member")
                if mc:
                    c_obj = mc.get("chat") or {}
                    cid = c_obj.get("id")
                    st_new = (mc.get("new_chat_member") or {}).get("status", "")
                    if cid and c_obj.get("type") in ("group", "supergroup"):
                        known_groups[str(cid)] = c_obj.get("title") or f"Чат {cid}"
                        if not owner_target_chat:
                            owner_target_chat = str(cid)
                        if st_new in ("member", "administrator"):
                            pg_call("sendMessage", {
                                "chat_id": cid,
                                "text": "Мяу всем! Я Барсик 🐱 Пришёл поболтать, померить хвосты (`/tail`) и устроить кошачьи битвы (`/battle`)!"
                            })
                    continue

                msg = item.get("message") or {}
                chat = msg.get("chat") or {}
                chat_id = chat.get("id")
                sender = msg.get("from") or {}
                if not chat_id or sender.get("is_bot"):
                    continue

                if chat.get("type") in ("group", "supergroup"):
                    known_groups[str(chat_id)] = chat.get("title") or f"Чат {chat_id}"
                    if not owner_target_chat:
                        owner_target_chat = str(chat_id)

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
                owner_flag = is_owner_user(sender)

                ignored_users = st.setdefault("ignored", set())
                sender_uname = str(sender.get("username") or "").lstrip("@").lower()
                if not owner_flag and (str(sender_id) in ignored_users or (sender_uname and sender_uname in ignored_users)):
                    continue

                if owner_flag:
                    if low.startswith("/off"):
                        bot_enabled = False
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "💤 Барсик выключен (спит). Команды `/say` и `/on` работают, хозяин @anonim!"})
                        continue

                    if low.startswith("/on"):
                        bot_enabled = True
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "☀️ Мяу! Барсик проснулся и снова в строю, хозяин @anonim! 🐱"})
                        continue

                    if low.startswith("/chats"):
                        if not known_groups:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Пока не вижу групп, хозяин. Напиши что-нибудь в группе с Барсиком 🐾"})
                            continue
                        g_lines = [f"{i}. {gt} (ID: {gid}){' ✅' if str(owner_target_chat) == str(gid) else ''}" for i, (gid, gt) in enumerate(known_groups.items(), 1)]
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "📋 Чаты Барсика:\n" + "\n".join(g_lines) + "\n\nВыбрать: `/chat 1`"})
                        continue

                    if low.startswith("/chat "):
                        arg = text[6:].strip()
                        g_items = list(known_groups.items())
                        chosen_id = None
                        if arg.isdigit() and 1 <= int(arg) <= len(g_items):
                            chosen_id = g_items[int(arg) - 1][0]
                        elif arg in known_groups or arg.lstrip("-").isdigit():
                            chosen_id = arg
                            known_groups.setdefault(chosen_id, f"Чат {chosen_id}")
                        if chosen_id:
                            owner_target_chat = chosen_id
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"🎯 Целевой чат выбран: {known_groups[chosen_id]} ({chosen_id})"})
                        else:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Не нашёл такой чат. Список: `/chats` 🐾"})
                        continue

                    if low.startswith("/say"):
                        if chat.get("type") != "private":
                            try:
                                pg_call("deleteMessage", {"chat_id": chat_id, "message_id": msg["message_id"]})
                            except Exception:
                                pass
                            pg_call("sendMessage", {"chat_id": OWNER_ID, "text": "Хозяин, команду `/say` пиши мне сюда в личку 🐱"})
                            continue
                        say_txt = re.sub(r"^/say(?:@barsik_chat_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        if not say_txt:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Напиши текст после команды: `/say Всем мяу!` 🐾"})
                            continue
                        target_gid = owner_target_chat or (next(iter(known_groups)) if known_groups else None)
                        if not target_gid:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Я пока не запомнил ни одной группы. Напиши любое сообщение в группе или задай ID через `/chat -100...` 🐱"})
                            continue
                        pg_call("sendMessage", {"chat_id": int(target_gid) if str(target_gid).lstrip("-").isdigit() else target_gid, "text": say_txt})
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"✅ Отправлено в «{known_groups.get(str(target_gid), target_gid)}»: {say_txt}"})
                        continue

                    if low.startswith("/mood"):
                        m_arg = re.sub(r"^/mood(?:@barsik_chat_bot)?\s*", "", low).strip().replace("ё", "е")
                        labels = {"добрый": "Ласковый мурлыка 😻", "дерзкий": "Дерзкий уличный кот 😼", "ученый": "Учёный профессор 🎓", "база": "Стандартный Барсик 🐱"}
                        if m_arg not in labels:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Выбери: `/mood добрый`, `/mood дерзкий`, `/mood ученый` или `/mood база` 🐾"})
                            continue
                        st["mood_name"] = m_arg
                        if owner_target_chat:
                            get_chat_state(owner_target_chat)["mood_name"] = m_arg
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"Характер переключён на: **{labels[m_arg]}** 🐾"})
                        continue

                    if low.startswith("/ignore") or low.startswith("/unignore"):
                        is_un = low.startswith("/unignore")
                        arg = re.sub(r"^/(?:un)?ignore(?:@barsik_chat_bot)?\s*", "", low).strip().lstrip("@")
                        if not arg and reply_to:
                            rf = reply_to.get("from") or {}
                            arg = str(rf.get("username") or rf.get("id") or "").lstrip("@").lower()
                        if not arg:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Укажи @username или ответь на сообщение. В игноре: {', '.join(ignored_users) if ignored_users else 'пусто'} 🐾"})
                            continue
                        if is_un or arg in ignored_users:
                            ignored_users.discard(arg)
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Снял игнор с @{arg}, хозяин! 🐱"})
                        else:
                            ignored_users.add(arg)
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Игнорирую @{arg} в этом чате, хозяин! 😼"})
                        continue

                    if low.startswith("/status"):
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"🐾 Статус Барсика:\n• Состояние: {'включён ✅' if bot_enabled else 'выключен 💤'}\n• Режим: {st.get('mood_name', 'база')}\n• Групп в памяти: {len(known_groups)}"})
                        continue

                    if low.startswith("/reset"):
                        st.update({"active": False, "used": set(), "need": "", "score": 0, "guess_num": None})
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "Мяу, хозяин @anonim, игры в чате сброшены! 🐱"})
                        continue

                    if low.startswith("/leave"):
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "Слушаюсь, хозяин @anonim! Ухожу спать 🐾"})
                        pg_call("leaveChat", {"chat_id": chat_id})
                        continue
                if not bot_enabled:
                    continue

                game_reply = cat_games.handle_game_command(text, low, sender, reply_to)
                if game_reply:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": game_reply})
                    continue

                stats_map = st.setdefault("user_stats", {})
                u_stat = stats_map.setdefault(str(sender_id), {"name": sender_name, "msgs": 0})
                u_stat["name"] = sender_name
                u_stat["msgs"] += 1

                if low.startswith("/stats"):
                    top = sorted(stats_map.values(), key=lambda x: x["msgs"], reverse=True)[:7]
                    lines = [f"{i+1}. {u['name']} — {u['msgs']} сообщ." for i, u in enumerate(top)]
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "📊 Активность чата:\n" + ("\n".join(lines) if lines else "Пусто 🐾")})
                    continue

                if low.startswith("/start"):
                    st["dialog_until"] = now + 240
                    st["last_user"] = sender_id
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "Мяу! Я Барсик 🐱 Пиши `/tail` (отрастить хвост), `/battle` (кошачья драка), `/shop` (магазин) или просто болтай со мной!"})
                    continue

                if low.startswith("/guess") or (mentions_barsik and "угадай число" in low):
                    st["guess_num"] = random.randint(1, 100)
                    st["guess_tries"] = 0
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"Я загадал число от 1 до 100! 🎲 Пиши вариант, {sender_name} (отмена: стоп число)"})
                    continue

                if st.get("guess_num"):
                    if "стоп число" in low:
                        st["guess_num"] = None
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "Окей, закрыли угадайку 🐾"})
                        continue
                    if re.fullmatch(r"\d{1,3}", text.strip()):
                        num = int(text.strip())
                        st["guess_tries"] = st.get("guess_tries", 0) + 1
                        sec = st["guess_num"]
                        if num == sec:
                            tries = st["guess_tries"]
                            st["guess_num"] = None
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"В точку, {sender_name}! 🎉 Это число {sec}! Угадал с {tries}-й попытки 🏆"})
                        elif num < sec:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Моё число БОЛЬШЕ, чем {num} ⬆️"})
                        else:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Моё число МЕНЬШЕ, чем {num} ⬇️"})
                        continue
                if st["active"] and any(w in low for w in ("стоп игра", "хватит играть", "/stop", "выход из игры", "сдаюсь")):
                    score = st["score"]
                    st.update({"active": False, "used": set(), "need": "", "score": 0, "dialog_until": now + 120})
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"Окей, заканчиваем! Назвали {score} городов 🏆 О чём поболтаем теперь? 🐾"})
                    continue

                if st["active"] and any(w in low for w in ("подсказка", "не знаю", "помоги")):
                    hints = [c for c in CITIES if normalize_city(c).startswith(st["need"]) and normalize_city(c) not in st["used"]]
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"Шепчу на ушко: попробуй «{random.choice(hints)}» 🐱" if hints else "Города на эту букву кончились! Пиши «стоп игра» 🐾"})
                    continue

                if low.startswith("/play") or (mentions_barsik and any(w in low for w in ("поиграем", "играть", "в города", "го в игру"))):
                    first_city = random.choice(CITIES)
                    need = last_valid_letter(first_city)
                    st.update({"active": True, "used": {normalize_city(first_city)}, "need": need, "score": 1})
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"Погнали в «Города»! 🏙\nЯ начинаю: {first_city}.\nТебе на «{need.upper()}»! (Подсказка: подсказка | Выйти: стоп игра)"})
                    continue

                if st["active"]:
                    cand_raw = re.sub(r"^/c(?:@barsik_chat_bot)?\s*", "", low)
                    cand = normalize_city(cand_raw)
                    if cand and len(cand.split()) <= 3 and "?" not in text and not mentions_barsik:
                        if cand not in CITY_MAP:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Города «{cand_raw.strip()}» я не знаю 🐱 Напиши реальный город на «{st['need'].upper()}»"})
                            continue
                        real_city = CITY_MAP[cand]
                        if st["need"] and not cand.startswith(st["need"]):
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Нужен город на букву «{st['need'].upper()}» 🐾"})
                            continue
                        if cand in st["used"]:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"{real_city} уже был! Назови другой на «{st['need'].upper()}» 🐱"})
                            continue
                        st["used"].add(cand)
                        st["score"] += 1
                        next_let = last_valid_letter(real_city)
                        opts = [c for c in CITIES if normalize_city(c).startswith(next_let) and normalize_city(c) not in st["used"]]
                        if not opts:
                            sc = st["score"]
                            st.update({"active": False, "used": set(), "need": "", "score": 0})
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Сдаюсь, больше не знаю городов на «{next_let.upper()}»! Ты победил (счёт: {sc}) 🏆"})
                            continue
                        bot_city = random.choice(opts)
                        st["used"].add(normalize_city(bot_city))
                        st["score"] += 1
                        st["need"] = last_valid_letter(bot_city)
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"Принято: {real_city} ✅\nМой город: {bot_city} (счёт: {st['score']}).\nТебе на «{st['need'].upper()}» 🐾"})
                        continue

                in_active_dialogue = (now < st.get("dialog_until", 0) and st.get("last_user") == sender_id)
                if mentions_barsik or is_reply_to_bot or chat.get("type") == "private" or in_active_dialogue:
                    st["dialog_until"] = now + (600 if owner_flag else 240)
                    st["last_user"] = sender_id
                    ans = make_cat_reply(text, sender_name, st, owner_flag)
                    pg_call("sendMessage", {"chat_id": chat_id, "text": ans})
                    continue

                if random.random() < 0.06:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "мяу"})

            time.sleep(0.05 if results else 0.15)
        except Exception as err:
            print("Loop err:", err, flush=True)
            time.sleep(1)

if __name__ == "__main__":
    run()
def run():
    global owner_target_chat, bot_enabled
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
                    known_groups[str(chat_id)] = chat.get("title") or f"Чат {chat_id}"
                    if not owner_target_chat:
                        owner_target_chat = str(chat_id)

                text = str(msg.get("text") or msg.get("caption") or "").strip()
                media_obj = msg.get("audio") or msg.get("document") or msg.get("voice") or msg.get("video")
                if not text and not media_obj:
                    continue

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
                        tt = re.sub(r"^/(?:track|song)(?:@barsik_chat_bot)?\s*", "", text, flags=re.IGNORECASE).strip() or pending_title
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
                        tn = re.sub(r"^/(?:track|song)(?:@barsik_chat_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        if not tn:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Напиши: `/track Исполнитель - Название песни`, затем скинь файл 🎵"})
                            continue
                        st["pending_track_title"] = tn
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"🎵 Название «{tn}» запомнил! Теперь закинь аудио или видео файл 🐾"})
                        continue

                    if low.startswith("/off"):
                        bot_enabled = False
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "💤 Барсик выключен. Команды `/say` и `/on` работают, хозяин @anonim!"})
                        continue

                    if low.startswith("/on"):
                        bot_enabled = True
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "☀️ Мяу! Барсик проснулся и снова в строю, хозяин @anonim! 🐱"})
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
                            pg_call("sendMessage", {"chat_id": OWNER_ID, "text": "Хозяин, `/say` пиши мне сюда в личку 🐱"})
                            continue
                        stxt = re.sub(r"^/say(?:@barsik_chat_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        tgid = owner_target_chat or (next(iter(known_groups)) if known_groups else None)
                        if not stxt or not tgid:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Напиши `/say текст` (и убедись, что группа есть в `/chats`) 🐾"})
                            continue
                        pg_call("sendMessage", {"chat_id": int(tgid) if str(tgid).lstrip("-").isdigit() else tgid, "text": stxt})
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"✅ Отправлено в «{known_groups.get(str(tgid), tgid)}»: {stxt}"})
                        continue

                    if low.startswith("/mood"):
                        ma = re.sub(r"^/mood(?:@barsik_chat_bot)?\s*", "", low).strip().replace("ё", "е")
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
                        la = re.sub(r"^/(?:language|lang)(?:@barsik_chat_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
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
                        arg = re.sub(r"^/roast(?:@barsik_chat_bot)?\s*", "", low).strip().lstrip("@")
                        if not arg and reply_to:
                            rf = reply_to.get("from") or {}
                            arg = str(rf.get("username") or rf.get("id") or "").lstrip("@").lower()
                        rec = tst.get("recent_msgs", [])
                        ul = [m["text"] for m in rec if arg and (m["uname"] == arg or m["id"] == arg or m["name"].lower() == arg)]
                        tl = f"@{arg}" if arg else (rec[-1]["name"] if rec else "участника")
                        if not ul and rec:
                            ul = [rec[-1]["text"]]
                        ans = barsik_ai.ask_barsik(tst, "ХОЗЯИН @anonim", f"Сделай смешную стендап-прожарку для {tl} по фразам: {' | '.join(ul[-6:])}", True)
                        pg_call("sendMessage", {"chat_id": tgid, "text": f"🔥 Прожарка для {tl}:\n\n{ans}"})
                        continue

                    if low.startswith("/judge"):
                        tgid = owner_target_chat if (chat.get("type") == "private" and owner_target_chat) else chat_id
                        tst = get_chat_state(tgid)
                        rec = tst.get("recent_msgs", [])[-15:]
                        dump = "\n".join(f"{m['name']}: {m['text']}" for m in rec)
                        ans = barsik_ai.ask_barsik(tst, "ХОЗЯИН @anonim", f"Разбери спор по фактам и скажи кто прав:\n{dump}", True)
                        pg_call("sendMessage", {"chat_id": tgid, "text": f"⚖️ Вердикт Барсика:\n\n{ans}"})
                        continue

                    if low.startswith("/ignore") or low.startswith("/unignore"):
                        is_u = low.startswith("/unignore")
                        arg = re.sub(r"^/(?:un)?ignore(?:@barsik_chat_bot)?\s*", "", low).strip().lstrip("@")
                        if not arg and reply_to:
                            rf = reply_to.get("from") or {}
                            arg = str(rf.get("username") or rf.get("id") or "").lstrip("@").lower()
                        if not arg:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"В игноре: {', '.join(ignored) if ignored else 'пусто'} 🐾"})
                            continue
                        if is_u or arg in ignored:
                            ignored.discard(arg)
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Снял игнор с @{arg} 🐱"})
                        else:
                            ignored.add(arg)
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Игнорирую @{arg} 😼"})
                        continue

                    if low.startswith("/addkey"):
                        nk = re.sub(r"^/addkey(?:@barsik_chat_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        if nk:
                            barsik_ai.save_new_api_key(nk)
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "✅ Ключ сохранён!"})
                        continue

                    if low.startswith("/status"):
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"🐾 Статус Барсика:\n• Состояние: {'включён ✅' if bot_enabled else 'выключен 💤'}\n• Режим: {st.get('mood_name', 'база')} | Язык: {st.get('lang') or 'русский'}\n• Групп: {len(known_groups)}"})
                        continue

                    if low.startswith("/reset"):
                        st.update({"history": [], "active": False, "used": set(), "need": "", "score": 0, "guess_num": None})
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "Память и игры очищены, хозяин @anonim! 🐱"})
                        continue

                    if low.startswith("/leave"):
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "Слушаюсь, хозяин @anonim! Ухожу 🐾"})
                        pg_call("leaveChat", {"chat_id": chat_id})
                        continue
                if not bot_enabled or not text:
                    continue

                gr = cat_games.handle_game_command(text, low, sender, reply_to)
                if gr:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": gr})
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
                    cr = re.sub(r"^/c(?:@barsik_chat_bot)?\s*", "", low)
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
                if mentions_barsik or is_reply_to_bot or chat.get("type") == "private" or in_dlg:
                    st["dialog_until"] = now + (600 if owner_flag else 240)
                    st["last_user"] = sender_id
                    try:
                        pg_call("sendChatAction", {"chat_id": chat_id, "action": "typing"})
                    except Exception:
                        pass
                    ans = barsik_ai.ask_barsik(st, sender_name, text, owner_flag)
                    pg_call("sendMessage", {"chat_id": chat_id, "text": ans})
                    continue

                if random.random() < 0.05:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "мяу"})

            time.sleep(0.05 if results else 0.15)
        except Exception as err:
            print("Loop err:", err, flush=True)
            time.sleep(1)

if __name__ == "__main__":
    run()

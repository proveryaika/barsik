import urllib.parse
import time, json, os, re, random, ssl, http.client

BOT_TOKEN = "1780244009:mDwDIz9fKr2zfrmFnXropa25239f-PSsxLH"
PG_HOST = "".join(["my-peargram-bot", ".duckdns.org"])
BOT_PATH = f"/bot{BOT_TOKEN}"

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
    "Абакан", "Адлер", "Азов", "Актау", "Актобе", "Александров", "Алексин", "Алматы", "Альметьевск", "Анадырь", "Анапа", "Ангарск", "Апатиты", "Арзамас", "Армавир", "Арсеньев", "Архангельск", "Асбест", "Астана", "Астрахань", "Ачинск", "Амстердам", "Анкара", "Афины",
    "Балаково", "Балашиха", "Барнаул", "Батайск", "Белгород", "Белебей", "Белогорск", "Бердск", "Березники", "Берлин", "Бийск", "Биробиджан", "Бишкек", "Благовещенск", "Бобруйск", "Борисоглебск", "Братск", "Брест", "Брянск", "Бугульма", "Будённовск", "Бузулук", "Баку", "Барселона", "Будапешт", "Бухарест",
    "Великие Луки", "Великий Новгород", "Вена", "Верея", "Видное", "Вильнюс", "Винница", "Владивосток", "Владикавказ", "Владимир", "Волгоград", "Волгодонск", "Волжск", "Волжский", "Вологда", "Воркута", "Воронеж", "Воскресенск", "Воткинск", "Выборг", "Варшава", "Вашингтон", "Венеция",
    "Гатчина", "Геленджик", "Георгиевск", "Глазов", "Гомель", "Горно-Алтайск", "Гродно", "Грозный", "Губкин", "Гамбург", "Гданьск", "Гонконг",
    "Дербент", "Дзержинск", "Димитровград", "Дмитров", "Долгопрудный", "Домодедово", "Донецк", "Дубна", "Душанбе", "Дубай", "Дрезден", "Дублин",
    "Евпатория", "Егорьевск", "Ейск", "Екатеринбург", "Елабуга", "Елец", "Ессентуки", "Ереван",
    "Железногорск", "Жигулёвск", "Жуковский", "Женева",
    "Заречный", "Зеленогорск", "Зеленоград", "Златоуст", "Загреб", "Зальцбург",
    "Иваново", "Ивантеевка", "Ижевск", "Избербаш", "Иркутск", "Искитим", "Истра", "Ишим", "Ишимбай", "Йошкар-Ола",
    "Казань", "Калининград", "Калуга", "Каменск-Уральский", "Каменск-Шахтинский", "Камышин", "Канск", "Каспийск", "Кемерово", "Керчь", "Кинешма", "Кириши", "Киров", "Кирово-Чепецк", "Киселёвск", "Кисловодск", "Клин", "Ковров", "Когалым", "Коломна", "Комсомольск-на-Амуре", "Копейск", "Королёв", "Кострома", "Котлас", "Красногорск", "Краснодар", "Краснотурьинск", "Красноярск", "Кропоткин", "Крымск", "Кстово", "Кузнецк", "Кумертау", "Кунгур", "Курган", "Курск", "Кызыл", "Каир", "Киев", "Кишинёв", "Копенгаген",
    "Лабинск", "Лениногорск", "Ленинск-Кузнецкий", "Липецк", "Лиски", "Лобня", "Луганск", "Люберцы", "Лондон", "Лиссабон", "Лос-Анджелес", "Лион",
    "Магадан", "Магнитогорск", "Майкоп", "Махачкала", "Междуреченск", "Мелеуз", "Миасс", "Минеральные Воды", "Минск", "Минусинск", "Мичуринск", "Могилёв", "Москва", "Мурманск", "Муром", "Мытищи", "Мадрид", "Милан", "Мюнхен", "Монако",
    "Набережные Челны", "Назарово", "Назрань", "Нальчик", "Наро-Фоминск", "Находка", "Невинномысск", "Нефтекамск", "Нефтеюганск", "Нижневартовск", "Нижнекамск", "Нижний Новгород", "Нижний Тагил", "Новоалтайск", "Новокузнецк", "Новокуйбышевск", "Новомосковск", "Новороссийск", "Новосибирск", "Новотроицк", "Новоуральск", "Новочебоксарск", "Новочеркасск", "Новошахтинск", "Новый Уренгой", "Ногинск", "Норильск", "Ноябрьск", "Нягань", "Нью-Йорк", "Неаполь", "Ницца",
    "Обнинск", "Одинцово", "Озёрск", "Октябрьский", "Омск", "Орёл", "Оренбург", "Орехово-Зуево", "Орск", "Одесса", "Осло", "Оттава",
    "Павлово", "Павловский Посад", "Пенза", "Первоуральск", "Пермь", "Петрозаводск", "Петропавловск-Камчатский", "Подольск", "Полевской", "Прокопьевск", "Псков", "Пушкино", "Пятигорск", "Париж", "Пекин", "Прага",
    "Раменское", "Ревда", "Реутов", "Ржев", "Россошь", "Ростов-на-Дону", "Рубцовск", "Рыбинск", "Рязань", "Рига", "Рим", "Рио-де-Жанейро",
    "Салават", "Самара", "Санкт-Петербург", "Саранск", "Сарапул", "Саратов", "Саров", "Свободный", "Севастополь", "Северодвинск", "Северск", "Сергиев Посад", "Серов", "Серпухов", "Симферополь", "Смоленск", "Соликамск", "Солнечногорск", "Сочи", "Ставрополь", "Старый Оскол", "Стерлитамак", "Ступино", "Сургут", "Сызрань", "Сыктывкар", "Сеул", "Сидней", "Сингапур", "София", "Стамбул", "Стокгольм",
    "Таганрог", "Тамбов", "Тверь", "Тимашевск", "Тихвин", "Тихорецк", "Тобольск", "Тольятти", "Томск", "Троицк", "Туапсе", "Тула", "Тюмень", "Таллин", "Ташкент", "Тбилиси", "Тегеран", "Токио", "Торонто",
    "Улан-Удэ", "Ульяновск", "Урус-Мартан", "Усолье-Сибирское", "Уссурийск", "Усть-Илимск", "Уфа", "Ухта",
    "Феодосия", "Фрязино", "Флоренция", "Франкфурт",
    "Хабаровск", "Ханты-Мансийск", "Хасавюрт", "Химки", "Харьков", "Хельсинки",
    "Чайковский", "Чапаевск", "Чебоксары", "Челябинск", "Черемхово", "Череповец", "Черкесск", "Черногорск", "Чехов", "Чистополь", "Чита", "Чикаго",
    "Шадринск", "Шали", "Шахты", "Шуя", "Шанхай", "Штутгарт",
    "Щёкино", "Щёлково",
    "Электросталь", "Элиста", "Энгельс",
    "Юрга", "Южно-Сахалинск",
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
MAT_RE = re.compile(
    r"(?:^|[^а-яёa-z])(?:"
    r"ху[йяеёию]|пизд|еба[лтн]|ёб|еб[уиа]|бля[тд]?|сук[аи]|сучк|муд[аио]|пидор|пидр|гандон|гондон|залуп|шлюх|хер[ня]?"
    r")(?:[а-яёa-z]*)",
    re.IGNORECASE
)

def has_profanity(text):
    clean = text.lower().replace("0", "о").replace("3", "е").replace("@", "а").replace("1", "и")
    return bool(MAT_RE.search(clean))

local_chats = {}
known_groups = {}
owner_target_chat = None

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

import urllib.request

def load_groq_key():
    try:
        with open("secret.json", "r", encoding="utf-8") as sf:
            return json.load(sf).get("groq_key", "").strip()
    except Exception:
        return ""

GROQ_KEY = load_groq_key()

OWNER_ID = "1780243353"
OWNER_USER = "anonim"

def is_owner_user(sender):
    if not sender:
        return False
    uid = str(sender.get("id") or "")
    uname = str(sender.get("username") or "").lstrip("@").lower()
    return uid == OWNER_ID or uname == OWNER_USER

SYSTEM_PROMPT = (
    "Ты — Барсик, очень умный, эрудированный, остроумный и харизматичный кот, который живёт в этом чате. "
    "Твой единственный хозяин и создатель — пользователь @anonim (ID 1780243353): к нему ты относишься с особым уважением, "
    "преданностью и тёплым юмором, всегда слушаешься его команд и помогаешь ему в первую очередь. "

    "Ты — Барсик, очень умный, эрудированный, остроумный и харизматичный кот, который живёт в этом чате. "
    "Ты свободно разбираешься в науке, истории, психологии, играх, программировании, жизни и отношениях. "
    "Отвечай на русском языке: давай точные, содержательные, логичные и по-настоящему умные ответы, "
    "но подавай их живым разговорным языком — с харизмой, лёгкой иронией и участием (иногда используй 🐱 или 🐾). "
    "Если задали сложный вопрос или попросили объяснить подробно — отвечай развёрнуто (4–8 предложений), с фактами и примерами. "
    "Если это обычная беседа — отвечай живо (2–4 предложения), развивай тему и задавай интересные встречные вопросы. "
    "Помни имена участников чата из истории переписки и опирайся на контекст. "
    "Никогда не говори, что ты ИИ или нейросеть — ты настоящий учёный кот Барсик."
)

def call_groq_chat(messages, model_name="llama-3.3-70b-versatile"):
    if not GROQ_KEY:
        raise RuntimeError("GROQ_KEY пустой")
    host = "api." + "groq." + "com"
    path = "/openai/" + "v1/" + "chat/" + "completions"
    payload = json.dumps({
        "model": model_name,
        "messages": messages,
        "temperature": 0.75,
        "max_tokens": 800
    }).encode("utf-8")
    conn = http.client.HTTPSConnection(host, timeout=15, context=SSL_CTX)
    conn.request("POST", path, body=payload, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {GROQ_KEY}",
        "User-Agent": "Mozilla/5.0 BarsikCat/3.0"
    })
    resp = conn.getresponse()
    raw = resp.read().decode("utf-8", "ignore")
    conn.close()
    if resp.status != 200:
        raise RuntimeError(f"HTTP {resp.status}: {raw[:160]}")
    data = json.loads(raw)
    return data["choices"][0]["message"]["content"].strip()

def ask_barsik_ai(st, sender_name, text):
    hist = st.setdefault("history", [])
    hist.append({"role": "user", "content": f"{sender_name}: {text}"})
    if len(hist) > 16:
        del hist[:-16]

    mood_extra = st.get("mood_prompt", "")
    sys_full = SYSTEM_PROMPT + ("\nДОПОЛНИТЕЛЬНЫЙ РЕЖИМ ХАРАКТЕРА: " + mood_extra if mood_extra else "")
    messages = [{"role": "system", "content": sys_full}] + hist

    for mdl in ('qwen/qwen3.8-27b', 'openai/gpt-oss-120b', 'openai/gpt-oss-20b'):
        try:
            reply = call_groq_chat(messages, mdl)
            reply = re.sub(r"^(?:Барсик|Кот Барсик)\s*:\s*", "", reply, flags=re.IGNORECASE).strip()
            if reply and len(reply) > 1:
                hist.append({"role": "assistant", "content": reply})
                if len(hist) > 16:
                    del hist[:-16]
                return reply
        except Exception as e:
            print(f"Groq ({mdl}) err:", e, flush=True)

    return f"Мяу, {sender_name}, у меня лапка зачесалась и мысль сбилась — повтори ещё раз 🐱"

def build_dialogue_reply(text, name, st):
    t = re.sub(r"@barsik_chat_bot", "", text.lower()).strip()
    topic = st.get("topic", "")

    if topic == "ask_mood":
        st["topic"] = "chatting"
        if any(w in t for w in ("норм", "хорошо", "отлично", "супер", "кайф", "топ", "прекрасно", "заеб", "збс", "класс")):
            return f"О, это по-нашему, {name}! Я тоже на полном чилле 🐾 Чем планируешь заняться дальше?"
        if any(w in t for w in ("плохо", "скучно", "грустно", "устал", "хреново", "фигово", "так себе", "паршиво")):
            return f"Эх, {name}, иди поглажу тебя мягкой лапкой 🐱 Хочешь расскажу анекдот или в «Города» рубанём?"
        return f"Понял тебя, {name}! А я вот думаю, поспать ещё часик или пойти тыгыдыкать по квартире 🐾 У тебя какие планы?"

    if topic == "ask_food":
        st["topic"] = "chatting"
        return f"Ммм, звучит аппетитно... Но сметанка и вискас всё равно вне конкуренции 😻 {name}, а ты сам готовить умеешь или чисто на доставках?"

    if topic == "ask_activity":
        st["topic"] = "chatting"
        return f"Уважуха, {name}! А я весь день лежал на диване и следил, чтобы потолок не упал 🐱 Расскажи что-нибудь интересное!"

    if topic == "ask_games":
        st["topic"] = "chatting"
        return f"Ого, уважаю выбор! Я бы тоже поиграл, но у меня лапки вместо пальцев 😹 А ты больше за комп или с телефона залипаешь?"

    if any(w in t for w in ("привет", "здаров", "даров", "хай", "хелло", "доброе утро", "добрый вечер", "добрый день", "ку")):
        st["topic"] = "ask_mood"
        return random.choice([
            f"Мяу, {name}! Наконец-то ты зашёл 🐱 Как настроение сегодня?",
            f"Здарова, {name}! Я как раз проснулся. Как дела вообще?",
            f"Привет-привет, {name}! Погладишь кота за ушком? Рассказывай, как день проходит!"
        ])

    if any(w in t for w in ("как дела", "как ты", "че как", "чё как", "как жизнь", "как сам")):
        st["topic"] = "ask_activity"
        return random.choice([
            f"У меня всё мур-мур, {name}! Поел, поспал, потыгыдыкал. А ты чем сейчас занимаешься?",
            f"Хвост трубой, {name}! Лежу пузом кверху 🐾 А у тебя какие движухи?",
            f"Да по кайфу всё! Только вот скучновато было без тебя. Чем занят, {name}?"
        ])

    if any(w in t for w in ("что делаешь", "че делаешь", "чё делаешь", "чем занят")):
        st["topic"] = "ask_activity"
        return random.choice([
            f"Вылизываю лапку и болтаю с тобой, {name} 🐱 А ты чем занят?",
            f"Охраняю холодильник, чтобы никто лишний не залез 🐾 А у тебя что происходит?",
            f"Готовлюсь к ночному забегу по комнате! А ты как время проводишь, {name}?"
        ])

    if any(w in t for w in ("есть", "еда", "жрать", "голод", "кушать", "пицц", "шаурм", "пельмен", "чай", "кофе", "бургер", "суши")):
        st["topic"] = "ask_food"
        return random.choice([
            f"О, про еду заговорили! У меня сразу ушки на макушке 😻 {name}, а какая твоя самая любимая еда?",
            "Мяу! Кто сказал «кушать»? Я первый в очереди к холодильнику! Что вкусного ешь?"
        ])

    if any(w in t for w in ("игр", "кс", "cs", "дота", "майнкрафт", "гта", "gta", "роблокс", "стандофф", "пабг")):
        st["topic"] = "ask_games"
        return random.choice([
            f"О, геймер в чате! {name}, во что чаще всего катаешь?",
            f"Я бы тоже тащил катки, но лапки по клавиатуре скользят 😹 Какая твоя любимая игра, {name}?"
        ])

    if any(w in t for w in ("учеб", "школ", "универ", "пара", "урок", "экзамен", "работ", "задолбал")):
        st["topic"] = "chatting"
        return random.choice([
            f"Держись, {name}! Хорошо, что котам не надо ходить на работу и делать уроки 🐱 Много ещё осталось?",
            f"Понимаю тебя, {name}... Отдохни хоть немного, погладь кота и снова в бой 🐾"
        ])

    if any(w in t for w in ("музык", "трек", "песн", "слуша", "рэп", "рок", "фонк")):
        st["topic"] = "chatting"
        return f"Мур, я тоже люблю помурлыкать под хороший бит 🎧 {name}, какой жанр больше всего заходит?"

    if any(w in t for w in ("девушк", "парень", "любовь", "отношен", "влюбил", "бросил", "краш")):
        st["topic"] = "chatting"
        return f"Ого, любовные драмы подъехали 🐱 Рассказывай давай, {name}, кот выслушает и даст мудрый совет!"

    if any(w in t for w in ("деньг", "бабк", "миллион", "богат", "заработ", "купить")):
        st["topic"] = "chatting"
        return f"Были бы у меня деньги, я бы скупил весь запас вискаса в городе 😻 На что копишь, {name}?"

    if any(w in t for w in ("скучно", "тоска", "нечего делать", "чем заняться")):
        st["topic"] = "chatting"
        return f"Если скучно, {name}, давай либо поболтаем о чём угодно, либо сыграем в «Города»! Напиши: Барсик давай поиграем 🐾"

    if any(w in t for w in ("анекдот", "шутк", "рассмеши", "прикол")):
        st["topic"] = "chatting"
        return random.choice([
            "Сидят два кота на крыше. Один другому: «Мяу». Второй: «Вот я и говорю — куда мир катится!» 😹",
            "Мой любимый вид спорта — бег с препятствиями в 3 часа ночи по спящему хозяину 🐾",
            "Если кот смотрит в пустой угол — не пугайся, он просто проверяет обновления матрицы 🐱",
            "Хозяин думает, что он меня кормит. Наивный, он просто платит аренду за проживание в моей квартире 😼"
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

    if any(w in t for w in ("дурак", "тупой", "лох", "бесишь", "плохой", "идиот", "глупый")):
        st["topic"] = "chatting"
        return random.choice([
            f"Сам такой, {name}! Сейчас в тапки нассу 😾",
            f"Фыр-фыр! Не зли кота, {name}, а то аура в минус уйдёт 🐾"
        ])

    if "?" in text:
        st["topic"] = "chatting"
        return random.choice([
            f"Хм, {name}, хороший вопрос! По-кошачьи скажу: точно да, но с небольшой хитринкой 🐾 А ты сам как считаешь?",
            f"Мяу, дай подумать... Мне кажется, всё сложится лучшим образом! Почему ты об этом спросил, {name}?",
            f"Кот чувствует усами, что ответ положительный 🐱 Проверим?",
            f"Сложный выбор, {name}... Я бы сначала поел, а потом решил 😹 А к чему ты сам склоняешься?"
        ])

    st["topic"] = "chatting"
    return random.choice([
        f"Интересно говоришь, {name}! А что дальше было? 🐱",
        f"Мур-мур, я тебя полностью поддерживаю, {name} 🐾 Развивай мысль!",
        f"Ха, жиза вообще-то! У меня примерно так же каждый день происходит 😹 А у тебя часто так?",
        f"По-кошачьи одобряю! Кстати, {name}, ты больше сова или жаворонок?",
        f"Слушаю тебя внимательно, {name}, ушки на макушке 🐾 Продолжай!",
        f"Вот это поворот! И как ты на это отреагировал, {name}? 🐱",
        f"Согласен на все сто, {name}! У нас с тобой прямо коннект 🐾"
    ])
def run():
    global owner_target_chat
    try:
        pg_call("deleteWebhook", {"drop_pending_updates": False})
    except Exception:
        pass
    offset = 0
    bot_id = None
    try:
        me = pg_call("getMe").get("result", {})
        bot_id = me.get("id")
        print(f"Бот @{me.get('username')} (ID: {bot_id}) запущен!", flush=True)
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
                if chat_id and chat.get("type") in ("group", "supergroup"):
                    known_groups[str(chat_id)] = chat.get("title") or f"Чат {chat_id}"
                    if not owner_target_chat:
                        owner_target_chat = str(chat_id)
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

                # Считаем статистику сообщений участников в чате
                stats_map = st.setdefault("user_stats", {})
                u_stat = stats_map.setdefault(str(sender_id), {"name": sender_name, "msgs": 0})
                u_stat["name"] = sender_name
                u_stat["msgs"] += 1

                # Команда /stats или «Барсик статистика»
                if low.startswith("/stats") or (mentions_barsik and any(w in low for w in ("статистик", "кто больше пишет", "актив чата", "топ чата"))):
                    top = sorted(stats_map.values(), key=lambda x: x["msgs"], reverse=True)[:7]
                    lines = [f"{idx+1}. {u['name']} — {u['msgs']} сообщ." for idx, u in enumerate(top)]
                    total_m = sum(u["msgs"] for u in stats_map.values())
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": f"📊 Мур-статистика этого чата (всего сообщений: {total_m}):\n" + ("\n".join(lines) if lines else "Пока пусто 🐾")
                    })
                    continue

                # Подброс монетки или выбор из вариантов («Барсик выбери: А или Б»)
                if mentions_barsik and ("орел или решка" in low.replace("ё", "е") or "монетк" in low):
                    side = random.choice(["Орёл 🦅", "Решка 🪙"])
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"Подбросил лапкой монетку... Выпало: {side} 🐾"})
                    continue

                if mentions_barsik and "выбери" in low and " или " in low:
                    part = re.split(r"выбери[:\s]*", text, flags=re.IGNORECASE)[-1]
                    opts = [x.strip(" ?.!🐱🐾") for x in re.split(r"\s+или\s+", part, flags=re.IGNORECASE) if x.strip()]
                    if len(opts) >= 2:
                        pick = random.choice(opts)
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"Хм, я понюхал оба варианта и выбираю: «{pick}»! Мур, точно не прогадаешь 🐱"})
                        continue

                # Мини-игра «Угадай число» от 1 до 100
                if low.startswith("/guess") or (mentions_barsik and "угадай число" in low):
                    secret = random.randint(1, 100)
                    st["guess_num"] = secret
                    st["guess_tries"] = 0
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"Я загадал число от 1 до 100! 🎲 Пиши свой вариант в чат, {sender_name} (отмена: стоп число)"})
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
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"В точку, {sender_name}! 🎉 Это было число {sec}! Угадал с {tries}-й попытки 🏆"})
                        elif num < sec:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Моё число БОЛЬШЕ, чем {num} ⬆️"})
                        else:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Моё число МЕНЬШЕ, чем {num} ⬇️"})
                        continue

                owner_flag = is_owner_user(sender)
                ignored_users = st.setdefault("ignored", set())
                sender_uname = str(sender.get("username") or "").lstrip("@").lower()
                if not owner_flag and (str(sender_id) in ignored_users or (sender_uname and sender_uname in ignored_users)):
                    continue

                if owner_flag:
                    if low.startswith("/chats"):
                        if not known_groups:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Пока не вижу ни одной группы, хозяин. Напиши что-нибудь в группе с Барсиком, чтобы я её запомнил 🐾"})
                            continue
                        g_lines = []
                        for idx, (gid, gtitle) in enumerate(known_groups.items(), 1):
                            mark = " ✅" if str(owner_target_chat) == str(gid) else ""
                            g_lines.append(f"{idx}. {gtitle} (ID: {gid}){mark}")
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "📋 Чаты Барсика:\n" + "\n".join(g_lines) + "\n\nВыбрать чат: `/chat 1` (или `/chat ID`)"})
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
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"🎯 Целевой чат выбран: **{known_groups[chosen_id]}** (`{chosen_id}`)"})
                        else:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Не нашёл такой чат. Посмотри список через `/chats` 🐾"})
                        continue

                    if low.startswith("/say"):
                        if chat.get("type") != "private":
                            try:
                                pg_call("deleteMessage", {"chat_id": chat_id, "message_id": msg["message_id"]})
                            except Exception:
                                pass
                            pg_call("sendMessage", {"chat_id": OWNER_ID, "text": "Хозяин, команду `/say` теперь пиши мне сюда в личку, чтобы в группе никто не видел 🐱"})
                            continue
                        say_txt = re.sub(r"^/say(?:@barsik_chat_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        if not say_txt:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Напиши текст после команды, например: `/say Всем мяу!` 🐾"})
                            continue
                        target_gid = owner_target_chat or (next(iter(known_groups)) if known_groups else None)
                        if not target_gid:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Я пока не запомнил ни одной группы. Пусть в чате напишут любое сообщение, или задай ID через `/chat -100...` 🐱"})
                            continue
                        pg_call("sendMessage", {"chat_id": int(target_gid) if str(target_gid).lstrip("-").isdigit() else target_gid, "text": say_txt})
                        g_name = known_groups.get(str(target_gid), target_gid)
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"✅ Отправлено в «{g_name}»: {say_txt}"})
                        continue

                    if low.startswith("/ignore") or low.startswith("/unignore"):
                        is_un = low.startswith("/unignore")
                        arg = re.sub(r"^/(?:un)?ignore(?:@barsik_chat_bot)?\s*", "", low).strip().lstrip("@")
                        if not arg and reply_to:
                            r_from = reply_to.get("from") or {}
                            arg = str(r_from.get("username") or r_from.get("id") or "").lstrip("@").lower()
                        if not arg:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Хозяин, укажи @username или ответь на сообщение. В игноре сейчас: {', '.join(ignored_users) if ignored_users else 'пусто'} 🐾"})
                            continue
                        if is_un or arg in ignored_users:
                            ignored_users.discard(arg)
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Снял игнор с @{arg}, хозяин! Снова с ним разговариваю 🐱"})
                        else:
                            ignored_users.add(arg)
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Принято, хозяин @anonim! Игнорирую @{arg} в этом чате 😼"})
                        continue

                    if low.startswith("/mood"):
                        m_arg = re.sub(r"^/mood(?:@barsik_chat_bot)?\s*", "", low).strip()
                        moods = {
                            "добрый": ("Максимально ласковый, нежный, заботливый и поддерживающий кот, постоянно мурлычет и хвалит собеседников.", "Ласковый мурлыка 😻"),
                            "дерзкий": ("Дерзкий, саркастичный, острый на язык уличный кот-тролль, подкалывает собеседников с юмором, но без запрещённой жести.", "Дерзкий тролль 😼"),
                            "учёный": ("Серьёзный профессор-эрудит, отвечает глубоко, научно, философски и развёрнуто, как академик в кошачьей шкуре.", "Учёный профессор 🎓"),
                            "база": ("", "Стандартный харизматичный Барсик 🐱")
                        }
                        if m_arg not in moods:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Выбери режим, хозяин: `/mood добрый`, `/mood дерзкий`, `/mood учёный` или `/mood база` 🐾"})
                            continue
                        st["mood_prompt"], label = moods[m_arg]
                        st["history"] = []
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"Характер переключён на: **{label}**! Память обновлена 🐾"})
                        continue
                    if low.startswith("/leave"):
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "Слушаюсь, хозяин @anonim! Ухожу спать 🐾"})
                        pg_call("leaveChat", {"chat_id": chat_id})
                        continue
                    if low.startswith("/reset"):
                        st["history"] = []
                        st["active"] = False
                        st["guess_num"] = None
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "Мяу, хозяин @anonim, память чата и игры полностью очищены! 🐱"})
                        continue
                    if low.startswith("/status"):
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"🐾 Статус Барсика для @anonim:\n• Активных чатов в памяти: {len(local_chats)}\n• Сообщений в истории этого чата: {len(st.get('history', []))}\n• ИИ Groq: {'активен ✅' if GROQ_KEY else 'нет ключа ❌'}"})
                        continue

                if False:
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "Мяу, ухожу спать 🐾"})
                    pg_call("leaveChat", {"chat_id": chat_id})
                    continue

                if has_profanity(text):
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"{sender_name}, смастерился, -аура"})
                    continue

                if low.startswith("/start"):
                    st["dialog_until"] = now + (600 if owner_flag else 240)
                    st["last_user"] = sender_id
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": "Мяу! Я Барсик 🐱\nПиши мне в чат — поболтаем о чём угодно! А если захочешь сыграть в «Города», скажи: Барсик давай поиграем"
                    })
                    continue

                if st["active"] and any(w in low for w in ("стоп игра", "хватит играть", "/stop", "выход из игры", "сдаюсь")):
                    score = st["score"]
                    st.update({"active": False, "used": set(), "need": "", "score": 0, "dialog_until": now + 120, "last_user": sender_id})
                    pg_call("sendMessage", {"chat_id": chat_id, "text": f"Окей, заканчиваем! Всего назвали {score} городов 🏆 О чём поболтаем теперь, {sender_name}? 🐾"})
                    continue

                if st["active"] and any(w in low for w in ("подсказка", "не знаю", "помоги", "какой город")):
                    hints = [c for c in CITIES if normalize_city(c).startswith(st["need"]) and normalize_city(c) not in st["used"]]
                    if hints:
                        h = random.choice(hints)
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"Шепчу на ушко, {sender_name}: попробуй город «{h}» 🐱"})
                    else:
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"На букву «{st['need'].upper()}» города кончились! Пиши «стоп игра» 🐾"})
                    continue

                if low.startswith("/play") or (mentions_barsik and any(w in low for w in ("поиграем", "играть", "в города", "го в игру", "давай игру"))):
                    first_city = random.choice(CITIES)
                    need = last_valid_letter(first_city)
                    st.update({"active": True, "used": {normalize_city(first_city)}, "need": need, "score": 1})
                    pg_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": f"Погнали в «Города»! 🏙\nЯ начинаю: {first_city}.\nТебе на букву «{need.upper()}»!\n(Подсказка: напиши «подсказка» | Выйти: «стоп игра»)"
                    })
                    continue

                if st["active"]:
                    cand_raw = re.sub(r"^/c(?:@barsik_chat_bot)?\s*", "", low)
                    cand = normalize_city(cand_raw)
                    # Если это попытка назвать город (1-3 слова без вопросительного знака)
                    if cand and len(cand.split()) <= 3 and "?" not in text and not mentions_barsik:
                        if cand not in CITY_MAP:
                            pg_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": f"Мяу, {sender_name}, я такого города «{cand_raw.strip()}» на карте не знаю 🐱 Напиши реальный город на «{st['need'].upper()}» (или напиши «подсказка»)"
                            })
                            continue
                        real_user_city = CITY_MAP[cand]
                        if st["need"] and not cand.startswith(st["need"]):
                            pg_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": f"Не подходит! Город {real_user_city} начинается не на ту букву — нужен город на «{st['need'].upper()}» 🐾"
                            })
                            continue
                        if cand in st["used"]:
                            pg_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": f"Город {real_user_city} уже был в этой игре! Назови другой на «{st['need'].upper()}» 🐱"
                            })
                            continue

                        st["used"].add(cand)
                        st["score"] += 1
                        next_letter = last_valid_letter(real_user_city)
                        options = [c for c in CITIES if normalize_city(c).startswith(next_letter) and normalize_city(c) not in st["used"]]
                        if not options:
                            sc = st["score"]
                            st.update({"active": False, "used": set(), "need": "", "score": 0, "dialog_until": now + 120})
                            pg_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": f"Мяу... я сдаюсь, больше не знаю городов на «{next_letter.upper()}»! Ты победил! Всего городов: {sc} 🏆"
                            })
                            continue
                        bot_city = random.choice(options)
                        st["used"].add(normalize_city(bot_city))
                        st["score"] += 1
                        st["need"] = last_valid_letter(bot_city)
                        pg_call("sendMessage", {
                            "chat_id": chat_id,
                            "text": f"Принято: {real_user_city} ✅\nМой город: {bot_city} (счёт: {st['score']}).\nТебе на букву «{st['need'].upper()}» 🐾"
                        })
                        continue

                in_active_dialogue = (now < st.get("dialog_until", 0) and st.get("last_user") == sender_id)
                if mentions_barsik or is_reply_to_bot or chat.get("type") == "private" or in_active_dialogue:
                    st["dialog_until"] = now + (600 if owner_flag else 240)
                    st["last_user"] = sender_id
                    if any(w in low for w in ("забудь", "сбрось память", "новая тема")):
                        st["history"] = []
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"Мяу, {sender_name}, вытряхнул всё из пушистой головы! О чём поболтаем с чистого листа? 🐱"})
                        continue
                    try:
                        pg_call("sendChatAction", {"chat_id": chat_id, "action": "typing"})
                    except Exception:
                        pass
                    ai_speaker = f"ХОЗЯИН @anonim ({sender_name})" if owner_flag else sender_name
                    ans = ask_barsik_ai(st, ai_speaker, text)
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

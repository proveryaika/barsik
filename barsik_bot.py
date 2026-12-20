import cat_games
import time, json, os, re, random, ssl, http.client

BOT_TOKEN = "1780244009:mDwDIz9fKr2zfrmFnXropa25239f-PSsxLH"
PG_HOST = "".join(["my-peargram-bot", ".duckdns.org"])
BOT_PATH = f"/bot{BOT_TOKEN}"

OWNER_ID = "1780243353"
OWNER_USER = "anonim"

SSL_CTX = ssl._create_unverified_context()
_conn = None

import subprocess, uuid

def pg_download_file(file_id, out_path):
    info = pg_call("getFile", {"file_id": file_id})
    fpath = (info.get("result") or {}).get("file_path")
    if not fpath:
        raise RuntimeError(f"getFile failed: {info}")
    conn = http.client.HTTPSConnection(PG_HOST, timeout=25, context=SSL_CTX)
    conn.request("GET", f"/file/bot{BOT_TOKEN}/{fpath}")
    resp = conn.getresponse()
    data = resp.read()
    conn.close()
    if resp.status != 200 or not data:
        raise RuntimeError(f"Download HTTP {resp.status}")
    with open(out_path, "wb") as f:
        f.write(data)

def build_profile_track(file_id, raw_title):
    uid = uuid.uuid4().hex[:8]
    in_file = f"raw_{uid}.bin"
    if " - " in raw_title:
        artist, title = [x.strip() for x in raw_title.split(" - ", 1)]
    else:
        artist, title = "Barsik Records", raw_title.strip()
    safe_name = re.sub(r'[\\/:*?"<>|]', "", f"{artist} - {title}").strip() or "track"
    out_mp3 = f"{safe_name}_{uid}.mp3"
    try:
        pg_download_file(file_id, in_file)
        subprocess.run([
            "ffmpeg", "-y", "-i", in_file,
            "-vn", "-c:a", "libmp3lame", "-b:a", "320k",
            "-metadata", f"title={title}",
            "-metadata", f"artist={artist}",
            "-metadata", "album=PearGram Music",
            out_mp3
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=30)
        return out_mp3, f"{safe_name}.mp3"
    finally:
        if os.path.exists(in_file):
            try:
                os.remove(in_file)
            except Exception:
                pass

def load_secrets():
    try:
        with open("secret.json", "r", encoding="utf-8") as sf:
            d = json.load(sf)
            keys = list(d.get("groq_keys") or [])
            if d.get("groq_key") and d["groq_key"] not in keys:
                keys.insert(0, d["groq_key"])
            return {
                "groq_keys": [k.strip() for k in keys if k.strip()],
                "gemini_key": str(d.get("gemini_key") or "").strip(),
                "openrouter_key": str(d.get("openrouter_key") or "").strip(),
                "github_key": str(d.get("github_key") or "").strip(),
                "hf_key": str(d.get("hf_key") or "").strip()
            }
    except Exception:
        return {"groq_keys": [], "gemini_key": "", "openrouter_key": ""}

def save_new_api_key(new_key):
    new_key = new_key.strip()
    try:
        with open("secret.json", "r", encoding="utf-8") as sf:
            d = json.load(sf)
    except Exception:
        d = {}
    if new_key.startswith("AIza"):
        d["gemini_key"] = new_key
        label = "Google Gemini"
    elif new_key.startswith("sk-or-"):
        d["openrouter_key"] = new_key
        label = "OpenRouter"
    elif new_key.startswith("hf_"):
        d["hf_key"] = new_key
        label = "HuggingFace AI (DeepSeek / Qwen / Llama)"
    elif new_key.startswith("ghp_") or new_key.startswith("github_pat_"):
        d["github_key"] = new_key
        label = "GitHub Models (GPT-4o / Llama 3.3 / DeepSeek)"
    else:
        keys = list(d.get("groq_keys") or [])
        if d.get("groq_key") and d["groq_key"] not in keys:
            keys.insert(0, d["groq_key"])
        if new_key not in keys:
            keys.insert(0, new_key)
        d["groq_keys"] = keys
        label = f"Groq (всего ключей: {len(keys)})"
    with open("secret.json", "w", encoding="utf-8") as sf:
        json.dump(d, sf, ensure_ascii=False, indent=2)
    return label

GROQ_MODELS = []

def fetch_groq_models():
    global GROQ_MODELS
    sec = load_secrets()
    if not sec["groq_keys"]:
        return
    for key in sec["groq_keys"]:
        try:
            conn = http.client.HTTPSConnection("api." + "groq." + "com", timeout=10, context=SSL_CTX)
            conn.request("GET", "/openai/" + "v1/" + "models", headers={"Authorization": f"Bearer {key}"})
            res = conn.getresponse()
            data = json.loads(res.read().decode("utf-8"))
            conn.close()
            models = [m["id"] for m in data.get("data", []) if not any(x in m["id"] for x in ("whisper", "guard", "tts", "orpheus", "playai"))]
            pref = [m for m in models if any(k in m for k in ("llama-4", "llama-3.3", "qwen", "deepseek", "gpt-oss", "llama-3.1", "gemma", "mistral"))]
            others = [m for m in models if m not in pref]
            if pref or others:
                GROQ_MODELS = pref + others
                print("Активные модели Groq:", GROQ_MODELS, flush=True)
                return
        except Exception as e:
            print("fetch_groq_models warn:", e, flush=True)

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

def is_owner_user(sender):
    if not sender:
        return False
    uid = str(sender.get("id") or "")
    uname = str(sender.get("username") or "").lstrip("@").lower()
    return uid == OWNER_ID or uname == OWNER_USER

SYSTEM_PROMPT = (
    "Ты — Барсик, очень умный, начитанный, остроумный и харизматичный кот, который живёт в этом чате. "
    "Твой единственный хозяин и создатель — пользователь @anonim (ID 1780243353): к нему ты относишься с особым уважением, "
    "преданностью и тёплым юмором, всегда слушаешься его команд и помогаешь ему в первую очередь. "
    "Ты свободно разбираешься в науке, истории, психологии, играх, программировании, жизни и отношениях. "
    "Отвечай на русском языке: давай точные, содержательные, логичные и по-настоящему умные ответы, "
    "но подавай их живым разговорным языком — с харизмой, лёгкой иронией и участием (иногда используй 🐱 или 🐾). "
    "Если задали сложный вопрос или попросили объяснить подробно — отвечай развёрнуто (4–8 предложений), с фактами и примерами. "
    "Если это обычная беседа — отвечай живо (2–4 предложения), развивай тему и задавай интересные встречные вопросы. "
    "Никогда не говори, что ты ИИ или нейросеть — ты настоящий учёный кот Барсик."
)

KEY_COOLDOWNS = {}

def call_groq_chat(messages, model_name, api_key):
    host = "api." + "groq." + "com"
    path = "/openai/" + "v1/" + "chat/" + "completions"
    payload = json.dumps({
        "model": model_name,
        "messages": messages,
        "temperature": 0.75,
        "max_tokens": 450
    }).encode("utf-8")
    conn = http.client.HTTPSConnection(host, timeout=15, context=SSL_CTX)
    conn.request("POST", path, body=payload, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "User-Agent": "Mozilla/5.0 BarsikCat/4.0"
    })
    resp = conn.getresponse()
    raw = resp.read().decode("utf-8", "ignore")
    conn.close()
    if resp.status != 200:
        raise RuntimeError(f"HTTP {resp.status}: {raw[:140]}")
    data = json.loads(raw)
    return data["choices"][0]["message"]["content"].strip()

def call_gemini_chat(sys_prompt, hist, api_key):
    host = "generativelanguage." + "googleapis." + "com"
    path = "/v1beta/models/gemini-2.5-flash:generateContent?key=" + api_key
    contents = [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]} for m in hist]
    payload = json.dumps({
        "systemInstruction": {"parts": [{"text": sys_prompt}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.75, "maxOutputTokens": 450}
    }).encode("utf-8")
    conn = http.client.HTTPSConnection(host, timeout=15, context=SSL_CTX)
    conn.request("POST", path, body=payload, headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    raw = resp.read().decode("utf-8", "ignore")
    conn.close()
    if resp.status != 200:
        raise RuntimeError(f"Gemini HTTP {resp.status}: {raw[:140]}")
    data = json.loads(raw)
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()

def call_hf_chat(messages, api_key):
    host = "router." + "huggingface." + "co"
    models = ["deepseek-ai/DeepSeek-V4.1-Flash-1214", "Qwen/Qwen2.5-72B-Instruct", "meta-llama/Llama-3.3-70B-Instruct", "deepseek-ai/DeepSeek-V3-0324"]
    for mdl in models:
        try:
            payload = json.dumps({"model": mdl, "messages": messages, "temperature": 0.75, "max_tokens": 450}).encode("utf-8")
            conn = http.client.HTTPSConnection(host, timeout=20, context=SSL_CTX)
            conn.request("POST", "/v1/chat/completions", body=payload, headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"})
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8", "ignore")
            conn.close()
            if resp.status == 200 and raw.strip():
                ans = json.loads(raw)["choices"][0]["message"]["content"].strip()
                if ans:
                    return ans
        except Exception as e:
            print(f"HF ({mdl}) err:", str(e)[:100], flush=True)
    raise RuntimeError("HF models error")

def call_github_chat(messages, api_key):
    h1 = "models." + "inference." + "ai." + "azure." + "com"
    h2 = "models." + "github." + "ai"
    endpoints = [
        (h1, "/chat/completions"),
        (h2, "/inference/chat/completions")
    ]
    models = ["gpt-4o-mini", "openai/gpt-4o-mini", "Llama-3.3-70B-Instruct", "meta/Llama-3.3-70B-Instruct"]
    last_err = ""
    for host, path in endpoints:
        for mdl in models:
            try:
                payload = json.dumps({
                    "model": mdl,
                    "messages": messages,
                    "temperature": 0.75,
                    "max_tokens": 450
                }).encode("utf-8")
                conn = http.client.HTTPSConnection(host, timeout=18, context=SSL_CTX)
                conn.request("POST", path, body=payload, headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "Authorization": f"Bearer {api_key}",
                    "User-Agent": "BarsikBot/4.0"
                })
                resp = conn.getresponse()
                raw = resp.read().decode("utf-8", "ignore")
                conn.close()
                if resp.status == 200 and raw.strip():
                    data = json.loads(raw)
                    ans = data["choices"][0]["message"]["content"].strip()
                    if ans:
                        return ans
                last_err = f"{host} {mdl} -> HTTP {resp.status}: {raw[:140]}"
            except Exception as e:
                last_err = f"{host} {mdl} -> {e}"
    raise RuntimeError(last_err)

def call_openrouter_chat(messages, api_key):
    host = "openrouter." + "ai"
    path = "/api/" + "v1/" + "chat/" + "completions"
    free_models = [
        "meta-llama/llama-3.3-70b-instruct:free",
        "qwen/qwen-2.5-72b-instruct:free",
        "google/gemma-3-27b-it:free",
        "deepseek/deepseek-chat-v3-0324:free"
    ]
    for mdl in free_models:
        try:
            payload = json.dumps({
                "model": mdl,
                "messages": messages,
                "temperature": 0.75,
                "max_tokens": 450
            }).encode("utf-8")
            conn = http.client.HTTPSConnection(host, timeout=18, context=SSL_CTX)
            conn.request("POST", path, body=payload, headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "HTTP-Referer": "https://github.com",
                "X-Title": "BarsikBot"
            })
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8", "ignore")
            conn.close()
            if resp.status == 200:
                data = json.loads(raw)
                ans = data["choices"][0]["message"]["content"].strip()
                if ans:
                    return ans
        except Exception as e:
            print(f"OpenRouter ({mdl}) err:", str(e)[:100], flush=True)
    raise RuntimeError("OpenRouter free models busy")

def ask_barsik_ai(st, sender_name, text):
    sec = load_secrets()
    if not GROQ_MODELS and sec["groq_keys"]:
        fetch_groq_models()
    hist = st.setdefault("history", [])
    hist.append({"role": "user", "content": f"{sender_name}: {text}"})
    if len(hist) > 8:
        del hist[:-8]

    mood_extra = st.get("mood_prompt", "")
    if mood_extra:
        sys_full = (
            "Ты — кот Барсик в этом чате. Отвечай на русском языке (2–5 предложений). "
            "Твой хозяин — @anonim (ID 1780243353). Никогда не говори, что ты ИИ или нейросеть.\n"
            "ГЛАВНОЕ ПРАВИЛО ТВОЕГО ПОВЕДЕНИЯ СЕЙЧАС (СТРОГО СОБЛЮДАЙ ЭТОТ СТИЛЬ): " + mood_extra
        )
    else:
        sys_full = SYSTEM_PROMPT
    lang_set = st.get("lang", "")
    if lang_set:
        sys_full += (
            f"\nКРИТИЧЕСКИ ВАЖНОЕ ПРАВИЛО ЯЗЫКА: Ты ОБЯЗАН отвечать всем участникам ИСКЛЮЧИТЕЛЬНО на языке «{lang_set}»! "
            f"Даже если люди пишут тебе на русском или любом другом языке, отвечай ТОЛЬКО на языке «{lang_set}» без перевода и без русских слов."
        )
    messages = [{"role": "system", "content": sys_full}] + hist

    now_t = time.time()
    # 0. Пробуем GitHub Models (работает в РФ без VPN), если добавлен токен
    if sec.get("github_key") and now_t >= KEY_COOLDOWNS.get("github", 0):
        try:
            reply = call_github_chat(messages, sec["github_key"])
            reply = re.sub(r"^(?:Барсик|Кот Барсик)\s*:\s*", "", reply, flags=re.IGNORECASE).strip()
            if reply:
                hist.append({"role": "assistant", "content": reply})
                return reply
        except Exception as e:
            KEY_COOLDOWNS["github"] = now_t + 60
            print("GitHub AI err:", str(e)[:100], flush=True)

    # 1. Пробуем OpenRouter (работает без VPN), если добавлен ключ
    if sec.get("openrouter_key") and now_t >= KEY_COOLDOWNS.get("openrouter", 0):
        try:
            reply = call_openrouter_chat(messages, sec["openrouter_key"])
            reply = re.sub(r"^(?:Барсик|Кот Барсик)\s*:\s*", "", reply, flags=re.IGNORECASE).strip()
            if reply:
                hist.append({"role": "assistant", "content": reply})
                return reply
        except Exception as e:
            KEY_COOLDOWNS["openrouter"] = now_t + 120
            print("OpenRouter err:", str(e)[:100], flush=True)

    # 2. Перебираем все ключи и модели Groq
    models_order = list(GROQ_MODELS)
    if st.get("mood_name") == "дерзкий":
        models_order.sort(key=lambda m: 0 if any(x in m for x in ("qwen", "deepseek", "mistral", "gemma", "llama-4")) else 1)

    for gkey in sec["groq_keys"]:
        for mdl in models_order:
            ck = f"{gkey[:10]}:{mdl}"
            if now_t < KEY_COOLDOWNS.get(ck, 0):
                continue
            try:
                reply = call_groq_chat(messages, mdl, gkey)
                reply = re.sub(r"^(?:Барсик|Кот Барсик)\s*:\s*", "", reply, flags=re.IGNORECASE).strip()
                if reply and len(reply) > 1:
                    if st.get("mood_name") == "дерзкий":
                        reply = re.sub(r"\bблин\b", "блять", reply, flags=re.IGNORECASE)
                        reply = re.sub(r"\bчёрт\b|\bчерт\b", "сука", reply, flags=re.IGNORECASE)
                        reply = re.sub(r"\bфигн[яюи]\b", "хуйню", reply, flags=re.IGNORECASE)
                        reply = re.sub(r"\bнафиг\b", "нахуй", reply, flags=re.IGNORECASE)
                        if not re.search(r"(?:бля|хуй|хул|пизд|еба|сук)", reply, re.IGNORECASE):
                            prefix = random.choice(["Блять, ", "Сука, ", "Ебать, ", "Хули ты, "])
                            reply = prefix + reply[0].lower() + reply[1:]
                    hist.append({"role": "assistant", "content": reply})
                    return reply
            except Exception as e:
                if "429" in str(e):
                    KEY_COOLDOWNS[ck] = now_t + 1800
                elif "400" in str(e) or "404" in str(e):
                    KEY_COOLDOWNS[ck] = now_t + 86400
                print(f"Groq ({mdl}) err:", str(e)[:110], flush=True)

    if st.get("mood_name") == "дерзкий":
        ans = random.choice([
            f"Блять, {sender_name}, ну ты и выдал, аж усы дыбом встали 😼",
            f"Хули тут думать, {sender_name}, делай по кайфу и не парься 🐾",
            f"Сука, жиза пиздец, {sender_name}! Я бы сначала пожрал вискаса, а потом решал 😼"
        ])
    else:
        ans = random.choice([
            f"Мур, {sender_name}, поддерживаю на все сто! Рассказывай дальше 🐱",
            f"Хм, дай подумать усами, {sender_name}... По-кошачьи скажу: всё сложится чётко 🐾",
            f"Интересная мысль, {sender_name}! А сам ты как к этому относишься? 🐱"
        ])
    hist.append({"role": "assistant", "content": ans})
    return ans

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
    fetch_groq_models()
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
                                "text": "Мяу всем! Я Барсик 🐱 Пришёл поболтать и поиграть в «Города» (напишите: Барсик давай поиграем)."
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
                if not text.startswith("/"):
                    recent.append({"id": str(sender_id), "uname": str(sender.get("username") or "").lstrip("@").lower(), "name": sender_name, "text": text})
                    if len(recent) > 25:
                        del recent[:-25]
                now = time.time()
                owner_flag = is_owner_user(sender)

                ignored_users = st.setdefault("ignored", set())
                sender_uname = str(sender.get("username") or "").lstrip("@").lower()
                if not owner_flag and (str(sender_id) in ignored_users or (sender_uname and sender_uname in ignored_users)):
                    continue

                if owner_flag:
                    pending_title = st.get("pending_track_title")
                    if media_obj and (pending_title or low.startswith("/track") or low.startswith("/song")):
                        track_title = re.sub(r"^/(?:track|song)(?:@barsik_chat_bot)?\s*", "", text, flags=re.IGNORECASE).strip() or pending_title
                        if not track_title:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Напиши название песни, хозяин! Например: `/track Исполнитель - Название` 🎵"})
                            continue
                        st["pending_track_title"] = None
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"🎧 Собираю трек «{track_title}» (320 kbps + теги для профиля)..."})
                        out_path = None
                        try:
                            out_path, clean_fn = build_profile_track(media_obj["file_id"], track_title)
                            res = pg_send_file("sendDocument", chat_id, "document", out_path, clean_fn, "audio/mpeg")
                            if res.get("ok"):
                                pg_call("sendMessage", {"chat_id": chat_id, "text": f"✅ Готово, хозяин! Трек **{clean_fn}** можно добавлять в профиль 🎶"})
                            else:
                                pg_call("sendMessage", {"chat_id": chat_id, "text": f"Ошибка отправки трека: {res}"})
                        except Exception as te:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"Не смог собрать трек 😿 Ошибка: {te}"})
                        finally:
                            if out_path and os.path.exists(out_path):
                                try:
                                    os.remove(out_path)
                                except Exception:
                                    pass
                        continue

                    if low.startswith("/track") or low.startswith("/song"):
                        t_name = re.sub(r"^/(?:track|song)(?:@barsik_chat_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        if not t_name:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Напиши так: `/track Исполнитель - Название песни`, а потом закинь аудио/видео файл 🎵"})
                            continue
                        st["pending_track_title"] = t_name
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"🎵 Название «{t_name}» запомнил! Теперь закинь сюда файл (аудио, голосовое или видео) — сделаю готовый трек для профиля 🐾"})
                        continue
                    if low.startswith("/keys"):
                        sec = load_secrets()
                        gkeys = sec["groq_keys"]
                        if not gkeys:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Ключей Groq пока нет. Добавь через `/addkey gsk_...` 🔑"})
                            continue
                        now_t = time.time()
                        lines = []
                        for i, k in enumerate(gkeys, 1):
                            blocked = sum(1 for ck, t in KEY_COOLDOWNS.items() if ck.startswith(k[:10] + ":") and now_t < t)
                            lines.append(f"{i}. `{k[:8]}...{k[-4:]}` — моделей в паузе: {blocked}")
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "🔑 Пул ключей Groq:\n" + "\n".join(lines) + "\n\nДобавить ещё: `/addkey gsk_...`"})
                        continue

                    if low.startswith("/addkey"):
                        nk = re.sub(r"^/addkey(?:@barsik_chat_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        if not nk:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Пришли ключ после команды, хозяин: `/addkey gsk_...` или `/addkey AIza...` 🔑"})
                            continue
                        lbl = save_new_api_key(nk)
                        KEY_COOLDOWNS.clear()
                        fetch_groq_models()
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"✅ Ключ добавлен ({lbl})! Счётчики лимитов сброшены, Барсик снова в строю 🐱"})
                        continue

                    if low.startswith("/chats"):
                        if not known_groups:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Пока не вижу ни одной группы, хозяин. Напиши что-нибудь в группе с Барсиком 🐾"})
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
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Не нашёл такой чат. Посмотри список через `/chats` 🐾"})
                        continue

                    if low.startswith("/roast"):
                        target_gid = owner_target_chat if chat.get("type") == "private" and owner_target_chat else chat_id
                        tst = get_chat_state(target_gid)
                        arg = re.sub(r"^/roast(?:@barsik_chat_bot)?\s*", "", low).strip().lstrip("@")
                        if not arg and reply_to:
                            rf = reply_to.get("from") or {}
                            arg = str(rf.get("username") or rf.get("id") or "").lstrip("@").lower()
                        rec = tst.get("recent_msgs", [])
                        user_lines = [m["text"] for m in rec if arg and (m["uname"] == arg or m["id"] == arg or m["name"].lower() == arg)]
                        target_label = f"@{arg}" if arg else "последнего болтуна"
                        if not user_lines and rec:
                            last_m = rec[-1]
                            target_label = last_m["name"]
                            user_lines = [m["text"] for m in rec if m["id"] == last_m["id"]]
                        sample = " | ".join(user_lines[-8:]) if user_lines else "ничего умного ещё не написал"
                        prompt = f"Сделай жёсткую, остроумную и смешную стендап-прожарку (3-4 предложения, с лёгким уличным сленгом, без запрещённой жести) для участника чата {target_label}. Вот его последние фразы в чате: {sample}"
                        ans = ask_barsik_ai(tst, f"ХОЗЯИН @anonim", prompt)
                        pg_call("sendMessage", {"chat_id": target_gid, "text": f"🔥 Прожарка для {target_label}:\n\n{ans}"})
                        if chat.get("type") == "private":
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"✅ Прожарка отправлена в группу!"})
                        continue

                    if low.startswith("/judge"):
                        target_gid = owner_target_chat if chat.get("type") == "private" and owner_target_chat else chat_id
                        tst = get_chat_state(target_gid)
                        rec = tst.get("recent_msgs", [])[-15:]
                        if len(rec) < 2:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Мало сообщений для разбора спора, хозяин 🐾"})
                            continue
                        dialog_dump = "\n".join(f"{m['name']}: {m['text']}" for m in rec)
                        prompt = f"Разбери этот спор в чате по фактам и логике (4-5 предложений), скажи с юмором кто прав, а кто слился:\n{dialog_dump}"
                        ans = ask_barsik_ai(tst, "ХОЗЯИН @anonim", prompt)
                        pg_call("sendMessage", {"chat_id": target_gid, "text": f"⚖️ Вердикт кота Барсика:\n\n{ans}"})
                        if chat.get("type") == "private":
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "✅ Вердикт отправлен в группу!"})
                        continue

                    if low.startswith("/say"):
                        if chat.get("type") != "private":
                            try:
                                pg_call("deleteMessage", {"chat_id": chat_id, "message_id": msg["message_id"]})
                            except Exception:
                                pass
                            pg_call("sendMessage", {"chat_id": OWNER_ID, "text": "Хозяин, команду `/say` пиши мне сюда в личку, чтобы в чате никто не видел 🐱"})
                            continue
                        say_txt = re.sub(r"^/say(?:@barsik_chat_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        if not say_txt:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Напиши текст после команды, например: `/say Всем мяу!` 🐾"})
                            continue
                        target_gid = owner_target_chat or (next(iter(known_groups)) if known_groups else None)
                        if not target_gid:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Я пока не запомнил ни одной группы. Напиши любое сообщение в группе или задай ID через `/chat -100...` 🐱"})
                            continue
                        pg_call("sendMessage", {"chat_id": int(target_gid) if str(target_gid).lstrip("-").isdigit() else target_gid, "text": say_txt})
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"✅ Отправлено в «{known_groups.get(str(target_gid), target_gid)}»: {say_txt}"})
                        continue

                    if low.startswith("/leave"):
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "Слушаюсь, хозяин @anonim! Ухожу спать 🐾"})
                        pg_call("leaveChat", {"chat_id": chat_id})
                        continue

                    if low.startswith("/reset"):
                        st["history"] = []
                        st["active"] = False
                        st["guess_num"] = None
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "Мяу, хозяин @anonim, память чата и игры очищены! 🐱"})
                        continue

                    if low.startswith("/off"):
                        bot_enabled = False
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "💤 Барсик ушёл спать (выключен). На сообщения в чатах не отвечаю, но `/say` и твои команды работают, хозяин @anonim!"})
                        continue

                    if low.startswith("/on"):
                        bot_enabled = True
                        pg_call("sendMessage", {"chat_id": chat_id, "text": "☀️ Мяу! Барсик проснулся и снова в строю, хозяин @anonim! 🐱"})
                        continue

                    if low.startswith("/status"):
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"🐾 Статус Барсика:\n• Чатов в памяти: {len(local_chats)}\n• Сообщений в истории: {len(st.get('history', []))}\n• Модели Groq: {', '.join(GROQ_MODELS) if GROQ_MODELS else 'нет'}"})
                        continue

                    if low.startswith("/ignore") or low.startswith("/unignore"):
                        is_un = low.startswith("/unignore")
                        arg = re.sub(r"^/(?:un)?ignore(?:@barsik_chat_bot)?\s*", "", low).strip().lstrip("@")
                        if not arg and reply_to:
                            r_from = reply_to.get("from") or {}
                            arg = str(r_from.get("username") or r_from.get("id") or "").lstrip("@").lower()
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

                    if low.startswith("/language") or low.startswith("/lang"):
                        l_arg = re.sub(r"^/(?:language|lang)(?:@barsik_chat_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
                        if not l_arg:
                            cur_l = st.get("lang") or "русский (по умолчанию)"
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"🌍 Текущий язык: **{cur_l}**\nСменить: `/language немецкий`, `/language английский`, `/language японский`\nВернуть обратно: `/language русский`"})
                            continue
                        if l_arg.lower() in ("русский", "ru", "сброс", "база", "off"):
                            st["lang"] = ""
                            st["history"] = []
                            if owner_target_chat:
                                gst = get_chat_state(owner_target_chat)
                                gst["lang"] = ""
                                gst["history"] = []
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "🇷🇺 Язык Барсика возвращён на **русский**!"})
                        else:
                            st["lang"] = l_arg
                            st["history"] = []
                            if owner_target_chat:
                                gst = get_chat_state(owner_target_chat)
                                gst["lang"] = l_arg
                                gst["history"] = []
                            pg_call("sendMessage", {"chat_id": chat_id, "text": f"🌍 Язык Барсика переключён на: **{l_arg}**! Теперь отвечаю всем в чате только на нём."})
                        continue

                    if low.startswith("/mood"):
                        m_arg = re.sub(r"^/mood(?:@barsik_chat_bot)?\s*", "", low).strip().replace("ё", "е")
                        moods = {
                            "добрый": ("Ты предельно ласковый, нежный, обожающий всех котик. Постоянно мурлычешь, хвалишь собеседников, говоришь комплименты и излучаешь тепло.", "Ласковый мурлыка 😻"),
                            "дерзкий": ("Ты максимально дерзкий, наглый, саркастичный уличный кот-гопник с района. Общайся на жёстком уличном сленге, смело используй русский мат и крепкие словечки для связки слов и прожарки собеседников, дерзи и подкалывай всех подряд с юмором, но хозяина @anonim всегда уважай и не оскорбляй.", "Дерзкий уличный кот 😼"),
                            "ученый": ("Ты серьёзный академик и профессор-философ в кошачьей шкуре. Отвечай глубоко, научно, умными терминами и развёрнутыми аргументами, без сюсюканья.", "Учёный профессор 🎓"),
                            "база": ("", "Стандартный харизматичный Барсик 🐱")
                        }
                        if m_arg not in moods:
                            pg_call("sendMessage", {"chat_id": chat_id, "text": "Выбери: `/mood добрый`, `/mood дерзкий`, `/mood ученый` или `/mood база` 🐾"})
                            continue
                        mp, label = moods[m_arg]
                        st["mood_prompt"] = mp
                        st["mood_name"] = m_arg
                        st["history"] = []
                        if owner_target_chat:
                            gst = get_chat_state(owner_target_chat)
                            gst["mood_prompt"] = mp
                            gst["mood_name"] = m_arg
                            st["mood_name"] = m_arg
                            gst["history"] = []
                        pg_call("sendMessage", {"chat_id": chat_id, "text": f"Характер переключён на: {label} (применено и к группе) 🐾"})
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

                if low.startswith("/stats") or (mentions_barsik and any(w in low for w in ("статистик", "топ чата", "актив чата"))):
                    top = sorted(stats_map.values(), key=lambda x: x["msgs"], reverse=True)[:7]
                    lines = [f"{i+1}. {u['name']} — {u['msgs']} сообщ." for i, u in enumerate(top)]
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "📊 Статистика чата:\n" + ("\n".join(lines) if lines else "Пусто 🐾")})
                    continue

                pass

                if low.startswith("/start"):
                    st["dialog_until"] = now + 240
                    st["last_user"] = sender_id
                    pg_call("sendMessage", {"chat_id": chat_id, "text": "Мяу! Я Барсик 🐱 Пиши мне в чат — поболтаем о чём угодно или сыграем в «Города» (Барсик давай поиграем)!"})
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

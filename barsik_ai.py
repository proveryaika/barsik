import json, re, random, ssl, http.client

SSL_CTX = ssl._create_unverified_context()

def load_secrets():
    try:
        with open("secret.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_new_api_key(nk):
    nk = nk.strip()
    d = load_secrets()
    keys = list(d.get("groq_keys") or [])
    if nk.startswith("gsk_"):
        if nk not in keys:
            keys.insert(0, nk)
        d["groq_keys"] = keys
        lbl = f"Groq AI (ключей в пуле: {len(keys)})"
    else:
        d["custom_key"] = nk
        lbl = "API ключ"
    with open("secret.json", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    return lbl

def build_sys_prompt(st):
    mood = st.get("mood_name", "база")
    lang = st.get("lang", "")
    if mood == "дерзкий":
        style = (
            "Ты максимально дерзкий, наглый, прямолинейный уличный кот с района. "
            "Общайся на жёстком пацанском сленге, тролль и подкалывай собеседников без стеснения. "
            "НИКОГДА никого не называй хозяином. "
            "СТРОЖАЙШИЙ ЗАПРЕТ: категорически запрещено писать любой программный код, скрипты, HTML/Python/JS, "
            "решать задачи по учёбе или давать пошаговые инструкции! Если просят написать код или помочь с программированием — "
            "дерзко отшивай их, говори что ты уличный кот и у тебя лапки, а не клавиатура!"
        )
    elif mood == "добрый":
        style = "Ты предельно ласковый, добрый и понятный котик, отвечаешь тепло, просто и по делу. Никого не называй хозяином."
    elif mood == "ученый":
        style = "Ты умный кот-эрудит: объясняешь любые вещи максимально понятно, просто, структурно и по фактам. Никого не называй хозяином."
    else:
        style = (
            "Ты — Барсик, умный и сообразительный кот в чате. "
            "Отвечай максимально понятно, просто, прямо по сути вопроса и с лёгким юмором (2–4 коротких предложения без лишней воды). "
            "Никогда никого не называй хозяином."
        )
    base = f"Ты живой кот Барсик, никогда не говори что ты ИИ или бот. {style}"
    if lang:
        base += f"\nКРИТИЧЕСКОЕ ПРАВИЛО ЯЗЫКА: Отвечай ВСЕМ ИСКЛЮЧИТЕЛЬНО на языке «{lang}»! Даже если пишут на русском, отвечай ТОЛЬКО на языке «{lang}»."
    else:
        base += "\nОтвечай на понятном русском языке."
    return base

def clean_ai_text(raw_text, st):
    txt = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
    txt = re.sub(r"^(?:Барсик|Кот Барсик)\s*:\s*", "", txt, flags=re.IGNORECASE).strip()
    if st.get("mood_name") == "дерзкий" and not st.get("lang") and txt:
        w_b = "\u0431\u043b\u044f\u0442\u044c"
        w_s = "\u0441\u0443\u043a\u0430"
        w_n = "\u043d\u0430\u0445\u0443\u0439"
        w_p = "\u043f\u0438\u0437\u0434\u0435\u0446"
        w_e = "\u0435\u0431\u0430\u0442\u044c"
        w_h = "\u0445\u0443\u043b\u0438"
        w_hy = "\u0445\u0443\u0439\u043d\u044e"
        if "```" in txt or re.search(r"\b(?:def |import |print\(|function |const |let |var |<html>|public static)\b", txt):
            return random.choice([
                f"Какой {w_n} код, {w_b}? Я уличный кот, {w_s}, у меня лапки для вискаса, а не для твоей клавиатуры 😼",
                f"{w_h} ты кота программировать заставляешь, {w_b}? Иди сам свой код пиши, {w_p} 🐾",
                f"{w_e}, ну ты придумал — какой {w_n} код в дерзком режиме?! Отстань от кота, {w_s} 😼"
            ])
        txt = re.sub(r"\bблин\b", w_b, txt, flags=re.IGNORECASE)
        txt = re.sub(r"\bчёрт\b|\bчерт\b", w_s, txt, flags=re.IGNORECASE)
        txt = re.sub(r"\bфигн[яюи]\b|\bерунд[ауы]\b", w_hy, txt, flags=re.IGNORECASE)
        txt = re.sub(r"\bнафиг\b|\bзачем\b", w_n, txt, flags=re.IGNORECASE)
        txt = re.sub(r"\bофигеть\b|\bжесть\b|\bкошмар\b", w_p, txt, flags=re.IGNORECASE)
        txt = re.sub(r"\bпочему\b", w_h, txt, flags=re.IGNORECASE)
        parts = re.split(r"([.!?]+\s+)", txt)
        boosted = []
        for idx, part in enumerate(parts):
            if idx % 2 == 0 and part.strip():
                tag = random.choice([f"{w_b}, ", f"{w_s}, ", f"{w_e}, ", f"{w_n}, "])
                if not re.search(r"(?:\u0431\u043b\u044f|\u0445\u0443\u0439|\u0445\u0443\u043b|\u043f\u0438\u0437\u0434|\u0435\u0431\u0430|\u0441\u0443\u043a)", part, re.IGNORECASE):
                    part = tag + part[0].lower() + part[1:]
            boosted.append(part)
        txt = "".join(boosted)
        if not txt.endswith(("!", "?", "😼", "🐾")):
            txt += f", {w_b} 😼"
    return txt

def call_groq_api(messages, api_key):
    host = "api." + "groq." + "com"
    c = http.client.HTTPSConnection(host, timeout=10, context=SSL_CTX)
    c.request("GET", "/openai/v1/models", headers={"Authorization": f"Bearer {api_key}"})
    mdata = json.loads(c.getresponse().read().decode("utf-8", "ignore"))
    c.close()
    all_m = [m["id"] for m in mdata.get("data", []) if not any(x in m["id"] for x in ("whisper", "guard", "tts", "orpheus", "playai", "qwq"))]
    pref = [m for m in all_m if any(k in m for k in ("llama-3.3-70b", "llama-4", "qwen", "deepseek", "llama-3.1-8b", "gemma", "mistral"))]
    models = pref + [m for m in all_m if m not in pref]
    for mdl in models[:6]:
        try:
            payload = json.dumps({"model": mdl, "messages": messages, "temperature": 0.75, "max_tokens": 450}).encode("utf-8")
            conn = http.client.HTTPSConnection(host, timeout=16, context=SSL_CTX)
            conn.request("POST", "/openai/v1/chat/completions", body=payload, headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}"
            })
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8", "ignore").strip()
            conn.close()
            if resp.status == 200 and raw:
                ans = json.loads(raw)["choices"][0]["message"]["content"].strip()
                if ans:
                    return ans
        except Exception as e:
            print(f"Groq ({mdl}) err:", str(e)[:100], flush=True)
    raise RuntimeError("Groq models busy")

def call_pollinations(messages):
    host = "text." + "pollinations." + "ai"
    for mdl in ("openai", "mistral", "deepseek"):
        try:
            payload = json.dumps({
                "model": mdl,
                "messages": messages,
                "temperature": 0.75,
                "seed": random.randint(1, 99999)
            }).encode("utf-8")
            conn = http.client.HTTPSConnection(host, timeout=18, context=SSL_CTX)
            conn.request("POST", "/openai", body=payload, headers={
                "Content-Type": "application/json",
                "Accept-Encoding": "identity",
                "User-Agent": "Mozilla/5.0 BarsikCat/8.0"
            })
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8", "ignore").strip()
            conn.close()
            if resp.status == 200 and raw:
                if raw.startswith("{"):
                    ans = json.loads(raw)["choices"][0]["message"]["content"].strip()
                    if ans:
                        return ans
                else:
                    return raw
        except Exception as e:
            print(f"Pollinations ({mdl}) err:", str(e)[:100], flush=True)
    raise RuntimeError("Pollinations unavailable")

def ask_barsik(st, sender_name, text, owner_flag=False):
    hist = st.setdefault("history", [])
    speaker = sender_name
    hist.append({"role": "user", "content": f"{speaker}: {text}"})
    if len(hist) > 8:
        del hist[:-8]

    sys_full = build_sys_prompt(st)
    messages = [{"role": "system", "content": sys_full}] + hist

    sec = load_secrets()
    gkeys = list(sec.get("groq_keys") or [])
    for k in (sec.get("groq_key"), sec.get("custom_key")):
        if k and str(k).startswith("gsk_") and k not in gkeys:
            gkeys.append(k)

    reply = ""
    for gk in gkeys:
        try:
            reply = call_groq_api(messages, gk)
            if reply:
                break
        except Exception as e:
            print("Groq key err:", e, flush=True)

    if not reply:
        try:
            reply = call_pollinations(messages)
        except Exception as e:
            print("AI fallback used:", e, flush=True)

    if reply:
        reply = clean_ai_text(reply, st)
        if reply and len(reply) > 1:
            hist.append({"role": "assistant", "content": reply})
            return reply

    if st.get("mood_name") == "дерзкий":
        ans = random.choice([
            f"Блять, {sender_name}, чё за хуйню ты несёшь, кот аж поперхнулся 😼",
            f"Сука, {sender_name}, иди лучше хвост в /tail померь, чем мозги ебать 🐾",
            f"Ебать ты выдал, {sender_name}, ну и кадр нахуй 😼"
        ])
    else:
        ans = random.choice([
            f"Мур, {sender_name}, всё предельно понятно — поддерживаю! Рассказывай дальше 🐱",
            f"Хм, по-кошачьи скажу, {sender_name}: мысль здравая, двигаемся дальше 🐾"
        ])
    hist.append({"role": "assistant", "content": ans})
    return ans

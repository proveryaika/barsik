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
            "Ты максимально дерзкий, наглый, саркастичный уличный кот-тролль с района. "
            "Общайся на жёстком уличном сленге, смело используй русский мат и крепкие словечки для связки слов и прожарки, "
            "но хозяина @anonim (ID 1780243353) всегда уважай."
        )
    elif mood == "добрый":
        style = "Ты предельно ласковый, нежный и заботливый котик, постоянно мурлычешь, хвалишь и поддерживаешь."
    elif mood == "ученый":
        style = "Ты серьёзный академик и профессор-эрудит в кошачьей шкуре, отвечаешь научно, глубоко и развёрнуто."
    else:
        style = (
            "Ты — Барсик, очень умный, эрудированный, остроумный и харизматичный кот в чате. "
            "Твой единственный хозяин — @anonim (ID 1780243353). Отвечай содержательно, живо, с лёгким юмором (2–5 предложений)."
        )
    base = f"Ты живой кот Барсик, никогда не говори что ты ИИ или бот. {style}"
    if lang:
        base += f"\nКРИТИЧЕСКОЕ ПРАВИЛО ЯЗЫКА: Отвечай ВСЕМ ИСКЛЮЧИТЕЛЬНО на языке «{lang}»! Даже если пишут на русском, отвечай ТОЛЬКО на языке «{lang}»."
    else:
        base += "\nОтвечай на русском языке."
    return base

def call_groq_api(messages, api_key):
    host = "api." + "groq." + "com"
    c = http.client.HTTPSConnection(host, timeout=10, context=SSL_CTX)
    c.request("GET", "/openai/v1/models", headers={"Authorization": f"Bearer {api_key}"})
    mdata = json.loads(c.getresponse().read().decode("utf-8", "ignore"))
    c.close()
    all_m = [m["id"] for m in mdata.get("data", []) if not any(x in m["id"] for x in ("whisper", "guard", "tts", "orpheus", "playai"))]
    pref = [m for m in all_m if any(k in m for k in ("llama-3.3", "llama-4", "qwen", "deepseek", "gpt-oss", "llama-3.1", "gemma", "mistral"))]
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
    for mdl in ("openai", "mistral", "deepseek", "qwen-coder"):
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
                "User-Agent": "Mozilla/5.0 BarsikCat/7.0"
            })
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8", "ignore").strip()
            conn.close()
            if resp.status == 200 and raw:
                if raw.startswith("{"):
                    data = json.loads(raw)
                    ans = data["choices"][0]["message"]["content"].strip()
                    if ans:
                        return ans
                else:
                    return raw
        except Exception as e:
            print(f"Pollinations ({mdl}) err:", str(e)[:100], flush=True)
    raise RuntimeError("Pollinations unavailable")

def ask_barsik(st, sender_name, text, owner_flag=False):
    hist = st.setdefault("history", [])
    speaker = f"ХОЗЯИН @anonim ({sender_name})" if owner_flag else sender_name
    hist.append({"role": "user", "content": f"{speaker}: {text}"})
    if len(hist) > 8:
        del hist[:-8]

    sys_full = build_sys_prompt(st)
    messages = [{"role": "system", "content": sys_full}] + hist

    sec = load_secrets()
    gkeys = list(sec.get("groq_keys") or [])
    if sec.get("groq_key") and sec["groq_key"] not in gkeys:
        gkeys.append(sec["groq_key"])

    reply = ""
    for gk in gkeys:
        try:
            reply = call_groq_api(messages, gk)
            if reply:
                break
        except Exception as e:
            print("Groq key err:", e, flush=True)

    try:
        if not reply:
            reply = call_pollinations(messages)
        reply = re.sub(r"^(?:Барсик|Кот Барсик)\s*:\s*", "", reply, flags=re.IGNORECASE).strip()
        if reply and len(reply) > 1:
            if st.get("mood_name") == "дерзкий" and not st.get("lang"):
                reply = re.sub(r"\bблин\b", "блять", reply, flags=re.IGNORECASE)
                reply = re.sub(r"\bчёрт\b|\bчерт\b", "сука", reply, flags=re.IGNORECASE)
                reply = re.sub(r"\bфигн[яюи]\b", "хуйню", reply, flags=re.IGNORECASE)
                reply = re.sub(r"\bнафиг\b", "нахуй", reply, flags=re.IGNORECASE)
                if not re.search(r"(?:бля|хуй|хул|пизд|еба|сук)", reply, re.IGNORECASE):
                    reply = random.choice(["Блять, ", "Сука, ", "Ебать, "]) + reply[0].lower() + reply[1:]
            hist.append({"role": "assistant", "content": reply})
            return reply
    except Exception as e:
        print("AI fallback used:", e, flush=True)

    mood = st.get("mood_name", "база")
    if mood == "дерзкий":
        ans = random.choice([
            f"Блять, {sender_name}, ну ты и выдал, аж усы дыбом встали 😼",
            f"Хули тут думать, {sender_name}, делай по кайфу и не еби мозги 🐾",
            f"Сука, жиза пиздец, {sender_name}! Я бы сначала пожрал вискаса, а потом решал 😼"
        ])
    elif mood == "добрый":
        ans = f"Мур-мур, {sender_name}, поддерживаю тебя лапками! Рассказывай дальше 😻"
    elif mood == "ученый":
        ans = f"Весьма любопытное наблюдение, {sender_name}. С точки зрения логики всё закономерно 🎓"
    else:
        ans = random.choice([
            f"Мур, {sender_name}, поддерживаю на все сто! Рассказывай, что дальше? 🐱",
            f"Хм, дай подумать усами, {sender_name}... По-кошачьи скажу: всё сложится ровно 🐾",
            f"Интересная тема, {sender_name}! Я весь во внимании 🐱"
        ])
    hist.append({"role": "assistant", "content": ans})
    return ans

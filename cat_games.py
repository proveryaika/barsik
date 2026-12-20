import json, os, random, time, re

DB_FILE = "barsik_db.json"

def load_db():
    if not os.path.exists(DB_FILE):
        return {"users": {}}
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"users": {}}

def save_db(db):
    try:
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(db, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def get_player(db, uid, name, uname=""):
    u = db["users"].setdefault(str(uid), {
        "name": name, "uname": uname.lower(),
        "tail": 10, "coins": 50, "claws": 1,
        "wins": 0, "losses": 0, "last_tail": 0, "last_battle": 0
    })
    u["name"] = name
    if uname:
        u["uname"] = uname.lower()
    return u

def get_rank(tail):
    if tail < 15: return "Котёнок-коротыш 🍼"
    if tail < 30: return "Дворовый мурлыка 🐾"
    if tail < 55: return "Авторитет подъезда 😼"
    if tail < 90: return "Гроза района 🦁"
    if tail < 150: return "Мега-хвост 🏆"
    return "Легендарный Котозавр 👑"

def handle_game_command(text, low, sender, reply_to):
    uid = str(sender.get("id"))
    name = sender.get("first_name") or "Кот"
    uname = str(sender.get("username") or "").lstrip("@").lower()
    now = time.time()
    db = load_db()
    p = get_player(db, uid, name, uname)

    if low.startswith("/tail") or low in ("хвост", "мой хвост", "померить хвост", "длина хвоста"):
        wait = int(1800 - (now - p.get("last_tail", 0)))
        if wait > 0:
            save_db(db)
            return f"🐾 {name}, ты недавно мерил хвост!\n• Длина: **{p['tail']} см** ({get_rank(p['tail'])})\n• Баланс: **{p['coins']} 🪙**\n• Следующий замер через **{max(1, wait // 60)} мин.** (или `/shop`)"
        p["last_tail"] = now
        r = random.random()
        if r < 0.72:
            d, rw = random.randint(2, 12), random.randint(15, 45)
            p["tail"] += d; p["coins"] += rw
            msg = f"📏 {name} потянул хвост — вырос на **+{d} см**! 🎉\nТеперь: **{p['tail']} см** ({get_rank(p['tail'])})\nНаграда: **+{rw} 🪙** (баланс: {p['coins']} 🪙)"
        elif r < 0.90:
            d = random.randint(1, 5)
            p["tail"] = max(1, p["tail"] - d); p["coins"] += 10
            msg = f"🚪 Ай! {name} прищемил хвост дверью — минус **-{d} см** 😿\nТеперь: **{p['tail']} см** ({get_rank(p['tail'])})\nБонус: **+10 🪙**"
        else:
            d = random.randint(15, 25)
            p["tail"] += d; p["coins"] += 80
            msg = f"🔥 МЕГА-БУСТ! {name} нашёл золотую сметану — хвост вырос на **+{d} см**!\nТеперь: **{p['tail']} см** ({get_rank(p['tail'])})\nДжекпот: **+80 🪙**"
        save_db(db)
        return msg

    if low.startswith("/battle") or low.startswith("/fight") or low in ("битва", "кусь", "драка", "напасть"):
        cd = int(300 - (now - p.get("last_battle", 0)))
        if cd > 0:
            save_db(db)
            return f"😼 {name}, когти ещё не остыли! Подожди **{cd} сек.** перед новой битвой."
        target_uid, target_name = None, None
        arg = re.sub(r"^/(?:battle|fight)(?:@barsik_chat_bot)?\s*", "", low).strip().lstrip("@")
        if reply_to:
            rf = reply_to.get("from") or {}
            if not rf.get("is_bot") and str(rf.get("id")) != uid:
                target_uid = str(rf.get("id"))
                target_name = rf.get("first_name") or "Соперник"
                get_player(db, target_uid, target_name, str(rf.get("username") or "").lstrip("@"))
        if not target_uid and arg:
            for kid, uo in db["users"].items():
                if kid != uid and (uo.get("uname") == arg or uo.get("name", "").lower() == arg):
                    target_uid, target_name = kid, uo["name"]; break
        if not target_uid:
            others = [k for k in db["users"] if k != uid]
            if others:
                target_uid = random.choice(others)
                target_name = db["users"][target_uid]["name"]
        if not target_uid:
            save_db(db)
            return f"🐱 {name}, пока не с кем драться! Пусть кто-нибудь ещё напишет `/tail` или ответь на сообщение соперника командой `/battle`."

        enemy = db["users"][target_uid]
        p["last_battle"] = now
        mp = p["tail"] * 0.4 + p["claws"] * 12 + random.randint(1, 35)
        ep = enemy["tail"] * 0.4 + enemy["claws"] * 12 + random.randint(1, 35)
        hit = random.choice(["сделал жёсткий кусь за ухо", "прописал серию тыгыдыков по спине", "запустил когти в хвост", "применил ночной ор в 3 утра", "сбил соперника с подоконника"])

        if mp >= ep:
            loot = min(enemy["coins"], random.randint(20, 50)) if enemy["coins"] > 0 else 0
            bonus = random.randint(25, 45)
            enemy["coins"] = max(0, enemy["coins"] - loot)
            p["coins"] += loot + bonus; p["wins"] += 1; enemy["losses"] += 1
            save_db(db)
            return f"⚔️ **КОШАЧЬЯ БИТВА!**\n🐱 **{name}** (хвост {p['tail']} см, когти ур.{p['claws']}) VS 😾 **{target_name}** (хвост {enemy['tail']} см, когти ур.{enemy['claws']})\n\n💥 {name} {hit} и **ПОБЕДИЛ**!\n💰 Добыча: **+{bonus + loot} 🪙** (отжато: {loot} 🪙) | Побед: **{p['wins']}**"
        else:
            loot = min(p["coins"], random.randint(15, 40)) if p["coins"] > 0 else 0
            p["coins"] = max(0, p["coins"] - loot)
            enemy["coins"] += loot + 20; enemy["wins"] += 1; p["losses"] += 1
            save_db(db)
            return f"⚔️ **КОШАЧЬЯ БИТВА!**\n🐱 **{name}** (хвост {p['tail']} см, когти ур.{p['claws']}) VS 😾 **{target_name}** (хвост {enemy['tail']} см, когти ур.{enemy['claws']})\n\n💥 {target_name} {hit} и **ПОБЕДИЛ**!\n💸 {name} потерял **-{loot} 🪙** (осталось: {p['coins']} 🪙)"

    if low.startswith("/me") or low in ("профиль", "профиль кота", "мой кот", "баланс"):
        save_db(db)
        return f"🐱 **Паспорт кота — {name}**\n• Ранг: **{get_rank(p['tail'])}**\n• Длина хвоста: **{p['tail']} см**\n• Когти: **ур. {p['claws']}**\n• Кошелёк: **{p['coins']} 🪙**\n• Битвы: **{p['wins']} побед** / **{p['losses']} поражений**"

    if low.startswith("/shop") or low in ("магазин", "шоп", "прокачка"):
        save_db(db)
        return f"🛒 **Кошачий магазин** (баланс: **{p['coins']} 🪙**)\n\n1️⃣ **Вискас-турбо** (`+6..14 см` к хвосту) — **50 🪙** (`/buy корм`)\n2️⃣ **Заточка когтей** (сила до ур. {p['claws'] + 1}) — **{p['claws'] * 60} 🪙** (`/buy когти`)\n🎲 **Казино:** поставить монеты — `/bet 50`"

    if low.startswith("/buy"):
        it = re.sub(r"^/buy(?:@barsik_chat_bot)?\s*", "", low).strip()
        if it in ("корм", "вискас", "1"):
            if p["coins"] < 50: save_db(db); return f"😿 Нужно **50 🪙**, у тебя **{p['coins']} 🪙**."
            p["coins"] -= 50; g = random.randint(6, 14); p["tail"] += g; save_db(db)
            return f"🍖 {name} слопал Вискас-турбо! Хвост **+{g} см** -> **{p['tail']} см**! Остаток: {p['coins']} 🪙"
        if it in ("когти", "сила", "2"):
            pr = p["claws"] * 60
            if p["coins"] < pr: save_db(db); return f"😿 Нужно **{pr} 🪙**, у тебя **{p['coins']} 🪙**."
            p["coins"] -= pr; p["claws"] += 1; save_db(db)
            return f"🗡 {name} наточил когти до **ур. {p['claws']}**! Остаток: {p['coins']} 🪙"
        save_db(db); return "Напиши `/buy корм` или `/buy когти` (список: `/shop`) 🐾"

    if low.startswith("/bet"):
        arg = re.sub(r"^/bet(?:@barsik_chat_bot)?\s*", "", low).strip()
        if not arg.isdigit() or int(arg) <= 0: save_db(db); return "Укажи ставку, например: `/bet 30` 🎲"
        bet = int(arg)
        if p["coins"] < bet: save_db(db); return f"😿 Не хватает монет! Баланс: **{p['coins']} 🪙**."
        r = random.random()
        if r < 0.44: p["coins"] += bet; res = f"🎰 Выпало **x2**! Выигрыш **+{bet} 🪙** -> **{p['coins']} 🪙**"
        elif r < 0.50: w = bet * 3; p["coins"] += w; res = f"💎 ДЖЕКПОТ **x4**! Куш **+{w} 🪙** -> **{p['coins']} 🪙**"
        else: p["coins"] -= bet; res = f"📉 Мимо! Проигрыш **-{bet} 🪙** -> **{p['coins']} 🪙**"
        save_db(db); return res

    if low.startswith("/top") or low in ("топ", "топ котов", "топ хвостов", "лидеры"):
        users = list(db["users"].values())
        if not users: return "Пока никто не замерил хвост! Напиши `/tail` 🐾"
        by_t = sorted(users, key=lambda x: x.get("tail", 0), reverse=True)[:10]
        lines = [f"{i}. **{u['name']}** — хвост **{u.get('tail', 10)} см** | ⚔️ {u.get('wins', 0)} побед | **{u.get('coins', 0)} 🪙**" for i, u in enumerate(by_t, 1)]
        return "🏆 **ТОП КОТОВ ПО ДЛИНЕ ХВОСТА И БИТВАМ:**\n\n" + "\n".join(lines)

    return None

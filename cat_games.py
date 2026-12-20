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
        "name": name,
        "uname": uname.lower(),
        "tail": 10,
        "coins": 50,
        "claws": 1,
        "wins": 0,
        "losses": 0,
        "last_tail": 0,
        "last_battle": 0
    })
    u["name"] = name
    if uname:
        u["uname"] = uname.lower()
    return u

def get_rank(tail):
    if tail < 15:
        return "Котёнок-коротыш 🍼"
    if tail < 30:
        return "Дворовый мурлыка 🐾"
    if tail < 55:
        return "Авторитет подъезда 😼"
    if tail < 90:
        return "Гроза района 🦁"
    if tail < 150:
        return "Мега-хвост 🏆"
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
            mins = max(1, wait // 60)
            save_db(db)
            return (
                f"🐾 {name}, ты недавно уже мерил хвост!\n"
                f"• Длина: **{p['tail']} см** ({get_rank(p['tail'])})\n"
                f"• Баланс: **{p['coins']} 🪙**\n"
                f"• Следующий замер через **{mins} мин.** (или купи корм в `/shop`)"
            )
        p["last_tail"] = now
        roll = random.random()
        if roll < 0.72:
            delta = random.randint(2, 12)
            p["tail"] += delta
            reward = random.randint(15, 45)
            p["coins"] += reward
            msg = f"📏 {name} потянул хвост — вырос на **+{delta} см**! 🎉\nТеперь: **{p['tail']} см** ({get_rank(p['tail'])})\nНаграда: **+{reward} 🪙** (всего: {p['coins']} 🪙)"
        elif roll < 0.90:
            delta = random.randint(1, 5)
            p["tail"] = max(1, p["tail"] - delta)
            p["coins"] += 10
            msg = f"🚪 Ай! {name} прищемил хвост дверью — минус **-{delta} см** 😿\nТеперь: **{p['tail']} см** ({get_rank(p['tail'])})\nБонус: **+10 🪙**"
        else:
            delta = random.randint(15, 25)
            p["tail"] += delta
            p["coins"] += 80
            msg = f"🔥 МЕГА-БУСТ! {name} нашёл золотую сметану — хвост вырос на **+{delta} см**!\nТеперь: **{p['tail']} см** ({get_rank(p['tail'])})\nДжекпот: **+80 🪙**"
        save_db(db)
        return msg
    if low.startswith("/battle") or low.startswith("/fight") or low in ("битва", "кусь", "драка", "напасть"):
        cd = int(300 - (now - p.get("last_battle", 0)))
        if cd > 0:
            save_db(db)
            return f"😼 {name}, когти ещё не остыли! Подожди **{cd} сек.** перед следующей битвой."

        target_uid = None
        target_name = None
        arg = re.sub(r"^/(?:battle|fight)(?:@barsik_chat_bot)?\s*", "", low).strip().lstrip("@")
        if reply_to:
            rf = reply_to.get("from") or {}
            if not rf.get("is_bot") and str(rf.get("id")) != uid:
                target_uid = str(rf.get("id"))
                target_name = rf.get("first_name") or "Соперник"
                get_player(db, target_uid, target_name, str(rf.get("username") or "").lstrip("@"))
        if not target_uid and arg:
            for k_id, u_obj in db["users"].items():
                if k_id != uid and (u_obj.get("uname") == arg or u_obj.get("name", "").lower() == arg):
                    target_uid = k_id
                    target_name = u_obj["name"]
                    break
        if not target_uid:
            others = [k for k in db["users"] if k != uid]
            if others:
                target_uid = random.choice(others)
                target_name = db["users"][target_uid]["name"]

        if not target_uid:
            save_db(db)
            return f"🐱 {name}, пока не с кем драться! Пусть кто-нибудь напишет `/tail` или ответь на сообщение соперника командой `/battle`."

        enemy = db["users"][target_uid]
        p["last_battle"] = now

        my_power = p["tail"] * 0.4 + p["claws"] * 12 + random.randint(1, 35)
        en_power = enemy["tail"] * 0.4 + enemy["claws"] * 12 + random.randint(1, 35)

        hits = [
            "сделал жёсткий кусь за ухо",
            "прописал серию тыгыдыков по спине",
            "запустил когти в хвост противника",
            "применил ночной ор в 3 часа утра",
            "сбил соперника с подоконника"
        ]
        hit_desc = random.choice(hits)

        if my_power >= en_power:
            loot = min(enemy["coins"], random.randint(20, 50)) if enemy["coins"] > 0 else 0
            bonus = random.randint(25, 45)
            enemy["coins"] = max(0, enemy["coins"] - loot)
            p["coins"] += loot + bonus
            p["wins"] += 1
            enemy["losses"] += 1
            save_db(db)
            return (
                f"⚔️ **КОШАЧЬЯ БИТВА!**\n"
                f"🐱 **{name}** (хвост {p['tail']} см, когти ур.{p['claws']}) VS 😾 **{target_name}** (хвост {enemy['tail']} см, когти ур.{enemy['claws']})\n\n"
                f"💥 {name} {hit_desc} и **ПОБЕДИЛ**!\n"
                f"💰 Добыча: **+{bonus + loot} 🪙** (отжато у соперника: {loot} 🪙)\n"
                f"🏆 Побед у {name}: **{p['wins']}**"
            )
        else:
            loot = min(p["coins"], random.randint(15, 40)) if p["coins"] > 0 else 0
            p["coins"] = max(0, p["coins"] - loot)
            enemy["coins"] += loot + 20
            enemy["wins"] += 1
            p["losses"] += 1
            save_db(db)
            return (
                f"⚔️ **КОШАЧЬЯ БИТВА!**\n"
                f"🐱 **{name}** (хвост {p['tail']} см, когти ур.{p['claws']}) VS 😾 **{target_name}** (хвост {enemy['tail']} см, когти ур.{enemy['claws']})\n\n"
                f"💥 {target_name} {hit_desc} и **ОДЕРЖАЛ ПОБЕДУ**!\n"
                f"💸 {name} потерял в драке **-{loot} 🪙** (осталось: {p['coins']} 🪙)"
            )

    if low.startswith("/me") or low in ("профиль", "профиль кота", "мой кот", "баланс"):
        save_db(db)
        return (
            f"🐱 **Паспорт кота — {name}**\n"
            f"• Ранг: **{get_rank(p['tail'])}**\n"
            f"• Длина хвоста: **{p['tail']} см**\n"
            f"• Когти (сила): **ур. {p['claws']}**\n"
            f"• Кошелёк: **{p['coins']} 🪙**\n"
            f"• Битвы: **{p['wins']} побед** / **{p['losses']} поражений**"
        )
    if low.startswith("/shop") or low in ("магазин", "шоп", "прокачка"):
        save_db(db)
        claw_price = p["claws"] * 60
        return (
            f"🛒 **Кошачий магазин** (баланс: **{p['coins']} 🪙**)\n\n"
            f"1️⃣ **Вискас-турбо** (`+6..14 см` к хвосту сразу)\n"
            f"   Цена: **50 🪙** — купить: `/buy корм`\n\n"
            f"2️⃣ **Заточка когтей** (сила в `/battle` до ур. {p['claws'] + 1})\n"
            f"   Цена: **{claw_price} 🪙** — купить: `/buy когти`\n\n"
            f"🎲 **Казино кота:** поставить монеты — `/bet 50`"
        )

    if low.startswith("/buy"):
        item = re.sub(r"^/buy(?:@barsik_chat_bot)?\s*", "", low).strip()
        if item in ("корм", "вискас", "1"):
            if p["coins"] < 50:
                save_db(db)
                return f"😿 {name}, нужно **50 🪙**, а у тебя **{p['coins']} 🪙**."
            p["coins"] -= 50
            grow = random.randint(6, 14)
            p["tail"] += grow
            save_db(db)
            return f"🍖 {name} слопал Вискас-турбо! Хвост вырос на **+{grow} см** -> теперь **{p['tail']} см**! Остаток: {p['coins']} 🪙"
        if item in ("когти", "сила", "2"):
            price = p["claws"] * 60
            if p["coins"] < price:
                save_db(db)
                return f"😿 {name}, на заточку нужно **{price} 🪙**, а у тебя **{p['coins']} 🪙**."
            p["coins"] -= price
            p["claws"] += 1
            save_db(db)
            return f"🗡 {name} наточил когти до **ур. {p['claws']}**! Остаток: {p['coins']} 🪙"
        save_db(db)
        return "Напиши `/buy корм` или `/buy когти` (весь список в `/shop`) 🐾"

    if low.startswith("/bet"):
        arg = re.sub(r"^/bet(?:@barsik_chat_bot)?\s*", "", low).strip()
        if not arg.isdigit() or int(arg) <= 0:
            save_db(db)
            return "Укажи ставку, например: `/bet 30` 🎲"
        bet = int(arg)
        if p["coins"] < bet:
            save_db(db)
            return f"😿 {name}, у тебя столько нет! Баланс: **{p['coins']} 🪙**."
        r = random.random()
        if r < 0.44:
            p["coins"] += bet
            res = f"🎰 Выпало **x2**! {name} выиграл **+{bet} 🪙**! Баланс: **{p['coins']} 🪙**"
        elif r < 0.50:
            win = bet * 3
            p["coins"] += win
            res = f"💎 ДЖЕКПОТ **x4**! {name} сорвал куш **+{win} 🪙**! Баланс: **{p['coins']} 🪙**"
        else:
            p["coins"] -= bet
            res = f"📉 Мимо! {name} проиграл **-{bet} 🪙**. Осталось: **{p['coins']} 🪙**"
        save_db(db)
        return res

    if low.startswith("/top") or low in ("топ", "топ котов", "топ хвостов", "лидеры"):
        users = list(db["users"].values())
        if not users:
            return "Пока никто не замерил хвост! Напиши `/tail` 🐾"
        by_tail = sorted(users, key=lambda x: x.get("tail", 0), reverse=True)[:10]
        lines = [
            f"{i}. **{u['name']}** — хвост **{u.get('tail', 10)} см** | ⚔️ {u.get('wins', 0)} побед | **{u.get('coins', 0)} 🪙**"
            for i, u in enumerate(by_tail, 1)
        ]
        return "🏆 **ТОП КОТОВ ПО ДЛИНЕ ХВОСТА И БИТВАМ:**\n\n" + "\n".join(lines)

    return None

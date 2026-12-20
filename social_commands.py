import re, time, random
import db_sync, mod_commands

REP_COOLDOWNS = {}
MARRY_PROPOSALS = {}
DUEL_COOLDOWNS = {}

def display_name(m):
    nick = m.get("custom_nick", "").strip()
    return f"{nick} ({m['first_name']})" if nick else m["first_name"]

def handle_social(chat_id, sender, text, low, reply_to):
    uid = sender["id"]
    me = db_sync.get_member(chat_id, uid, sender.get("first_name") or "Участник", sender.get("username") or "")
    now = time.time()

    # 1. Кастомные ники в чате (+ник / сменить ник / -ник)
    if low.startswith("+ник ") or low.startswith("сменить ник ") or low.startswith("/nick "):
        nick = re.sub(r"^(?:\+ник|сменить ник|/nick)\s+", "", text, flags=re.IGNORECASE).strip()[:28]
        if not nick:
            return "Укажи ник после команды: `+ник Кот`"
        me["custom_nick"] = nick
        db_sync.save_member(me)
        return f"✅ Твой новый ник в чате: **{nick}**"

    if low in ("-ник", "удалить ник", "/delnick"):
        me["custom_nick"] = ""
        db_sync.save_member(me)
        return "✅ Кастомный ник в чате удалён."

    # 2. Репутация (+ / - / спасибо реплаем)
    if reply_to and low in ("+", "++", "спасибо", "спс", "благодарю", "реп+", "-", "--", "реп-"):
        rf = reply_to.get("from") or {}
        tid = rf.get("id")
        if not tid or rf.get("is_bot") or str(tid) == str(uid):
            return None
        ck = f"{chat_id}:{uid}:{tid}"
        if now < REP_COOLDOWNS.get(ck, 0):
            return f"⏳ {me['first_name']}, менять репутацию одному участнику можно раз в минуту."
        REP_COOLDOWNS[ck] = now + 60
        target = db_sync.get_member(chat_id, tid, rf.get("first_name") or "Участник", rf.get("username") or "")
        if low in ("+", "++", "спасибо", "спс", "благодарю", "реп+"):
            target["rep"] = target.get("rep", 0) + 1
            db_sync.save_member(target)
            return f"❤️ **{display_name(me)}** повысил репутацию **{display_name(target)}**! Теперь: **{target['rep']}** ✨"
        else:
            target["rep"] = target.get("rep", 0) - 1
            db_sync.save_member(target)
            return f"💔 **{display_name(me)}** понизил репутацию **{display_name(target)}**! Теперь: **{target['rep']}**"

    # 3. Браки (брак / да / нет / развод / браки)
    if low in ("брак", "/marry") or low.startswith("брак "):
        if me.get("partner_id"):
            return f"💍 {me['first_name']}, ты уже в браке с **{me.get('partner_name')}**! Сначала напиши `развод`."
        arg = re.sub(r"^(?:брак|/marry)\s*", "", low).strip()
        target = mod_commands.resolve_target(chat_id, arg, reply_to)
        if not target or str(target["user_id"]) == str(uid):
            return "Ответь командой `брак` на сообщение того, кому делаешь предложение 💍"
        if target.get("partner_id"):
            return f"💔 **{target['first_name']}** уже состоит в браке с **{target.get('partner_name')}**."
        pkey = f"{chat_id}:{target['user_id']}"
        MARRY_PROPOSALS[pkey] = {"from_id": uid, "from_name": me["first_name"], "exp": now + 300}
        return f"💍 **{me['first_name']}** делает предложение руки и сердца **{target['first_name']}**!\nЧтобы согласиться, ответь: `да` (отказать: `нет`)"

    if low in ("да", "согласен", "согласна", "/accept"):
        pkey = f"{chat_id}:{uid}"
        prop = MARRY_PROPOSALS.get(pkey)
        if not prop or now > prop["exp"]:
            return None
        del MARRY_PROPOSALS[pkey]
        partner = db_sync.get_member(chat_id, prop["from_id"], prop["from_name"])
        me["partner_id"] = partner["user_id"]; me["partner_name"] = partner["first_name"]
        partner["partner_id"] = me["user_id"]; partner["partner_name"] = me["first_name"]
        db_sync.save_member(me); db_sync.save_member(partner)
        return f"🎉 Совет да любовь! **{partner['first_name']}** и **{me['first_name']}** теперь официально в браке! 🥂💖"

    if low in ("нет", "отказ", "/decline"):
        pkey = f"{chat_id}:{uid}"
        if pkey in MARRY_PROPOSALS:
            prop = MARRY_PROPOSALS.pop(pkey)
            return f"💔 **{me['first_name']}** отклонил(а) предложение от **{prop['from_name']}**."
        return None

    if low in ("развод", "/divorce"):
        if not me.get("partner_id"):
            return f"🐾 {me['first_name']}, ты и так не в браке."
        old_name = me.get("partner_name") or "партнёром"
        partner = db_sync.get_member(chat_id, me["partner_id"], old_name)
        me["partner_id"] = None; me["partner_name"] = ""
        partner["partner_id"] = None; partner["partner_name"] = ""
        db_sync.save_member(me); db_sync.save_member(partner)
        return f"💔 Брак между **{me['first_name']}** и **{old_name}** расторгнут."

    if low in ("браки", "топ браков", "пары", "/marriages"):
        members = db_sync.list_chat_members(chat_id)
        seen, pairs = set(), []
        for m in members:
            pid = m.get("partner_id")
            if pid and m["user_id"] not in seen and pid not in seen:
                seen.add(m["user_id"]); seen.add(pid)
                pairs.append(f"💍 **{m['first_name']}** + **{m.get('partner_name', 'Партнёр')}**")
        return "💞 **Браки этого чата:**\n\n" + ("\n".join(pairs) if pairs else "В этом чате пока нет ни одного брака 💔")

    # 4. Дуэль между участниками (реплаем, по @username/имени или просто "дуэль" со случайным соперником)
    if low in ("дуэль", "/duel") or low.startswith("дуэль "):
        dk = f"{chat_id}:{uid}"
        if now < DUEL_COOLDOWNS.get(dk, 0):
            return f"🔫 {me['first_name']}, перезаряди револьвер! Подожди {int(DUEL_COOLDOWNS[dk] - now)} сек."
        arg = re.sub(r"^(?:дуэль|/duel)\s*", "", low).strip()
        target = mod_commands.resolve_target(chat_id, arg, reply_to)
        if not target or str(target["user_id"]) == str(uid):
            others = [m for m in db_sync.list_chat_members(chat_id) if str(m.get("user_id")) != str(uid)]
            if others:
                target = random.choice(others)
        if not target:
            return "🔫 В чате пока нет других записанных участников для дуэли! Пусть кто-нибудь напишет сообщение в чат."
        DUEL_COOLDOWNS[dk] = now + 60
        if random.random() < 0.5:
            win, lose = me, target
        else:
            win, lose = target, me
        win["rep"] = win.get("rep", 0) + 1
        win["iris"] = win.get("iris", 0) + 15
        lose["rep"] = lose.get("rep", 0) - 1
        db_sync.save_member(win)
        db_sync.save_member(lose)
        return (
            f"🔫 Дуэль! {me['first_name']} VS {target['first_name']}\n"
            f"💥 Выстрел! Победил {win['first_name']} (+1 ❤️ и +15 ирисок 🍬)!\n"
            f"💀 Проигравший {lose['first_name']} теряет -1 ❤️."
        )

    # Казино на ириски: казино [ставка] / рулетка [ставка]
    if low.startswith(("казино", "рулетка", "/casino")):
        m_bet = re.search(r"\b(\d+)\b", low)
        bet = int(m_bet.group(1)) if m_bet else 10
        if bet <= 0:
            return "Укажи ставку больше 0: казино 20 🎰"
        if me.get("iris", 0) < bet:
            return f"🍬 Не хватает ирисок! В мешке: {me.get('iris', 0)} 🍬 (собери урожай командой ферма)."
        r = random.random()
        if r < 0.45:
            me["iris"] += bet
            res = f"🎰 Выпало x2! {me['first_name']} выиграл +{bet} 🍬! В мешке: {me['iris']} 🍬"
        elif r < 0.52:
            win_amt = bet * 2
            me["iris"] += win_amt
            res = f"💎 ДЖЕКПОТ x3! {me['first_name']} сорвал куш +{win_amt} 🍬! В мешке: {me['iris']} 🍬"
        else:
            me["iris"] -= bet
            res = f"📉 Мимо! {me['first_name']} проиграл -{bet} 🍬. Осталось: {me['iris']} 🍬"
        db_sync.save_member(me)
        return res

    # Калькулятор: "ирис 2+2" / "посчитай 15*4"
    m_calc = re.match(r"^(?:ирис\s+|посчитай\s+|сколько\s+будет\s+)?([\d\s+\-*/().%]+)$", low)
    if m_calc and any(op in m_calc.group(1) for op in ("+", "-", "*", "/", "%")):
        expr = m_calc.group(1).strip()
        if re.fullmatch(r"[0-9+\-*/().%\s]+", expr) and len(expr) <= 40:
            try:
                val = eval(expr, {"__builtins__": None}, {})
                if isinstance(val, float) and val.is_integer():
                    val = int(val)
                return f"🧮 {expr} = {val}"
            except Exception:
                pass

    # 5. Мини-команды для всех: ирис кто ..., выбери, вероятность, шар, кубик, айди
    if (low.startswith(("ирис кто ", "ирис кого ", "ирис кому ", "ирис чей ", "ирис чья ", "кто ", "кого ", "кому ")) and low not in ("кто я", "кто ты", "кто админ") and not low.startswith(("кто ты ", "кто я "))):
        q = re.sub(r"^(?:ирис\s+(?:кто|кого|кому|чей|чья)|кто|кого|кому)\s+", "", text, flags=re.IGNORECASE).strip().rstrip("?")
        members = db_sync.list_chat_members(chat_id)
        if members and q:
            chosen = random.choice(members)
            return f"🔮 Я думаю, что {q} — это {display_name(chosen)}!"

    if low.startswith("выбери "):
        opts = re.split(r"\s+или\s+", text[7:].strip(), flags=re.IGNORECASE)
        if len(opts) >= 2:
            return f"🎲 Я выбираю: **{random.choice(opts).strip()}**"
        return "Напиши два варианта через «или»: `выбери чай или кофе`"

    if low.startswith(("вероятность ", "инфа ")):
        q = text.split(None, 1)[1].strip()
        return f"🔮 Вероятность того, что {q} — **{random.randint(0, 100)}%**"

    if low.startswith("шар "):
        ans = random.choice(["Бесспорно ✅", "Да, определённо 👍", "Скорее всего да 🔮", "Пока не ясно, спроси позже ⏳", "Даже не думай ❌", "Звёзды говорят нет 🌑"])
        return f"🎱 Магический шар: **{ans}**"

    if low in ("кубик", "бросить кубик", "/dice"):
        return f"🎲 {me['first_name']} бросил кубик — выпало: **{random.randint(1, 6)}**"

    if low in ("айди", "мой айди", "id", "/id"):
        target = mod_commands.resolve_target(chat_id, "", reply_to) or me
        return f"🆔 ID пользователя **{target['first_name']}**: `{target['user_id']}`\n🆔 ID этого чата: `{chat_id}`"

    # 6. Профиль (кто я / инфо / кто ты)
    if low in ("кто я", "профиль", "мой профиль", "стата", "моя стата", "/me", "мой брак", "/marriage") or low.startswith(("кто ты", "инфо", "/info")):
        target = me
        if low.startswith(("кто ты", "инфо", "/info")):
            arg = re.sub(r"^(?:кто ты|инфо|/info)\s*", "", low).strip()
            found = mod_commands.resolve_target(chat_id, arg, reply_to)
            if found:
                target = found
        rname = mod_commands.RANK_NAMES.get(target.get("rank", 0), "Участник")
        marry_str = f"💍 В браке с **{target['partner_name']}**" if target.get("partner_id") else "💔 Не в браке"
        clan_str = f"🏰 Клан: {target['clan']}" if target.get("clan") else "🏰 Клан: нет"
        bio_str = f"\n📝 О себе: {target['bio']}" if target.get("bio") else ""
        return (
            f"🪪 Профиль участника — {display_name(target)}\n"
            f"• Должность: {rname} (ранг {target.get('rank', 0)})\n"
            f"• Репутация: {target.get('rep', 0)} ❤️ | Мешок: {target.get('iris', 0)} 🍬\n"
            f"• Сообщений в чате: {target.get('msgs_count', 0)} 💬 | Варны: {target.get('warns', 0)}\n"
            f"• Отношения: {marry_str}\n"
            f"• {clan_str}{bio_str}"
        )

    # 7. Топы чата (топ / топ реп)
    if low in ("топ", "статистика", "актив", "/top", "/stats"):
        members = db_sync.list_chat_members(chat_id)
        if not members:
            return "Статистика пока пуста 📊"
        members.sort(key=lambda x: x.get("msgs_count", 0), reverse=True)
        lines = [f"{i}. **{display_name(m)}** — {m.get('msgs_count', 0)} сообщ. | {m.get('rep', 0)} ❤️" for i, m in enumerate(members[:10], 1)]
        return "📊 **Топ участников по активности:**\n\n" + "\n".join(lines)

    if low in ("топ реп", "репутация", "/toprep"):
        members = db_sync.list_chat_members(chat_id)
        members.sort(key=lambda x: x.get("rep", 0), reverse=True)
        lines = [f"{i}. **{display_name(m)}** — **{m.get('rep', 0)} ❤️**" for i, m in enumerate(members[:10], 1)]
        return "🏆 **Топ участников по репутации:**\n\n" + "\n".join(lines)

    return None

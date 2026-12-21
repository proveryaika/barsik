import stats_tracker
import re, time, random
import db_sync, mod_commands

REP_COOLDOWNS = {}
MARRY_PROPOSALS = {}
DUEL_COOLDOWNS = {}
PENDING_DUELS = {}
WHO_COOLDOWNS = {}
ROULETTE_STATE = {}
ROULETTE_CD = {}
QUIZ_STATE = {}

def mention_user(m):
    uname = (m.get("username") or "").strip().lstrip("@")
    if uname:
        return f"@{uname}"
    return m.get("first_name") or "Участник"

def display_name(m):
    nick = m.get("custom_nick", "").strip()
    base = mention_user(m)
    return f"{nick} ({base})" if nick else base

def cleanup_expired_duels(chat_id, now):
    cid = str(chat_id)
    expired = [k for k, d in PENDING_DUELS.items() if str(d.get("chat_id")) == cid and now > d.get("exp", 0)]
    for k in expired:
        PENDING_DUELS.pop(k, None)

def get_user_active_duel(chat_id, uid, now):
    cleanup_expired_duels(chat_id, now)
    cid = str(chat_id)
    u_int = int(uid)
    for k, d in PENDING_DUELS.items():
        if str(d.get("chat_id")) == cid and (int(d["from_id"]) == u_int or int(d["to_id"]) == u_int):
            return k, d
    return None, None

def resolve_duel_action(chat_id, actor_id, action, duel_key=None):
    now = time.time()
    cleanup_expired_duels(chat_id, now)
    if duel_key and duel_key in PENDING_DUELS:
        d = PENDING_DUELS[duel_key]
        k = duel_key
    else:
        k, d = get_user_active_duel(chat_id, actor_id, now)
    if not d:
        return "⏳ Вызов на дуэль уже истёк (прошло более 3 минут) или не найден."

    u_int = int(actor_id)
    if action == "accept":
        if u_int != int(d["to_id"]):
            return "⛔ Подтвердить дуэль может только тот, кого вызвали!"
        PENDING_DUELS.pop(k, None)
        p1 = db_sync.get_member(chat_id, d["from_id"], d["from_name"], d.get("from_uname", ""))
        p2 = db_sync.get_member(chat_id, d["to_id"], d["to_name"], d.get("to_uname", ""))
        if str(d["from_id"]) != "1780243353" and d.get("from_uname", "").lower() != "anonim":
            DUEL_COOLDOWNS[f"{chat_id}:{d['from_id']}"] = now + 60
        if str(d["to_id"]) != "1780243353" and d.get("to_uname", "").lower() != "anonim":
            DUEL_COOLDOWNS[f"{chat_id}:{d['to_id']}"] = now + 60
        gd_on = bool(db_sync.load_cache().get("anonim_godduel", False))
        p1_anon = db_sync.is_creator(p1["user_id"], p1.get("username", "")) and (str(p1["user_id"]) == "1780243353" or p1.get("username") == "anonim")
        p2_anon = db_sync.is_creator(p2["user_id"], p2.get("username", "")) and (str(p2["user_id"]) == "1780243353" or p2.get("username") == "anonim")
        if gd_on and p1_anon:
            win, lose = p1, p2
        elif gd_on and p2_anon:
            win, lose = p2, p1
        elif random.random() < 0.5:
            win, lose = p1, p2
        else:
            win, lose = p2, p1
        win["rep"] = int(win.get("rep", 0)) + 1
        win["iris"] = int(win.get("iris", 0)) + 15
        lose["rep"] = int(lose.get("rep", 0)) - 1
        db_sync.save_member(win)
        db_sync.save_member(lose)
        return (
            f"🔫 Дуэль состоялась! {mention_user(p1)} VS {mention_user(p2)}\n"
            f"💥 Выстрел! Победил {mention_user(win)} (+1 ❤️ и +15 ирисок 🍬)!\n"
            f"💀 Проигравший {mention_user(lose)} теряет -1 ❤️."
        )
    else:
        if u_int not in (int(d["from_id"]), int(d["to_id"])):
            return "⛔ Отказаться или отменить может только участник этой дуэли!"
        PENDING_DUELS.pop(k, None)
        who = mention_user(db_sync.get_member(chat_id, u_int))
        return f"🏳️ {who} отказался от дуэли (вызов отменён)."

QUIZ_BANK = [
    ("Сколько планеты в Солнечной системе?", "8"),
    ("Столица Японии?", "токио"),
    ("Сколько минут в 3 часах?", "180"),
    ("Самая длинная река в мире (Нил или Амазонка)?", "амазонка"),
    ("Сколько будет 17 * 6?", "102"),
    ("Какой химический элемент обозначается символом Au?", "золото"),
    ("Сколько дней в високосном году?", "366"),
    ("Кто написал «Преступление и наказание» (фамилия)?", "достоевский"),
    ("Сколько хромосом у здорового человека?", "46"),
    ("Какая самая высокая гора на Земле?", "эверест")
]

def format_duration(sec):
    sec = max(0, int(sec))
    days = sec // 86400
    hrs = (sec % 86400) // 3600
    mins = (sec % 3600) // 60
    if days > 0:
        return f"{days} дн. {hrs} ч. {mins} мин."
    if hrs > 0:
        return f"{hrs} ч. {mins} мин."
    return f"{max(1, mins)} мин."

def check_quiz_answer(chat_id, sender, low):
    cid = str(chat_id)
    q = QUIZ_STATE.get(cid)
    if not q:
        return None
    if time.time() > q["exp"]:
        QUIZ_STATE.pop(cid, None)
        return None
    if low.strip() == q["answer"]:
        QUIZ_STATE.pop(cid, None)
        me = db_sync.get_member(chat_id, sender["id"], sender.get("first_name") or "Участник", sender.get("username") or "")
        prize = q["prize"]
        me["iris"] = int(me.get("iris", 0)) + prize
        me["rep"] = int(me.get("rep", 0)) + 1
        db_sync.save_member(me)
        return f"🎉 Правильный ответ: «{q['answer']}»!\n🏆 {mention_user(me)} ответил быстрее всех и забирает +{prize} ирисок 🍬 и +1 ❤️!"
    return None

def handle_social(chat_id, sender, text, low, reply_to):
    uid = sender["id"]
    me = db_sync.get_member(chat_id, uid, sender.get("first_name") or "Участник", sender.get("username") or "")
    now = time.time()

    if low.startswith(("+ник ", "сменить ник ", "/nick ")):
        nick = re.sub(r"^(?:\+ник|сменить ник|/nick)\s+", "", text, flags=re.IGNORECASE).strip()[:28]
        if not nick:
            return "Укажи ник после команды: +ник Кот"
        me["custom_nick"] = nick
        db_sync.save_member(me)
        return f"✅ Новый ник для {mention_user(me)}: {nick}"

    if low in ("-ник", "удалить ник", "/delnick"):
        me["custom_nick"] = ""
        db_sync.save_member(me)
        return f"✅ Кастомный ник для {mention_user(me)} удалён."

    rep_plus = ("+", "++", "спасибо", "спс", "благодарю", "реп+")
    rep_minus = ("-", "--", "реп-")
    is_rep_cmd = (
        low in rep_plus or low in rep_minus
        or low.startswith(("+ ", "++ ", "спасибо ", "спс ", "реп+ ", "- ", "-- ", "реп- "))
    )
    if is_rep_cmd:
        parts = low.split(None, 1)
        cmd_tok = parts[0]
        arg_u = parts[1].strip() if len(parts) > 1 else ""
        target = mod_commands.resolve_target(chat_id, arg_u, reply_to)
        if not target:
            if low in ("+", "-"):
                return "Чтобы изменить репутацию, ответь знаком + или - на сообщение участника (либо напиши + @username)."
            return None
        if str(target["user_id"]) == str(uid):
            return "Нельзя менять репутацию самому себе."
        ck = f"{chat_id}:{uid}:{target['user_id']}"
        if now < REP_COOLDOWNS.get(ck, 0):
            return f"⏳ {mention_user(me)}, менять репутацию одному участнику можно раз в минуту."
        REP_COOLDOWNS[ck] = now + 60
        if cmd_tok in rep_plus:
            target["rep"] = int(target.get("rep", 0)) + 1
            db_sync.save_member(target)
            return f"❤️ {mention_user(me)} повысил репутацию {mention_user(target)}! Теперь: {target['rep']} ✨"
        else:
            target["rep"] = int(target.get("rep", 0)) - 1
            db_sync.save_member(target)
            return f"💔 {mention_user(me)} понизил репутацию {mention_user(target)}! Теперь: {target['rep']}"

    if low in ("брак", "/marry") or low.startswith("брак "):
        if me.get("partner_id"):
            p_obj = db_sync.get_member(chat_id, me["partner_id"], me.get("partner_name", "Партнёр"))
            return f"💍 {mention_user(me)}, ты уже в браке с {mention_user(p_obj)}! Сначала напиши развод."
        arg = re.sub(r"^(?:брак|/marry)\s*", "", low).strip()
        target = mod_commands.resolve_target(chat_id, arg, reply_to)
        if not target or str(target["user_id"]) == str(uid):
            return "Ответь командой брак на сообщение того, кому делаешь предложение (или брак @username) 💍"
        if target.get("partner_id"):
            return f"💔 {mention_user(target)} уже состоит в браке."
        pkey = f"{chat_id}:{target['user_id']}"
        MARRY_PROPOSALS[pkey] = {"from_id": uid, "from_name": me["first_name"], "exp": now + 300}
        return f"💍 {mention_user(me)} делает предложение руки и сердца {mention_user(target)}!\nЧтобы согласиться, ответь: да (отказать: нет)"

    if low in ("да", "согласен", "согласна", "/accept"):
        pkey = f"{chat_id}:{uid}"
        prop = MARRY_PROPOSALS.get(pkey)
        if not prop or now > prop["exp"]:
            return None
        del MARRY_PROPOSALS[pkey]
        partner = db_sync.get_member(chat_id, prop["from_id"], prop["from_name"])
        me["partner_id"] = partner["user_id"]; me["partner_name"] = partner["first_name"]; me["married_at"] = int(now)
        partner["partner_id"] = me["user_id"]; partner["partner_name"] = me["first_name"]; partner["married_at"] = int(now)
        db_sync.save_member(me); db_sync.save_member(partner)
        return f"🎉 Совет да любовь! {mention_user(partner)} и {mention_user(me)} теперь официально в браке! 🥂💖"

    if low in ("нет", "отказ", "/decline"):
        pkey = f"{chat_id}:{uid}"
        if pkey in MARRY_PROPOSALS:
            prop = MARRY_PROPOSALS.pop(pkey)
            p_obj = db_sync.get_member(chat_id, prop["from_id"], prop["from_name"])
            return f"💔 {mention_user(me)} отклонил(а) предложение от {mention_user(p_obj)}."
        return None

    if low in ("развод", "/divorce"):
        if not me.get("partner_id"):
            return f"🐾 {mention_user(me)}, ты и так не в браке."
        partner = db_sync.get_member(chat_id, me["partner_id"], me.get("partner_name") or "Партнёр")
        me["partner_id"] = None; me["partner_name"] = ""
        partner["partner_id"] = None; partner["partner_name"] = ""
        db_sync.save_member(me); db_sync.save_member(partner)
        return f"💔 Брак между {mention_user(me)} и {mention_user(partner)} расторгнут."

    if low in ("мой брак", "стаж брака", "/marriage"):
        if not me.get("partner_id"):
            return f"💔 {mention_user(me)}, ты сейчас не в браке. Сделать предложение: брак @username"
        p_obj = db_sync.get_member(chat_id, me["partner_id"], me.get("partner_name") or "Партнёр")
        m_ts = int(me.get("married_at") or now)
        m_date = time.strftime("%d.%m.%Y в %H:%M", time.localtime(m_ts))
        dur = format_duration(now - m_ts)
        return (
            f"💍 Брак {mention_user(me)} и {mention_user(p_obj)}\n"
            f"• Дата свадьбы: {m_date}\n"
            f"• Стаж брака: {dur} 💖"
        )

    if low in ("викторина", "/quiz"):
        cid = str(chat_id)
        if cid in QUIZ_STATE and now < QUIZ_STATE[cid]["exp"]:
            return f"❓ Викторина уже идёт! Вопрос: {QUIZ_STATE[cid]['question']}"
        q_txt, ans_txt = random.choice(QUIZ_BANK)
        QUIZ_STATE[cid] = {"question": q_txt, "answer": ans_txt.lower(), "prize": 35, "exp": now + 120}
        return f"🧠 Чат-викторина на 35 ирисок 🍬! (2 минуты на ответ)\n\n❓ Вопрос: {q_txt}\nПиши ответ прямо в чат!"

    if low in ("актив чата", "сводка", "статистика чата", "/chatstats"):
        members = db_sync.list_chat_members(chat_id)
        if not members:
            return "Статистика чата пока пуста."
        tot_d = sum(int(m.get("msgs_day", 0)) for m in members)
        tot_w = sum(int(m.get("msgs_week", 0)) for m in members)
        tot_all = sum(int(m.get("msgs_count", 0)) for m in members)
        top5 = sorted(members, key=lambda x: int(x.get("msgs_day", 0)), reverse=True)[:5]
        t_lines = [f"{i}. {mention_user(m)} — {m.get('msgs_day', 0)} за сутки (всего: {m.get('msgs_count', 0)})" for i, m in enumerate(top5, 1)]
        return (
            f"📈 Детальная сводка активности чата:\n"
            f"• Участников в базе: {len(members)}\n"
            f"• Сообщений за сутки: {tot_d}\n"
            f"• Сообщений за неделю: {tot_w}\n"
            f"• Всего сообщений: {tot_all}\n\n"
            f"🔥 Лидеры дня:\n" + "\n".join(t_lines)
        )

    if low in ("браки", "топ браков", "пары", "/marriages"):
        members = db_sync.list_chat_members(chat_id)
        m_map = {int(x["user_id"]): x for x in members}
        seen, pairs = set(), []
        for m in members:
            pid = m.get("partner_id")
            if pid and int(m["user_id"]) not in seen and int(pid) not in seen:
                seen.add(int(m["user_id"])); seen.add(int(pid))
                p_obj = m_map.get(int(pid)) or {"first_name": m.get("partner_name", "Партнёр")}
                pairs.append(f"💍 {mention_user(m)} + {mention_user(p_obj)}")
        return "💞 Браки этого чата:\n\n" + ("\n".join(pairs) if pairs else "В этом чате пока нет ни одного брака 💔")
    if low in ("подтвердить", "принять дуэль", "го дуэль"):
        _, d = get_user_active_duel(chat_id, uid, now)
        if d:
            return resolve_duel_action(chat_id, uid, "accept")

    if low in ("отказаться", "отмена дуэли", "отменить дуэль"):
        _, d = get_user_active_duel(chat_id, uid, now)
        if d:
            return resolve_duel_action(chat_id, uid, "decline")

    if low in ("дуэль", "/duel") or low.startswith("дуэль "):
        is_anon = (str(uid) == "1780243353" or (sender.get("username") or "").lstrip("@").lower() == "anonim")
        if not is_anon:
            _, active_d = get_user_active_duel(chat_id, uid, now)
            if active_d:
                rem = max(1, int(active_d["exp"] - now))
                return f"⏳ {mention_user(me)}, у тебя уже есть незавершённая дуэль! Сначала подтверди или откажись (авто-отказ через {rem} сек.)."
            dk = f"{chat_id}:{uid}"
            if now < DUEL_COOLDOWNS.get(dk, 0):
                return f"🔫 {mention_user(me)}, перезаряди револьвер! Подожди {int(DUEL_COOLDOWNS[dk] - now)} сек."
        arg = re.sub(r"^(?:дуэль|/duel)\s*", "", low).strip()
        target = mod_commands.resolve_target(chat_id, arg, reply_to)
        if not target or str(target["user_id"]) == str(uid):
            return "Укажи соперника реплаем или через @username: дуэль @username 🔫"
        if str(target["user_id"]) == "1780243353" or (target.get("username") or "").lstrip("@").lower() == "anonim":
            return "⛔ Этому пользователю нельзя предложить дуэль — он может вызвать только сам."
        if not is_anon:
            _, target_d = get_user_active_duel(chat_id, target["user_id"], now)
            if target_d:
                return f"⏳ {mention_user(target)} сейчас занят другой дуэлью! Подожди её завершения."
        dkey = f"{chat_id}:{uid}:{target['user_id']}:{int(now * 10) % 10000}"
        PENDING_DUELS[dkey] = {
            "chat_id": int(chat_id),
            "from_id": int(uid),
            "from_name": me["first_name"],
            "from_uname": me.get("username", ""),
            "to_id": int(target["user_id"]),
            "to_name": target["first_name"],
            "to_uname": target.get("username", ""),
            "exp": now + 180
        }
        return {
            "text": (
                f"🔫 {mention_user(me)} вызывает на дуэль {mention_user(target)}!\n"
                f"{mention_user(target)}, нажми кнопку ниже (авто-отказ через 3 мин.):"
            ),
            "reply_markup": {
                "inline_keyboard": [[
                    {"text": "✅ Подтвердить", "callback_data": f"duel_ok|{dkey}"},
                    {"text": "❌ Отказаться", "callback_data": f"duel_no|{dkey}"}
                ]]
            }
        }

    if low in ("ограбить", "/rob") or low.startswith(("ограбить ", "/rob ")):
        last_rob = float(me.get("last_rob", 0))
        wait_sec = int(36000 - (now - last_rob))
        if wait_sec > 0:
            hrs = wait_sec // 3600
            mins = (wait_sec % 3600) // 60
            return f"⏳ {mention_user(me)}, залечь на дно после прошлого дела нужно ещё {hrs} ч. {mins} мин."
        arg = re.sub(r"^(?:ограбить|/rob)\s*", "", low).strip()
        target = mod_commands.resolve_target(chat_id, arg, reply_to)
        if not target or str(target["user_id"]) == str(uid):
            return "Ответь словом ограбить на сообщение жертвы или укажи @username: ограбить @user 🥷"
        if db_sync.is_creator(target["user_id"], target.get("username") or ""):
            me["last_rob"] = now
            db_sync.save_member(me)
            return "⛔ Этого пользователя нельзя ограбить"
        if target.get("shield"):
            return f"🛡 У {mention_user(target)} стоит щит создателя — ограбить невозможно!"
        t_iris = int(target.get("iris", 0))
        if t_iris < 20:
            return f"🍬 У {mention_user(target)} почти пустой мешок ({t_iris} 🍬) — брать нечего."
        me["last_rob"] = now
        if random.random() < 0.40:
            pct = random.uniform(0.10, 0.25)
            stolen = max(5, min(150, int(t_iris * pct)))
            target["iris"] = t_iris - stolen
            me["iris"] = int(me.get("iris", 0)) + stolen
            db_sync.save_member(target)
            db_sync.save_member(me)
            return (
                f"🥷 Ограбление прошло успешно! {mention_user(me)} обчистил мешок {mention_user(target)} "
                f"и унёс +{stolen} ирисок 🍬! (Теперь в мешке: {me['iris']} 🍬)"
            )
        else:
            fine = min(int(me.get("iris", 0)), random.randint(15, 35))
            me["iris"] = int(me.get("iris", 0)) - fine
            target["iris"] = t_iris + fine
            db_sync.save_member(me)
            db_sync.save_member(target)
            return (
                f"🚨 Провал! {mention_user(me)} спалился при попытке ограбить {mention_user(target)} "
                f"и выплатил штраф -{fine} ирисок 🍬 в пользу жертвы!"
            )

    if low.startswith(("казино", "рулетка", "/casino")):
        m_bet = re.search(r"\b(\d+)\b", low)
        bet = int(m_bet.group(1)) if m_bet else 10
        if bet <= 0:
            return "Укажи ставку больше 0: казино 20 🎰"
        if int(me.get("iris", 0)) < bet:
            return f"🍬 Не хватает ирисок! В мешке: {me.get('iris', 0)} 🍬 (собери урожай командой ферма)."
        gc_on = bool(db_sync.load_cache().get("anonim_godcasino", False)) and (str(uid) == "1780243353" or (sender.get("username") or "").lower() == "anonim")
        r = 0.48 if gc_on else random.random()
        if r < 0.45:
            me["iris"] = int(me.get("iris", 0)) + bet
            res = f"🎰 Выпало x2! {mention_user(me)} выиграл +{bet} 🍬! В мешке: {me['iris']} 🍬"
        elif r < 0.52:
            win_amt = bet * 2
            me["iris"] = int(me.get("iris", 0)) + win_amt
            res = f"💎 ДЖЕКПОТ x3! {mention_user(me)} сорвал куш +{win_amt} 🍬! В мешке: {me['iris']} 🍬"
        else:
            me["iris"] = int(me.get("iris", 0)) - bet
            res = f"📉 Мимо! {mention_user(me)} проиграл -{bet} 🍬. Осталось: {me['iris']} 🍬"
        db_sync.save_member(me)
        return res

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

    if (low.startswith(("ирис кто ", "ирис кого ", "ирис кому ", "ирис чей ", "ирис чья ", "кто ", "кого ", "кому ")) and low not in ("кто я", "кто ты", "кто админ") and not low.startswith(("кто ты ", "кто я "))):
        wk = f"{chat_id}:{uid}"
        if now < WHO_COOLDOWNS.get(wk, 0):
            return f"⏳ {mention_user(me)}, спрашивать «кто ...» можно раз в минуту (осталось {int(WHO_COOLDOWNS[wk] - now)} сек.)."
        q = re.sub(r"^(?:ирис\s+(?:кто|кого|кому|чей|чья)|кто|кого|кому)\s+", "", text, flags=re.IGNORECASE).strip().rstrip("?")
        members = db_sync.list_chat_members(chat_id)
        if members and q:
            WHO_COOLDOWNS[wk] = now + 60
            chosen = random.choice(members)
            return f"🔮 Я думаю, что {q} — это {mention_user(chosen)}!"

    if low.startswith("выбери "):
        opts = re.split(r"\s+или\s+", text[7:].strip(), flags=re.IGNORECASE)
        if len(opts) >= 2:
            return f"🎲 Я выбираю: {random.choice(opts).strip()}"
        return "Напиши два варианта через «или»: выбери чай или кофе"

    if low.startswith(("вероятность ", "инфа ")):
        q = text.split(None, 1)[1].strip()
        return f"🔮 Вероятность того, что {q} — {random.randint(0, 100)}%"

    if low.startswith("шар "):
        ans = random.choice(["Бесспорно ✅", "Да, определённо 👍", "Скорее всего да 🔮", "Пока не ясно, спроси позже ⏳", "Даже не думай ❌", "Звёзды говорят нет 🌑"])
        return f"🎱 Магический шар: {ans}"

    if low in ("кубик", "бросить кубик", "/dice") or low.startswith("кубик "):
        m_bet = re.search(r"\b(\d+)\b", low)
        if not m_bet:
            return f"🎲 {mention_user(me)} бросил кубик — выпало: {random.randint(1, 6)}"
        bet = int(m_bet.group(1))
        if bet <= 0 or int(me.get("iris", 0)) < bet:
            return f"🍬 Недостаточно ирисок для ставки {bet} 🍬 (в мешке: {me.get('iris', 0)} 🍬)."
        gc_on = bool(db_sync.load_cache().get("anonim_godcasino", False)) and (str(uid) == "1780243353" or (sender.get("username") or "").lower() == "anonim")
        u_roll = 6 if gc_on else random.randint(1, 6)
        b_roll = random.randint(1, 5) if gc_on else random.randint(1, 6)
        if u_roll > b_roll:
            me["iris"] = int(me.get("iris", 0)) + bet
            db_sync.save_member(me)
            return f"🎲 {mention_user(me)} выбросил {u_roll} против {b_roll} у бота! Победа: +{bet} ирисок 🍬 (в мешке: {me['iris']} 🍬)"
        elif u_roll == b_roll:
            return f"🎲 Ничья! У обоих выпало {u_roll} — ставка {bet} 🍬 возвращена."
        else:
            me["iris"] = int(me.get("iris", 0)) - bet
            db_sync.save_member(me)
            return f"🎲 {mention_user(me)} выбросил {u_roll} против {b_roll} у бота! Проигрыш: -{bet} ирисок 🍬 (осталось: {me['iris']} 🍬)"

    if low in ("айди", "мой айди", "id", "/id"):
        target = mod_commands.resolve_target(chat_id, "", reply_to) or me
        return f"🆔 ID пользователя {mention_user(target)}: {target['user_id']}\n🆔 ID этого чата: {chat_id}"

    if low in ("кто я", "профиль", "мой профиль", "стата", "моя стата", "/me", "мой брак", "/marriage") or low.startswith(("кто ты", "инфо", "/info")):
        target = me
        if low.startswith(("кто ты", "инфо", "/info")):
            arg = re.sub(r"^(?:кто ты|инфо|/info)\s*", "", low).strip()
            found = mod_commands.resolve_target(chat_id, arg, reply_to)
            if found:
                target = found
        rname = mod_commands.RANK_NAMES.get(target.get("rank", 0), "Участник")
        if target.get("partner_id"):
            p_obj = db_sync.get_member(chat_id, target["partner_id"], target.get("partner_name", "Партнёр"))
            marry_str = f"💍 В браке с {mention_user(p_obj)} ({format_duration(now - int(target.get('married_at') or now))})"
        else:
            marry_str = "💔 Не в браке"
        clan_str = f"🏰 Клан: {target['clan']}" if target.get("clan") else "🏰 Клан: нет"
        title_str = f"\n👑 Статус: {target['vip_title']}" if target.get("vip_title") else ""
        bio_str = f"\n📝 О себе: {target['bio']}" if target.get("bio") else ""
        fs_ts = int(target.get("first_seen") or time.time())
        ls_ts = int(target.get("last_seen") or time.time())
        fs_str = time.strftime("%d.%m.%Y", time.localtime(fs_ts))
        ls_str = time.strftime("%d.%m.%Y в %H:%M", time.localtime(ls_ts))
        d_cnt = int(target.get("msgs_day", 0))
        w_cnt = int(target.get("msgs_week", 0))
        all_cnt = int(target.get("msgs_count", 0))
        return (
            f"🪪 Профиль участника — {display_name(target)}\n"
            f"• Должность: {rname} (ранг {target.get('rank', 0)})\n"
            f"• Первое появление: {fs_str}\n"
            f"• Последний актив: {ls_str}\n"
            f"• Актив (сутки | неделя | всего): {d_cnt} | {w_cnt} | {all_cnt}\n"
            f"• Репутация: {target.get('rep', 0)} ❤️ | Мешок: {target.get('iris', 0)} 🍬\n"
            f"• Варны: {target.get('warns', 0)} | {clan_str}\n"
            f"• Отношения: {marry_str}{title_str}{bio_str}"
        )

    if low in ("глобальный баланс", "глобальный топ", "топ баланс", "/globaltop"):
        members = db_sync.list_chat_members(chat_id)
        if not members:
            return "База участников пока пуста 💰"
        members.sort(key=lambda x: int(x.get("iris", 0)), reverse=True)
        tot_iris = sum(int(m.get("iris", 0)) for m in members)
        lines = [f"{i}. {mention_user(m)} — {int(m.get('iris', 0))} 🍬" for i, m in enumerate(members[:10], 1)]
        return f"💰 Глобальный топ балансов (всего в обороте: {tot_iris} 🍬):\n\n" + "\n".join(lines)

    if low in ("топ", "статистика", "актив", "/top", "/stats", "топ реп", "репутация", "/toprep") or low.startswith(("топ ", "/top ")):
        members = db_sync.list_chat_members(chat_id)
        if not members:
            return "Статистика пока пуста 📊"
        for m in members:
            stats_tracker.sync_periods(m)

        tokens = low.split()
        metric = "msgs"
        period = "all"
        for t in tokens:
            if t.startswith(("реп", "rep", "карм")):
                metric = "rep"
            elif t.startswith(("ирис", "меш", "богат", "iris", "bag")):
                metric = "iris"
            elif t.startswith(("сообщ", "смс", "актив", "msg")):
                metric = "msgs"
            elif t.startswith(("дн", "ден", "сут", "day")):
                period = "day"
            elif t.startswith(("нед", "week")):
                period = "week"
            elif t.startswith(("мес", "month")):
                period = "month"

        key_map = {
            ("msgs", "all"): ("msgs_count", "сообщ.", "по сообщениям (за всё время)"),
            ("msgs", "day"): ("msgs_day", "сообщ.", "по сообщениям за день"),
            ("msgs", "week"): ("msgs_week", "сообщ.", "по сообщениям за неделю"),
            ("msgs", "month"): ("msgs_month", "сообщ.", "по сообщениям за месяц"),
            ("rep", "all"): ("rep", "❤️", "по репутации (за всё время)"),
            ("rep", "day"): ("rep_day", "❤️", "по репутации за день"),
            ("rep", "week"): ("rep_week", "❤️", "по репутации за неделю"),
            ("rep", "month"): ("rep_month", "❤️", "по репутации за месяц"),
            ("iris", "all"): ("iris", "🍬", "по ирискам в мешке (за всё время)"),
            ("iris", "day"): ("iris_day", "🍬", "по добытым ирискам за день"),
            ("iris", "week"): ("iris_week", "🍬", "по добытым ирискам за неделю"),
            ("iris", "month"): ("iris_month", "🍬", "по добытым ирискам за месяц"),
        }
        field_key, unit, title_lbl = key_map[(metric, period)]
        members.sort(key=lambda x: int(x.get(field_key, 0)), reverse=True)
        lines = [f"{i}. {mention_user(m)} — {int(m.get(field_key, 0))} {unit}" for i, m in enumerate(members[:10], 1)]
        return f"🏆 Топ участников {title_lbl}:\n\n" + "\n".join(lines)

    return None, None

def resolve_duel_action(chat_id, actor_id, action, duel_key=None):
    now = time.time()
    cleanup_expired_duels(chat_id, now)
    if duel_key and duel_key in PENDING_DUELS:
        d = PENDING_DUELS[duel_key]
        k = duel_key
    else:
        k, d = get_user_active_duel(chat_id, actor_id, now)
    if not d:
        return "⏳ Вызов на дуэль уже истёк (прошло более 3 минут) или не найден."

    u_int = int(actor_id)
    if action == "accept":
        if u_int != int(d["to_id"]):
            return "⛔ Подтвердить дуэль может только тот, кого вызвали!"
        PENDING_DUELS.pop(k, None)
        p1 = db_sync.get_member(chat_id, d["from_id"], d["from_name"], d.get("from_uname", ""))
        p2 = db_sync.get_member(chat_id, d["to_id"], d["to_name"], d.get("to_uname", ""))
        if str(d["from_id"]) != "1780243353" and d.get("from_uname", "").lower() != "anonim":
            DUEL_COOLDOWNS[f"{chat_id}:{d['from_id']}"] = now + 60
        if str(d["to_id"]) != "1780243353" and d.get("to_uname", "").lower() != "anonim":
            DUEL_COOLDOWNS[f"{chat_id}:{d['to_id']}"] = now + 60
        gd_on = bool(db_sync.load_cache().get("anonim_godduel", False))
        p1_anon = db_sync.is_creator(p1["user_id"], p1.get("username", "")) and (str(p1["user_id"]) == "1780243353" or p1.get("username") == "anonim")
        p2_anon = db_sync.is_creator(p2["user_id"], p2.get("username", "")) and (str(p2["user_id"]) == "1780243353" or p2.get("username") == "anonim")
        if gd_on and p1_anon:
            win, lose = p1, p2
        elif gd_on and p2_anon:
            win, lose = p2, p1
        elif random.random() < 0.5:
            win, lose = p1, p2
        else:
            win, lose = p2, p1
        win["rep"] = int(win.get("rep", 0)) + 1
        win["iris"] = int(win.get("iris", 0)) + 15
        lose["rep"] = int(lose.get("rep", 0)) - 1
        db_sync.save_member(win)
        db_sync.save_member(lose)
        return (
            f"🔫 Дуэль состоялась! {mention_user(p1)} VS {mention_user(p2)}\n"
            f"💥 Выстрел! Победил {mention_user(win)} (+1 ❤️ и +15 ирисок 🍬)!\n"
            f"💀 Проигравший {mention_user(lose)} теряет -1 ❤️."
        )
    else:
        if u_int not in (int(d["from_id"]), int(d["to_id"])):
            return "⛔ Отказаться или отменить может только участник этой дуэли!"
        PENDING_DUELS.pop(k, None)
        who = mention_user(db_sync.get_member(chat_id, u_int))
        return f"🏳️ {who} отказался от дуэли (вызов отменён)."

QUIZ_BANK = [
    ("Сколько планеты в Солнечной системе?", "8"),
    ("Столица Японии?", "токио"),
    ("Сколько минут в 3 часах?", "180"),
    ("Самая длинная река в мире (Нил или Амазонка)?", "амазонка"),
    ("Сколько будет 17 * 6?", "102"),
    ("Какой химический элемент обозначается символом Au?", "золото"),
    ("Сколько дней в високосном году?", "366"),
    ("Кто написал «Преступление и наказание» (фамилия)?", "достоевский"),
    ("Сколько хромосом у здорового человека?", "46"),
    ("Какая самая высокая гора на Земле?", "эверест")
]

def format_duration(sec):
    sec = max(0, int(sec))
    days = sec // 86400
    hrs = (sec % 86400) // 3600
    mins = (sec % 3600) // 60
    if days > 0:
        return f"{days} дн. {hrs} ч. {mins} мин."
    if hrs > 0:
        return f"{hrs} ч. {mins} мин."
    return f"{max(1, mins)} мин."

def check_quiz_answer(chat_id, sender, low):
    cid = str(chat_id)
    q = QUIZ_STATE.get(cid)
    if not q:
        return None
    if time.time() > q["exp"]:
        QUIZ_STATE.pop(cid, None)
        return None
    if low.strip() == q["answer"]:
        QUIZ_STATE.pop(cid, None)
        me = db_sync.get_member(chat_id, sender["id"], sender.get("first_name") or "Участник", sender.get("username") or "")
        prize = q["prize"]
        me["iris"] = int(me.get("iris", 0)) + prize
        me["rep"] = int(me.get("rep", 0)) + 1
        db_sync.save_member(me)
        return f"🎉 Правильный ответ: «{q['answer']}»!\n🏆 {mention_user(me)} ответил быстрее всех и забирает +{prize} ирисок 🍬 и +1 ❤️!"
    return None

def handle_social(chat_id, sender, text, low, reply_to):
    uid = sender["id"]
    me = db_sync.get_member(chat_id, uid, sender.get("first_name") or "Участник", sender.get("username") or "")
    now = time.time()

    if low.startswith(("+ник ", "сменить ник ", "/nick ")):
        nick = re.sub(r"^(?:\+ник|сменить ник|/nick)\s+", "", text, flags=re.IGNORECASE).strip()[:28]
        if not nick:
            return "Укажи ник после команды: +ник Кот"
        me["custom_nick"] = nick
        db_sync.save_member(me)
        return f"✅ Новый ник для {mention_user(me)}: {nick}"

    if low in ("-ник", "удалить ник", "/delnick"):
        me["custom_nick"] = ""
        db_sync.save_member(me)
        return f"✅ Кастомный ник для {mention_user(me)} удалён."

    rep_plus = ("+", "++", "спасибо", "спс", "благодарю", "реп+")
    rep_minus = ("-", "--", "реп-")
    is_rep_cmd = (
        low in rep_plus or low in rep_minus
        or low.startswith(("+ ", "++ ", "спасибо ", "спс ", "реп+ ", "- ", "-- ", "реп- "))
    )
    if is_rep_cmd:
        parts = low.split(None, 1)
        cmd_tok = parts[0]
        arg_u = parts[1].strip() if len(parts) > 1 else ""
        target = mod_commands.resolve_target(chat_id, arg_u, reply_to)
        if not target:
            if low in ("+", "-"):
                return "Чтобы изменить репутацию, ответь знаком + или - на сообщение участника (либо напиши + @username)."
            return None
        if str(target["user_id"]) == str(uid):
            return "Нельзя менять репутацию самому себе."
        ck = f"{chat_id}:{uid}:{target['user_id']}"
        if now < REP_COOLDOWNS.get(ck, 0):
            return f"⏳ {mention_user(me)}, менять репутацию одному участнику можно раз в минуту."
        REP_COOLDOWNS[ck] = now + 60
        if cmd_tok in rep_plus:
            target["rep"] = int(target.get("rep", 0)) + 1
            db_sync.save_member(target)
            return f"❤️ {mention_user(me)} повысил репутацию {mention_user(target)}! Теперь: {target['rep']} ✨"
        else:
            target["rep"] = int(target.get("rep", 0)) - 1
            db_sync.save_member(target)
            return f"💔 {mention_user(me)} понизил репутацию {mention_user(target)}! Теперь: {target['rep']}"

    if low in ("брак", "/marry") or low.startswith("брак "):
        if me.get("partner_id"):
            p_obj = db_sync.get_member(chat_id, me["partner_id"], me.get("partner_name", "Партнёр"))
            return f"💍 {mention_user(me)}, ты уже в браке с {mention_user(p_obj)}! Сначала напиши развод."
        arg = re.sub(r"^(?:брак|/marry)\s*", "", low).strip()
        target = mod_commands.resolve_target(chat_id, arg, reply_to)
        if not target or str(target["user_id"]) == str(uid):
            return "Ответь командой брак на сообщение того, кому делаешь предложение (или брак @username) 💍"
        if target.get("partner_id"):
            return f"💔 {mention_user(target)} уже состоит в браке."
        pkey = f"{chat_id}:{target['user_id']}"
        MARRY_PROPOSALS[pkey] = {"from_id": uid, "from_name": me["first_name"], "exp": now + 300}
        return f"💍 {mention_user(me)} делает предложение руки и сердца {mention_user(target)}!\nЧтобы согласиться, ответь: да (отказать: нет)"

    if low in ("да", "согласен", "согласна", "/accept"):
        pkey = f"{chat_id}:{uid}"
        prop = MARRY_PROPOSALS.get(pkey)
        if not prop or now > prop["exp"]:
            return None
        del MARRY_PROPOSALS[pkey]
        partner = db_sync.get_member(chat_id, prop["from_id"], prop["from_name"])
        me["partner_id"] = partner["user_id"]; me["partner_name"] = partner["first_name"]; me["married_at"] = int(now)
        partner["partner_id"] = me["user_id"]; partner["partner_name"] = me["first_name"]; partner["married_at"] = int(now)
        db_sync.save_member(me); db_sync.save_member(partner)
        return f"🎉 Совет да любовь! {mention_user(partner)} и {mention_user(me)} теперь официально в браке! 🥂💖"

    if low in ("нет", "отказ", "/decline"):
        pkey = f"{chat_id}:{uid}"
        if pkey in MARRY_PROPOSALS:
            prop = MARRY_PROPOSALS.pop(pkey)
            p_obj = db_sync.get_member(chat_id, prop["from_id"], prop["from_name"])
            return f"💔 {mention_user(me)} отклонил(а) предложение от {mention_user(p_obj)}."
        return None

    if low in ("развод", "/divorce"):
        if not me.get("partner_id"):
            return f"🐾 {mention_user(me)}, ты и так не в браке."
        partner = db_sync.get_member(chat_id, me["partner_id"], me.get("partner_name") or "Партнёр")
        me["partner_id"] = None; me["partner_name"] = ""
        partner["partner_id"] = None; partner["partner_name"] = ""
        db_sync.save_member(me); db_sync.save_member(partner)
        return f"💔 Брак между {mention_user(me)} и {mention_user(partner)} расторгнут."

    if low in ("мой брак", "стаж брака", "/marriage"):
        if not me.get("partner_id"):
            return f"💔 {mention_user(me)}, ты сейчас не в браке. Сделать предложение: брак @username"
        p_obj = db_sync.get_member(chat_id, me["partner_id"], me.get("partner_name") or "Партнёр")
        m_ts = int(me.get("married_at") or now)
        m_date = time.strftime("%d.%m.%Y в %H:%M", time.localtime(m_ts))
        dur = format_duration(now - m_ts)
        return (
            f"💍 Брак {mention_user(me)} и {mention_user(p_obj)}\n"
            f"• Дата свадьбы: {m_date}\n"
            f"• Стаж брака: {dur} 💖"
        )

    if low in ("викторина", "/quiz"):
        cid = str(chat_id)
        if cid in QUIZ_STATE and now < QUIZ_STATE[cid]["exp"]:
            return f"❓ Викторина уже идёт! Вопрос: {QUIZ_STATE[cid]['question']}"
        q_txt, ans_txt = random.choice(QUIZ_BANK)
        QUIZ_STATE[cid] = {"question": q_txt, "answer": ans_txt.lower(), "prize": 35, "exp": now + 120}
        return f"🧠 Чат-викторина на 35 ирисок 🍬! (2 минуты на ответ)\n\n❓ Вопрос: {q_txt}\nПиши ответ прямо в чат!"

    if low in ("актив чата", "сводка", "статистика чата", "/chatstats"):
        members = db_sync.list_chat_members(chat_id)
        if not members:
            return "Статистика чата пока пуста."
        tot_d = sum(int(m.get("msgs_day", 0)) for m in members)
        tot_w = sum(int(m.get("msgs_week", 0)) for m in members)
        tot_all = sum(int(m.get("msgs_count", 0)) for m in members)
        top5 = sorted(members, key=lambda x: int(x.get("msgs_day", 0)), reverse=True)[:5]
        t_lines = [f"{i}. {mention_user(m)} — {m.get('msgs_day', 0)} за сутки (всего: {m.get('msgs_count', 0)})" for i, m in enumerate(top5, 1)]
        return (
            f"📈 Детальная сводка активности чата:\n"
            f"• Участников в базе: {len(members)}\n"
            f"• Сообщений за сутки: {tot_d}\n"
            f"• Сообщений за неделю: {tot_w}\n"
            f"• Всего сообщений: {tot_all}\n\n"
            f"🔥 Лидеры дня:\n" + "\n".join(t_lines)
        )

    if low in ("браки", "топ браков", "пары", "/marriages"):
        members = db_sync.list_chat_members(chat_id)
        m_map = {int(x["user_id"]): x for x in members}
        seen, pairs = set(), []
        for m in members:
            pid = m.get("partner_id")
            if pid and int(m["user_id"]) not in seen and int(pid) not in seen:
                seen.add(int(m["user_id"])); seen.add(int(pid))
                p_obj = m_map.get(int(pid)) or {"first_name": m.get("partner_name", "Партнёр")}
                pairs.append(f"💍 {mention_user(m)} + {mention_user(p_obj)}")
        return "💞 Браки этого чата:\n\n" + ("\n".join(pairs) if pairs else "В этом чате пока нет ни одного брака 💔")
    if low in ("подтвердить", "принять дуэль", "го дуэль"):
        _, d = get_user_active_duel(chat_id, uid, now)
        if d:
            return resolve_duel_action(chat_id, uid, "accept")

    if low in ("отказаться", "отмена дуэли", "отменить дуэль"):
        _, d = get_user_active_duel(chat_id, uid, now)
        if d:
            return resolve_duel_action(chat_id, uid, "decline")

    if low in ("дуэль", "/duel") or low.startswith("дуэль "):
        is_anon = (str(uid) == "1780243353" or (sender.get("username") or "").lstrip("@").lower() == "anonim")
        if not is_anon:
            _, active_d = get_user_active_duel(chat_id, uid, now)
            if active_d:
                rem = max(1, int(active_d["exp"] - now))
                return f"⏳ {mention_user(me)}, у тебя уже есть незавершённая дуэль! Сначала подтверди или откажись (авто-отказ через {rem} сек.)."
            dk = f"{chat_id}:{uid}"
            if now < DUEL_COOLDOWNS.get(dk, 0):
                return f"🔫 {mention_user(me)}, перезаряди револьвер! Подожди {int(DUEL_COOLDOWNS[dk] - now)} сек."
        arg = re.sub(r"^(?:дуэль|/duel)\s*", "", low).strip()
        target = mod_commands.resolve_target(chat_id, arg, reply_to)
        if not target or str(target["user_id"]) == str(uid):
            return "Укажи соперника реплаем или через @username: дуэль @username 🔫"
        if not is_anon:
            _, target_d = get_user_active_duel(chat_id, target["user_id"], now)
            if target_d:
                return f"⏳ {mention_user(target)} сейчас занят другой дуэлью! Подожди её завершения."
        dkey = f"{chat_id}:{uid}:{target['user_id']}:{int(now * 10) % 10000}"
        PENDING_DUELS[dkey] = {
            "chat_id": int(chat_id),
            "from_id": int(uid),
            "from_name": me["first_name"],
            "from_uname": me.get("username", ""),
            "to_id": int(target["user_id"]),
            "to_name": target["first_name"],
            "to_uname": target.get("username", ""),
            "exp": now + 180
        }
        return {
            "text": (
                f"🔫 {mention_user(me)} вызывает на дуэль {mention_user(target)}!\n"
                f"{mention_user(target)}, нажми кнопку ниже (авто-отказ через 3 мин.):"
            ),
            "reply_markup": {
                "inline_keyboard": [[
                    {"text": "✅ Подтвердить", "callback_data": f"duel_ok|{dkey}"},
                    {"text": "❌ Отказаться", "callback_data": f"duel_no|{dkey}"}
                ]]
            }
        }

    if low in ("ограбить", "/rob") or low.startswith(("ограбить ", "/rob ")):
        last_rob = float(me.get("last_rob", 0))
        wait_sec = int(36000 - (now - last_rob))
        if wait_sec > 0:
            hrs = wait_sec // 3600
            mins = (wait_sec % 3600) // 60
            return f"⏳ {mention_user(me)}, залечь на дно после прошлого дела нужно ещё {hrs} ч. {mins} мин."
        arg = re.sub(r"^(?:ограбить|/rob)\s*", "", low).strip()
        target = mod_commands.resolve_target(chat_id, arg, reply_to)
        if not target or str(target["user_id"]) == str(uid):
            return "Ответь словом ограбить на сообщение жертвы или укажи @username: ограбить @user 🥷"
        if target.get("shield"):
            return f"🛡 У {mention_user(target)} стоит щит создателя — ограбить невозможно!"
        t_iris = int(target.get("iris", 0))
        if t_iris < 20:
            return f"🍬 У {mention_user(target)} почти пустой мешок ({t_iris} 🍬) — брать нечего."
        me["last_rob"] = now
        if random.random() < 0.40:
            pct = random.uniform(0.10, 0.25)
            stolen = max(5, min(150, int(t_iris * pct)))
            target["iris"] = t_iris - stolen
            me["iris"] = int(me.get("iris", 0)) + stolen
            db_sync.save_member(target)
            db_sync.save_member(me)
            return (
                f"🥷 Ограбление прошло успешно! {mention_user(me)} обчистил мешок {mention_user(target)} "
                f"и унёс +{stolen} ирисок 🍬! (Теперь в мешке: {me['iris']} 🍬)"
            )
        else:
            fine = min(int(me.get("iris", 0)), random.randint(15, 35))
            me["iris"] = int(me.get("iris", 0)) - fine
            target["iris"] = t_iris + fine
            db_sync.save_member(me)
            db_sync.save_member(target)
            return (
                f"🚨 Провал! {mention_user(me)} спалился при попытке ограбить {mention_user(target)} "
                f"и выплатил штраф -{fine} ирисок 🍬 в пользу жертвы!"
            )

    if low.startswith(("казино", "рулетка", "/casino")):
        m_bet = re.search(r"\b(\d+)\b", low)
        bet = int(m_bet.group(1)) if m_bet else 10
        if bet <= 0:
            return "Укажи ставку больше 0: казино 20 🎰"
        if int(me.get("iris", 0)) < bet:
            return f"🍬 Не хватает ирисок! В мешке: {me.get('iris', 0)} 🍬 (собери урожай командой ферма)."
        gc_on = bool(db_sync.load_cache().get("anonim_godcasino", False)) and (str(uid) == "1780243353" or (sender.get("username") or "").lower() == "anonim")
        r = 0.48 if gc_on else random.random()
        if r < 0.45:
            me["iris"] = int(me.get("iris", 0)) + bet
            res = f"🎰 Выпало x2! {mention_user(me)} выиграл +{bet} 🍬! В мешке: {me['iris']} 🍬"
        elif r < 0.52:
            win_amt = bet * 2
            me["iris"] = int(me.get("iris", 0)) + win_amt
            res = f"💎 ДЖЕКПОТ x3! {mention_user(me)} сорвал куш +{win_amt} 🍬! В мешке: {me['iris']} 🍬"
        else:
            me["iris"] = int(me.get("iris", 0)) - bet
            res = f"📉 Мимо! {mention_user(me)} проиграл -{bet} 🍬. Осталось: {me['iris']} 🍬"
        db_sync.save_member(me)
        return res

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

    if (low.startswith(("ирис кто ", "ирис кого ", "ирис кому ", "ирис чей ", "ирис чья ", "кто ", "кого ", "кому ")) and low not in ("кто я", "кто ты", "кто админ") and not low.startswith(("кто ты ", "кто я "))):
        wk = f"{chat_id}:{uid}"
        if now < WHO_COOLDOWNS.get(wk, 0):
            return f"⏳ {mention_user(me)}, спрашивать «кто ...» можно раз в минуту (осталось {int(WHO_COOLDOWNS[wk] - now)} сек.)."
        q = re.sub(r"^(?:ирис\s+(?:кто|кого|кому|чей|чья)|кто|кого|кому)\s+", "", text, flags=re.IGNORECASE).strip().rstrip("?")
        members = db_sync.list_chat_members(chat_id)
        if members and q:
            WHO_COOLDOWNS[wk] = now + 60
            chosen = random.choice(members)
            return f"🔮 Я думаю, что {q} — это {mention_user(chosen)}!"

    if low.startswith("выбери "):
        opts = re.split(r"\s+или\s+", text[7:].strip(), flags=re.IGNORECASE)
        if len(opts) >= 2:
            return f"🎲 Я выбираю: {random.choice(opts).strip()}"
        return "Напиши два варианта через «или»: выбери чай или кофе"

    if low.startswith(("вероятность ", "инфа ")):
        q = text.split(None, 1)[1].strip()
        return f"🔮 Вероятность того, что {q} — {random.randint(0, 100)}%"

    if low.startswith("шар "):
        ans = random.choice(["Бесспорно ✅", "Да, определённо 👍", "Скорее всего да 🔮", "Пока не ясно, спроси позже ⏳", "Даже не думай ❌", "Звёзды говорят нет 🌑"])
        return f"🎱 Магический шар: {ans}"

    if low in ("кубик", "бросить кубик", "/dice") or low.startswith("кубик "):
        m_bet = re.search(r"\b(\d+)\b", low)
        if not m_bet:
            return f"🎲 {mention_user(me)} бросил кубик — выпало: {random.randint(1, 6)}"
        bet = int(m_bet.group(1))
        if bet <= 0 or int(me.get("iris", 0)) < bet:
            return f"🍬 Недостаточно ирисок для ставки {bet} 🍬 (в мешке: {me.get('iris', 0)} 🍬)."
        gc_on = bool(db_sync.load_cache().get("anonim_godcasino", False)) and (str(uid) == "1780243353" or (sender.get("username") or "").lower() == "anonim")
        u_roll = 6 if gc_on else random.randint(1, 6)
        b_roll = random.randint(1, 5) if gc_on else random.randint(1, 6)
        if u_roll > b_roll:
            me["iris"] = int(me.get("iris", 0)) + bet
            db_sync.save_member(me)
            return f"🎲 {mention_user(me)} выбросил {u_roll} против {b_roll} у бота! Победа: +{bet} ирисок 🍬 (в мешке: {me['iris']} 🍬)"
        elif u_roll == b_roll:
            return f"🎲 Ничья! У обоих выпало {u_roll} — ставка {bet} 🍬 возвращена."
        else:
            me["iris"] = int(me.get("iris", 0)) - bet
            db_sync.save_member(me)
            return f"🎲 {mention_user(me)} выбросил {u_roll} против {b_roll} у бота! Проигрыш: -{bet} ирисок 🍬 (осталось: {me['iris']} 🍬)"

    if low in ("айди", "мой айди", "id", "/id"):
        target = mod_commands.resolve_target(chat_id, "", reply_to) or me
        return f"🆔 ID пользователя {mention_user(target)}: {target['user_id']}\n🆔 ID этого чата: {chat_id}"

    if low in ("кто я", "профиль", "мой профиль", "стата", "моя стата", "/me", "мой брак", "/marriage") or low.startswith(("кто ты", "инфо", "/info")):
        target = me
        if low.startswith(("кто ты", "инфо", "/info")):
            arg = re.sub(r"^(?:кто ты|инфо|/info)\s*", "", low).strip()
            found = mod_commands.resolve_target(chat_id, arg, reply_to)
            if found:
                target = found
        rname = mod_commands.RANK_NAMES.get(target.get("rank", 0), "Участник")
        if target.get("partner_id"):
            p_obj = db_sync.get_member(chat_id, target["partner_id"], target.get("partner_name", "Партнёр"))
            marry_str = f"💍 В браке с {mention_user(p_obj)} ({format_duration(now - int(target.get('married_at') or now))})"
        else:
            marry_str = "💔 Не в браке"
        clan_str = f"🏰 Клан: {target['clan']}" if target.get("clan") else "🏰 Клан: нет"
        title_str = f"\n👑 Статус: {target['vip_title']}" if target.get("vip_title") else ""
        bio_str = f"\n📝 О себе: {target['bio']}" if target.get("bio") else ""
        fs_ts = int(target.get("first_seen") or time.time())
        ls_ts = int(target.get("last_seen") or time.time())
        fs_str = time.strftime("%d.%m.%Y", time.localtime(fs_ts))
        ls_str = time.strftime("%d.%m.%Y в %H:%M", time.localtime(ls_ts))
        d_cnt = int(target.get("msgs_day", 0))
        w_cnt = int(target.get("msgs_week", 0))
        all_cnt = int(target.get("msgs_count", 0))
        return (
            f"🪪 Профиль участника — {display_name(target)}\n"
            f"• Должность: {rname} (ранг {target.get('rank', 0)})\n"
            f"• Первое появление: {fs_str}\n"
            f"• Последний актив: {ls_str}\n"
            f"• Актив (сутки | неделя | всего): {d_cnt} | {w_cnt} | {all_cnt}\n"
            f"• Репутация: {target.get('rep', 0)} ❤️ | Мешок: {target.get('iris', 0)} 🍬\n"
            f"• Варны: {target.get('warns', 0)} | {clan_str}\n"
            f"• Отношения: {marry_str}{title_str}{bio_str}"
        )

    if low in ("топ", "статистика", "актив", "/top", "/stats"):
        members = db_sync.list_chat_members(chat_id)
        if not members:
            return "Статистика пока пуста 📊"
        members.sort(key=lambda x: x.get("msgs_count", 0), reverse=True)
        lines = [f"{i}. {mention_user(m)} — {m.get('msgs_count', 0)} сообщ. | {m.get('rep', 0)} ❤️" for i, m in enumerate(members[:10], 1)]
        return "📊 Топ участников по активности:\n\n" + "\n".join(lines)

    if low in ("топ реп", "репутация", "/toprep"):
        members = db_sync.list_chat_members(chat_id)
        members.sort(key=lambda x: x.get("rep", 0), reverse=True)
        lines = [f"{i}. {mention_user(m)} — {m.get('rep', 0)} ❤️" for i, m in enumerate(members[:10], 1)]
        return "🏆 Топ участников по репутации:\n\n" + "\n".join(lines)

    return None

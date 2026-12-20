import re, time, random
import db_sync, mod_commands

def get_extra_db():
    db = db_sync.load_cache()
    db.setdefault("clans", {})
    db.setdefault("notes", {})
    db.setdefault("triggers", {})
    return db

def save_extra_db(db):
    db_sync.save_cache(db)

def handle_extra(pg_call, chat_id, msg, sender, text, low, reply_to):
    uid = sender["id"]
    me = db_sync.get_member(chat_id, uid, sender.get("first_name") or "Участник", sender.get("username") or "")
    cid = str(chat_id)
    now = time.time()
    db = get_extra_db()

    # 1. Закрыть / открыть чат (только @anonim, @creator и ранг 4+)
    if low in ("закрыть чат", "/lockchat"):
        if me["rank"] < 4:
            return "⛔ Закрывать чат могут только Администраторы (ранг 4+)."
        try:
            pg_call("setChatPermissions", {"chat_id": chat_id, "permissions": {"can_send_messages": False}})
            return "🔒 **Чат закрыт!** Писать могут только администраторы."
        except Exception as e:
            return f"Не смог закрыть чат (проверь права админа у бота): {e}"

    if low in ("открыть чат", "/unlockchat"):
        if me["rank"] < 4:
            return "⛔ Открывать чат могут только Администраторы (ранг 4+)."
        try:
            pg_call("setChatPermissions", {"chat_id": chat_id, "permissions": {
                "can_send_messages": True, "can_send_media_messages": True, "can_send_other_messages": True
            }})
            return "🔓 **Чат открыт!** Участники снова могут писать."
        except Exception as e:
            return f"Ошибка открытия чата: {e}"

    # 2. Описание «о себе» в анкете
    if low.startswith("о себе "):
        bio = text[7:].strip()[:120]
        me["bio"] = bio
        db_sync.save_member(me)
        return f"📝 Описание в твоей анкете обновлено:\n«{bio}»"

    # 3. Выдать награду (ранг 3+ или @anonim / @creator)
    if low.startswith("выдать награду "):
        if me["rank"] < 3:
            return "⛔ Выдавать награды могут Зам. админа и выше (ранг 3+)."
        award = text[15:].strip()[:40]
        target = mod_commands.resolve_target(chat_id, "", reply_to)
        if not target or not award:
            return "Ответь на сообщение участника: `выдать награду Легенда чата`"
        aw_list = target.setdefault("awards", [])
        aw_list.append(award)
        db_sync.save_member(target)
        return f"🏅 Участнику **{target['first_name']}** вручена награда: **«{award}»**!"

    if low in ("награды", "мои награды"):
        target = mod_commands.resolve_target(chat_id, "", reply_to) or me
        aw = target.get("awards") or []
        return f"🏅 **Награды {target['first_name']}:**\n" + ("\n".join(f"• {a}" for a in aw) if aw else "Пока нет наград.")

    # 4. Мешок и ферма ирисок (мешок / ферма / передать [сумма] / топ мешок)
    if low in ("мешок", "мой мешок", "ириски", "мои ириски", "баланс", "/bag"):
        return f"🍬 В мешке у **{me['first_name']}**: **{me.get('iris', 0)} ирисок**"

    if low in ("ферма", "собрать", "добыть", "/farm"):
        wait = int(14400 - (now - me.get("last_farm", 0)))  # раз в 4 часа
        if wait > 0:
            hrs, mins = wait // 3600, (wait % 3600) // 60
            return f"⏳ {me['first_name']}, ферма ещё зреет! Приходи через **{hrs} ч. {mins} мин.**"
        gain = random.randint(15, 45)
        me["iris"] = me.get("iris", 0) + gain
        me["last_farm"] = now
        db_sync.save_member(me)
        return f"🌾 {me['first_name']} собрал урожай с фермы: **+{gain} ирисок 🍬**!\nТеперь в мешке: **{me['iris']} 🍬**"

    if low.startswith("передать "):
        m_num = re.search(r"\b(\d+)\b", low)
        if not m_num:
            return "Укажи сумму реплаем или с `@username`: `передать 20`"
        amt = int(m_num.group(1))
        arg_u = re.search(r"(@\w+)", low)
        target = mod_commands.resolve_target(chat_id, arg_u.group(1) if arg_u else "", reply_to)
        if not target or str(target["user_id"]) == str(uid):
            return "Ответь на сообщение получателя или укажи `@username`: `передать 20`"
        if amt <= 0 or me.get("iris", 0) < amt:
            return f"🍬 Недостаточно ирисок! В твоём мешке: **{me.get('iris', 0)} 🍬**."
        me["iris"] -= amt
        target["iris"] = target.get("iris", 0) + amt
        db_sync.save_member(me); db_sync.save_member(target)
        return f"💸 **{me['first_name']}** передал **{amt} ирисок 🍬** участнику **{target['first_name']}**!"

    if low in ("топ мешок", "богачи", "/topbag"):
        members = db_sync.list_chat_members(chat_id)
        members.sort(key=lambda x: x.get("iris", 0), reverse=True)
        lines = [f"{i}. **{m['first_name']}** — **{m.get('iris', 0)} 🍬**" for i, m in enumerate(members[:10], 1)]
        return "💰 **Топ богачей чата (по мешку ирисок):**\n\n" + "\n".join(lines)

    # 5. Кланы чата (создать клан / вступить в клан / выйти из клана / клан / топ кланов / распустить клан)
    chat_clans = db["clans"].setdefault(cid, {})
    m_key = f"{chat_id}:{uid}"

    if low.startswith("создать клан "):
        cname = text[13:].strip().strip("«»\"'")[:24]
        if me.get("clan"):
            return f"Ты уже состоишь в клане {me['clan']}! Сначала выйди: выйти из клана."
        if not cname or cname.lower() in chat_clans:
            return "Укажи свободное название клана: создать клан Волки"
        chat_clans[cname.lower()] = {"name": cname, "owner": int(uid), "members": [int(uid)]}
        me["clan"] = cname
        db["members"][m_key] = me
        save_extra_db(db)
        db_sync.save_member(me)
        return f"🏰 Клан «{cname}» успешно создан! Лидер: {me['first_name']}."

    if low.startswith("вступить в клан "):
        cname = text[16:].strip().strip("«»\"'").lower()
        if me.get("clan"):
            return f"Сначала выйди из текущего клана ({me['clan']}): выйти из клана."
        c_obj = chat_clans.get(cname)
        if not c_obj:
            for k, v in chat_clans.items():
                if v.get("name", "").lower() == cname:
                    c_obj = v
                    break
        if not c_obj:
            return "Такой клан не найден. Посмотреть все: топ кланов"
        if int(uid) not in c_obj["members"]:
            c_obj["members"].append(int(uid))
        me["clan"] = c_obj["name"]
        db["members"][m_key] = me
        save_extra_db(db)
        db_sync.save_member(me)
        return f"⚔️ {me['first_name']} вступил в клан «{c_obj['name']}»!"

    if low in ("выйти из клана", "покинуть клан"):
        cur = me.get("clan")
        if not cur:
            return "Ты не состоишь ни в одном клане."
        c_obj = chat_clans.get(cur.lower())
        if c_obj and int(uid) in c_obj["members"]:
            c_obj["members"].remove(int(uid))
            if not c_obj["members"]:
                del chat_clans[cur.lower()]
        me["clan"] = ""
        db["members"][m_key] = me
        save_extra_db(db)
        db_sync.save_member(me)
        return f"🚪 Ты вышел из клана «{cur}»."

    if low in ("распустить клан", "удалить клан"):
        cur = me.get("clan")
        if not cur:
            return "Ты не состоишь в клане."
        c_obj = chat_clans.get(cur.lower())
        if c_obj and int(c_obj.get("owner", 0)) != int(uid) and not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Распустить клан может только его создатель."
        for k_m, m_item in db.get("members", {}).items():
            if int(m_item.get("chat_id", 0)) == int(chat_id) and m_item.get("clan", "").lower() == cur.lower():
                m_item["clan"] = ""
        chat_clans.pop(cur.lower(), None)
        save_extra_db(db)
        return f"💥 Клан «{cur}» распущен."

    if low in ("клан", "мой клан"):
        cur = me.get("clan")
        if not cur:
            return "У тебя пока нет клана. Создать: создать клан [название]"
        c_obj = chat_clans.get(cur.lower(), {})
        m_ids = set(int(x) for x in c_obj.get("members", [uid]))
        names = []
        tot_msgs = 0
        for m_item in db_sync.list_chat_members(chat_id):
            if int(m_item.get("user_id", 0)) in m_ids:
                crown = " 👑" if int(m_item["user_id"]) == int(c_obj.get("owner", 0)) else ""
                names.append(f"• {m_item['first_name']}{crown}")
                tot_msgs += int(m_item.get("msgs_count", 0))
        return (
            f"🏰 Клан: «{cur}»\n"
            f"👥 Участников: {len(names)} | Сообщений клана: {tot_msgs}\n\n"
            + ("\n".join(names) if names else f"• {me['first_name']} 👑")
        )

    if low in ("топ кланов", "кланы"):
        if not chat_clans:
            return "В этом чате пока нет кланов. Создай первый: создать клан [название]"
        cl = sorted(chat_clans.values(), key=lambda x: len(x.get("members", [])), reverse=True)
        lines = [f"{i}. «{c['name']}» — {len(c.get('members', []))} участн." for i, c in enumerate(cl[:10], 1)]
        return "🏰 Кланы этого чата:\n\n" + "\n".join(lines)

    # 6. Заметки (заметка имя = текст | !имя | заметки)
    chat_notes = db["notes"].setdefault(cid, {})
    if low.startswith("заметка ") and "=" in text:
        if me["rank"] < 2:
            return "⛔ Создавать заметки могут Старшие модераторы (ранг 2+)."
        n_key, n_val = [x.strip() for x in text[8:].split("=", 1)]
        if n_key and n_val:
            chat_notes[n_key.lower()] = n_val
            save_extra_db(db)
            return f"📌 Заметка **`!{n_key.lower()}`** сохранена!"

    if low in ("заметки", "список заметок"):
        if not chat_notes:
            return "В чате пока нет заметок. Создать: `заметка ссылка = https://...`"
        return "📌 **Заметки чата:** " + ", ".join(f"`!{k}`" for k in chat_notes.keys())

    if text.startswith("!") and len(text) > 1:
        nk = text[1:].strip().lower()
        if nk in chat_notes:
            return chat_notes[nk]

    # 7. Триггеры (триггер фраза = ответ | триггеры)
    chat_trigs = db["triggers"].setdefault(cid, {})
    if low.startswith("триггер ") and "=" in text:
        if me["rank"] < 3:
            return "⛔ Создавать триггеры могут Зам. админа и выше (ранг 3+)."
        t_key, t_val = [x.strip() for x in text[8:].split("=", 1)]
        if t_key and t_val:
            chat_trigs[t_key.lower()] = t_val
            save_extra_db(db)
            return f"⚡ Триггер на фразу «{t_key.lower()}» добавлен!"

    if low in ("триггеры", "список триггеров"):
        if not chat_trigs:
            return "Триггеров пока нет. Добавить: `триггер привет = Здарова!`"
        return "⚡ **Активные триггеры:** " + ", ".join(f"«{k}»" for k in chat_trigs.keys())

    if low in chat_trigs:
        return chat_trigs[low]

    return None

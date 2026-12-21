import random
import re, time
import db_sync, mod_commands

CLAN_INVITES = {}

def get_clan_by_name(chat_clans, name_query):
    q = name_query.strip().strip("«»\"'").lower()
    if not q:
        return None, None
    if q in chat_clans:
        return q, chat_clans[q]
    for k, v in chat_clans.items():
        if v.get("name", "").lower() == q:
            return k, v
    return None, None

def handle_clans(chat_id, sender, text, low, reply_to):
    uid = int(sender["id"])
    me = db_sync.get_member(chat_id, uid, sender.get("first_name") or "Участник", sender.get("username") or "")
    cid = str(chat_id)
    now = time.time()
    db = db_sync.load_cache()
    chat_clans = db.setdefault("clans", {}).setdefault(cid, {})
    m_key = f"{chat_id}:{uid}"
    is_boss = db_sync.is_creator(uid, sender.get("username") or "")

    if low.startswith(("создать клан ", "новый клан ")):
        cname = re.sub(r"^(?:создать клан|новый клан)\s+", "", text, flags=re.IGNORECASE).strip().strip("«»\"'")[:25]
        if me.get("clan"):
            return f"Ты уже состоишь в клане «{me['clan']}»! Сначала выйди: выйти из клана."
        if not cname:
            return "Укажи название клана: создать клан Волки"
        ex_k, _ = get_clan_by_name(chat_clans, cname)
        if ex_k:
            return f"Клан с названием «{cname}» уже существует в этом чате!"
        cost = 0 if is_boss else 100
        if int(me.get("iris", 0)) < cost:
            return f"🍬 Для создания клана нужно {cost} ирисок (в твоём мешке: {me.get('iris', 0)} 🍬). Собери урожай командой ферма!"
        me["iris"] = int(me.get("iris", 0)) - cost
        me["clan"] = cname
        me["clan_role"] = "owner"
        me["clan_donated"] = 0
        chat_clans[cname.lower()] = {
            "name": cname,
            "owner": uid,
            "officers": [],
            "members": [uid],
            "level": 1,
            "treasury": 0,
            "open": True,
            "motto": "Девиз клана пока не задан",
            "created_at": int(now)
        }
        db["members"][m_key] = me
        db_sync.save_cache(db)
        return f"🏰 Клан «{cname}» успешно создан!\n👑 Глава: {me['first_name']} | Уровень: 1 | Статус: Открытый"

    if low.startswith("вступить в клан "):
        cname = text[16:].strip()
        if me.get("clan"):
            return f"Сначала выйди из текущего клана («{me['clan']}»): выйти из клана."
        ckey, cobj = get_clan_by_name(chat_clans, cname)
        if not cobj:
            return "Такой клан не найден. Посмотреть список всех кланов: топ кланов"
        max_slots = 10 + (int(cobj.get("level", 1)) - 1) * 5
        if len(cobj.get("members", [])) >= max_slots:
            return f"⛔ В клане «{cobj['name']}» нет свободных мест ({len(cobj['members'])}/{max_slots}). Лидеру нужно улучшить клан!"
        if not cobj.get("open", True) and not is_boss:
            return f"🔒 Клан «{cobj['name']}» закрыт — вступить можно только по приглашению от главы или офицера."
        if uid not in cobj["members"]:
            cobj["members"].append(uid)
        me["clan"] = cobj["name"]
        me["clan_role"] = "member"
        me["clan_donated"] = 0
        db["members"][m_key] = me
        db_sync.save_cache(db)
        return f"⚔️ {me['first_name']} вступил в клан «{cobj['name']}»!"

    if low.startswith("пригласить в клан"):
        if not me.get("clan"):
            return "Ты не состоишь в клане."
        ckey, cobj = get_clan_by_name(chat_clans, me["clan"])
        if not cobj:
            return "Ошибка поиска твоего клана."
        if uid != int(cobj["owner"]) and uid not in cobj.get("officers", []) and not is_boss:
            return "⛔ Приглашать в клан могут только Глава или Офицеры клана."
        arg = re.sub(r"^пригласить в клан\s*", "", low).strip()
        target = mod_commands.resolve_target(chat_id, arg, reply_to)
        if not target or int(target["user_id"]) == uid:
            return "Укажи участника реплаем или через @username: пригласить в клан @user"
        if target.get("clan"):
            return f"{target['first_name']} уже состоит в клане «{target['clan']}»."
        CLAN_INVITES[f"{chat_id}:{target['user_id']}"] = {"clan_key": ckey, "clan_name": cobj["name"], "exp": now + 300}
        return f"📩 {me['first_name']} пригласил {target['first_name']} в клан «{cobj['name']}»!\nЧтобы принять приглашение, напиши: принять клан"

    if low in ("принять клан", "вступить"):
        inv = CLAN_INVITES.get(f"{chat_id}:{uid}")
        if not inv or now > inv["exp"]:
            return None
        CLAN_INVITES.pop(f"{chat_id}:{uid}", None)
        if me.get("clan"):
            return f"Сначала выйди из текущего клана («{me['clan']}»)."
        cobj = chat_clans.get(inv["clan_key"])
        if not cobj:
            return "Этот клан больше не существует."
        if uid not in cobj["members"]:
            cobj["members"].append(uid)
        me["clan"] = cobj["name"]
        me["clan_role"] = "member"
        me["clan_donated"] = 0
        db["members"][m_key] = me
        db_sync.save_cache(db)
        return f"⚔️ {me['first_name']} принял приглашение и вступил в клан «{cobj['name']}»!"

    if low.startswith(("вложить ", "пополнить клан ")):
        if not me.get("clan"):
            return "Ты не состоишь в клане."
        m_num = re.search(r"\b(\d+)\b", low)
        if not m_num:
            return "Укажи сумму ирисок: вложить 50"
        amt = int(m_num.group(1))
        if amt <= 0 or int(me.get("iris", 0)) < amt:
            return f"🍬 Недостаточно ирисок! В твоём мешке: {me.get('iris', 0)} 🍬."
        ckey, cobj = get_clan_by_name(chat_clans, me["clan"])
        if not cobj:
            return "Клан не найден."
        me["iris"] = int(me.get("iris", 0)) - amt
        me["clan_donated"] = int(me.get("clan_donated", 0)) + amt
        cobj["treasury"] = int(cobj.get("treasury", 0)) + amt
        db["members"][m_key] = me
        db_sync.save_cache(db)
        return f"💰 {me['first_name']} вложил +{amt} ирисок 🍬 в казну клана «{cobj['name']}»!\nКазна клана: {cobj['treasury']} 🍬"

    if low in ("улучшить клан", "прокачать клан"):
        if not me.get("clan"):
            return "Ты не состоишь в клане."
        ckey, cobj = get_clan_by_name(chat_clans, me["clan"])
        if not cobj:
            return "Клан не найден."
        if uid != int(cobj["owner"]) and not is_boss:
            return "⛔ Улучшать клан может только Глава клана."
        cur_lvl = int(cobj.get("level", 1))
        price = cur_lvl * 200
        if int(cobj.get("treasury", 0)) < price:
            return f"🏦 Для улучшения клана до {cur_lvl + 1} уровня нужно {price} 🍬 в казне (сейчас: {cobj.get('treasury', 0)} 🍬). Пополнить: вложить {price}"
        cobj["treasury"] -= price
        cobj["level"] = cur_lvl + 1
        save_slots = 10 + cur_lvl * 5
        db_sync.save_cache(db)
        return f"⬆️ Клан «{cobj['name']}» улучшен до {cobj['level']} уровня! 🎉\nМаксимум участников увеличен до {save_slots}."
    if low.startswith(("девиз клана ", "описание клана ")):
        if not me.get("clan"):
            return "Ты не состоишь в клане."
        ckey, cobj = get_clan_by_name(chat_clans, me["clan"])
        if uid != int(cobj["owner"]) and not is_boss:
            return "⛔ Менять девиз может только Глава клана."
        motto = text.split(None, 2)[2].strip()[:80]
        cobj["motto"] = motto
        db_sync.save_cache(db)
        return f"📜 Новый девиз клана «{cobj['name']}»: «{motto}»"

    if low.startswith("переименовать клан "):
        if not me.get("clan"):
            return "Ты не состоишь в клане."
        ckey, cobj = get_clan_by_name(chat_clans, me["clan"])
        if uid != int(cobj["owner"]) and not is_boss:
            return "⛔ Переименовать клан может только Глава."
        new_n = text[19:].strip().strip("«»\"'")[:25]
        if not new_n or get_clan_by_name(chat_clans, new_n)[0]:
            return "Это название занято или пустое."
        chat_clans.pop(ckey, None)
        cobj["name"] = new_n
        chat_clans[new_n.lower()] = cobj
        for m_item in db.get("members", {}).values():
            if int(m_item.get("chat_id", 0)) == int(chat_id) and int(m_item.get("user_id", 0)) in cobj["members"]:
                m_item["clan"] = new_n
        db_sync.save_cache(db)
        return f"✏️ Клан переименован в «{new_n}»!"

    if low in ("закрыть клан", "открыть клан"):
        if not me.get("clan"):
            return "Ты не состоишь в клане."
        ckey, cobj = get_clan_by_name(chat_clans, me["clan"])
        if uid != int(cobj["owner"]) and not is_boss:
            return "⛔ Только Глава клана может менять статус набора."
        cobj["open"] = (low == "открыть клан")
        db_sync.save_cache(db)
        return f"🔓 Клан «{cobj['name']}» теперь открыт для всех!" if cobj["open"] else f"🔒 Клан «{cobj['name']}» закрыт (вход только по приглашению)."

    if low.startswith(("офицер ", "повысить в клане", "понизить в клане")):
        if not me.get("clan"):
            return "Ты не состоишь в клане."
        ckey, cobj = get_clan_by_name(chat_clans, me["clan"])
        if uid != int(cobj["owner"]) and not is_boss:
            return "⛔ Назначать и снимать офицеров может только Глава клана."
        arg = re.sub(r"^(?:офицер|повысить в клане|понизить в клане)\s*", "", low).strip()
        target = mod_commands.resolve_target(chat_id, arg, reply_to)
        if not target or int(target["user_id"]) not in cobj["members"] or int(target["user_id"]) == int(cobj["owner"]):
            return "Укажи участника своего клана реплаем или @username."
        tid = int(target["user_id"])
        offs = cobj.setdefault("officers", [])
        if low.startswith("понизить"):
            if tid in offs:
                offs.remove(tid)
            target["clan_role"] = "member"
            db["members"][f"{chat_id}:{tid}"] = target
            db_sync.save_cache(db)
            return f"📉 {target['first_name']} разжалован до обычного участника клана."
        if tid not in offs:
            offs.append(tid)
        target["clan_role"] = "officer"
        db["members"][f"{chat_id}:{tid}"] = target
        db_sync.save_cache(db)
        return f"🎖 {target['first_name']} назначен Офицером клана «{cobj['name']}»!"

    if low.startswith(("исключить из клана", "кик из клана")):
        if not me.get("clan"):
            return "Ты не состоишь в клане."
        ckey, cobj = get_clan_by_name(chat_clans, me["clan"])
        if uid != int(cobj["owner"]) and uid not in cobj.get("officers", []) and not is_boss:
            return "⛔ Исключать участников могут только Глава и Офицеры клана."
        arg = re.sub(r"^(?:исключить из клана|кик из клана)\s*", "", low).strip()
        target = mod_commands.resolve_target(chat_id, arg, reply_to)
        if not target or int(target["user_id"]) not in cobj["members"]:
            return "Укажи участника своего клана реплаем или @username."
        tid = int(target["user_id"])
        if tid == int(cobj["owner"]):
            return "⛔ Нельзя исключить Главу клана."
        cobj["members"].remove(tid)
        if tid in cobj.get("officers", []):
            cobj["officers"].remove(tid)
        target["clan"] = ""
        target["clan_role"] = ""
        db["members"][f"{chat_id}:{tid}"] = target
        db_sync.save_cache(db)
        return f"👢 {target['first_name']} исключён из клана «{cobj['name']}»."

    if low.startswith("передать клан"):
        if not me.get("clan"):
            return "Ты не состоишь в клане."
        ckey, cobj = get_clan_by_name(chat_clans, me["clan"])
        if uid != int(cobj["owner"]) and not is_boss:
            return "⛔ Передать клан может только текущий Глава."
        arg = re.sub(r"^передать клан\s*", "", low).strip()
        target = mod_commands.resolve_target(chat_id, arg, reply_to)
        if not target or int(target["user_id"]) not in cobj["members"] or int(target["user_id"]) == uid:
            return "Укажи участника своего клана реплаем или @username."
        tid = int(target["user_id"])
        cobj["owner"] = tid
        if tid in cobj.get("officers", []):
            cobj["officers"].remove(tid)
        me["clan_role"] = "officer"
        if uid not in cobj.setdefault("officers", []):
            cobj["officers"].append(uid)
        target["clan_role"] = "owner"
        db["members"][m_key] = me
        db["members"][f"{chat_id}:{tid}"] = target
        db_sync.save_cache(db)
        return f"👑 {me['first_name']} передал права Главы клана «{cobj['name']}» участнику {target['first_name']}!"

    if low in ("выйти из клана", "покинуть клан"):
        cur = me.get("clan")
        if not cur:
            return "Ты не состоишь ни в одном клане."
        ckey, cobj = get_clan_by_name(chat_clans, cur)
        if cobj and int(cobj.get("owner", 0)) == uid and len(cobj.get("members", [])) > 1:
            return "⛔ Ты Глава клана! Сначала передай лидерство (передать клан @user) или распусти клан (распустить клан)."
        if cobj:
            if uid in cobj.get("members", []):
                cobj["members"].remove(uid)
            if uid in cobj.get("officers", []):
                cobj["officers"].remove(uid)
            if not cobj.get("members"):
                chat_clans.pop(ckey, None)
        me["clan"] = ""
        me["clan_role"] = ""
        db["members"][m_key] = me
        db_sync.save_cache(db)
        return f"🚪 Ты вышел из клана «{cur}»."

    if low in ("распустить клан", "удалить клан"):
        cur = me.get("clan")
        if not cur:
            return "Ты не состоишь в клане."
        ckey, cobj = get_clan_by_name(chat_clans, cur)
        if cobj and int(cobj.get("owner", 0)) != uid and not is_boss:
            return "⛔ Распустить клан может только Глава клана."
        for m_item in db.get("members", {}).values():
            if int(m_item.get("chat_id", 0)) == int(chat_id) and m_item.get("clan", "").lower() == cur.lower():
                m_item["clan"] = ""
                m_item["clan_role"] = ""
        if ckey:
            chat_clans.pop(ckey, None)
        db_sync.save_cache(db)
        return f"💥 Клан «{cur}» распущен."

    # Битвы кланов 1:1: напасть на клан [название] / битва кланов [название]
    if low.startswith(("напасть на клан ", "битва кланов ", "война кланов ")):
        if not me.get("clan"):
            return "Ты не состоишь в клане! Сначала создай или вступи в клан."
        ckey, my_clan = get_clan_by_name(chat_clans, me["clan"])
        if not my_clan:
            return "Твой клан не найден."
        if uid != int(my_clan["owner"]) and uid not in my_clan.get("officers", []) and not is_boss:
            return "⛔ Объявлять войну кланам могут только Глава или Офицеры клана."
        target_name = re.sub(r"^(?:напасть на клан|битва кланов|война кланов)\s+", "", text, flags=re.IGNORECASE).strip()
        tkey, enemy = get_clan_by_name(chat_clans, target_name)
        if not enemy:
            return f"Клан «{target_name}» не найден. Список кланов: топ кланов"
        if tkey == ckey:
            return "Нельзя напасть на свой собственный клан!"
        last_b = float(my_clan.get("last_battle", 0))
        wait_b = int(7200 - (now - last_b))
        if wait_b > 0 and not is_boss:
            return f"⏳ Войско клана «{my_clan['name']}» восстанавливается! Следующая атака через {wait_b // 60} мин."

        my_power = int(my_clan.get("level", 1)) * 100 + len(my_clan.get("members", [])) * 30 + min(int(my_clan.get("treasury", 0)) // 10, 250) + random.randint(1, 150)
        en_power = int(enemy.get("level", 1)) * 100 + len(enemy.get("members", [])) * 30 + min(int(enemy.get("treasury", 0)) // 10, 250) + random.randint(1, 150)
        my_clan["last_battle"] = now

        if my_power >= en_power:
            en_tr = int(enemy.get("treasury", 0))
            loot = max(10, min(500, int(en_tr * 0.15))) if en_tr > 0 else 25
            if en_tr >= loot:
                enemy["treasury"] = en_tr - loot
            my_clan["treasury"] = int(my_clan.get("treasury", 0)) + loot
            my_clan["wins"] = int(my_clan.get("wins", 0)) + 1
            enemy["losses"] = int(enemy.get("losses", 0)) + 1
            db_sync.save_cache(db)
            return (
                f"⚔️ Битва кланов: «{my_clan['name']}» VS «{enemy['name']}»!\n"
                f"📊 Сила: {my_power} против {en_power}\n"
                f"🏆 Победа клана «{my_clan['name']}»! Захвачено из вражеской казны: +{loot} ирисок 🍬!"
            )
        else:
            my_tr = int(my_clan.get("treasury", 0))
            loss_tr = min(my_tr, max(10, int(my_tr * 0.10)))
            my_clan["treasury"] = my_tr - loss_tr
            enemy["treasury"] = int(enemy.get("treasury", 0)) + loss_tr
            my_clan["losses"] = int(my_clan.get("losses", 0)) + 1
            enemy["wins"] = int(enemy.get("wins", 0)) + 1
            db_sync.save_cache(db)
            return (
                f"⚔️ Битва кланов: «{my_clan['name']}» VS «{enemy['name']}»!\n"
                f"📊 Сила: {my_power} против {en_power}\n"
                f"💀 Поражение! Клан «{enemy['name']}» отбил атаку и забрал контрибуцию +{loss_tr} ирисок 🍬!"
            )

    if low in ("клан", "мой клан") or low.startswith("клан "):
        q_name = text[5:].strip() if low.startswith("клан ") else me.get("clan", "")
        if not q_name:
            return "У тебя пока нет клана. Создать: создать клан [название] (100 🍬) | Список: топ кланов"
        ckey, cobj = get_clan_by_name(chat_clans, q_name)
        if not cobj:
            return f"Клан «{q_name}» не найден."
        m_ids = set(int(x) for x in cobj.get("members", []))
        offs = set(int(x) for x in cobj.get("officers", []))
        owner_id = int(cobj.get("owner", 0))
        max_slots = 10 + (int(cobj.get("level", 1)) - 1) * 5

        roster = []
        tot_rep, tot_msgs = 0, 0
        for m_item in db_sync.list_chat_members(chat_id):
            muid = int(m_item.get("user_id", 0))
            if muid in m_ids:
                tot_rep += int(m_item.get("rep", 0))
                tot_msgs += int(m_item.get("msgs_count", 0))
                if muid == owner_id:
                    badge, sort_w = "👑 Глава", 0
                elif muid in offs:
                    badge, sort_w = "🎖 Офицер", 1
                else:
                    badge, sort_w = "⚔️ Участник", 2
                don = int(m_item.get("clan_donated", 0))
                roster.append((sort_w, f"• {m_item['first_name']} — {badge} (вклад: {don} 🍬)"))
        roster.sort(key=lambda x: x[0])
        status_str = "Открытый 🔓" if cobj.get("open", True) else "Закрытый 🔒"
        return (
            f"🏰 Клан: «{cobj['name']}» (Ур. {cobj.get('level', 1)})\n"
            f"📜 Девиз: {cobj.get('motto', 'нет')}\n"
            f"⚙️ Набор: {status_str} | Места: {len(roster)}/{max_slots}\n"
            f"💰 Казна: {cobj.get('treasury', 0)} 🍬 | Побед/Поражений: {cobj.get('wins', 0)}/{cobj.get('losses', 0)} ⚔️\n📊 Репутация: {tot_rep} ❤️ | Сообщений: {tot_msgs} 💬\n\n"
            f"👥 Состав клана:\n" + ("\n".join(r[1] for r in roster) if roster else "• Пусто")
        )

    if low in ("топ кланов", "кланы", "рейтинг кланов"):
        if not chat_clans:
            return "В этом чате пока нет кланов. Создай первый: создать клан [название]"
        cl = sorted(
            chat_clans.values(),
            key=lambda x: (int(x.get("level", 1)), int(x.get("treasury", 0)), len(x.get("members", []))),
            reverse=True
        )
        lines = [
            f"{i}. «{c['name']}» — Ур. {c.get('level', 1)} | {len(c.get('members', []))} участн. | Казна: {c.get('treasury', 0)} 🍬"
            for i, c in enumerate(cl[:10], 1)
        ]
        return "🏆 Топ кланов чата:\n\n" + "\n".join(lines)

    return None

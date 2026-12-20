import re
import db_sync, mod_commands

def is_anonim(sender):
    uid = str(sender.get("id") or "")
    uname = (sender.get("username") or "").lstrip("@").lower()
    return uid == "1780243353" or uname == "anonim"

def handle_vip(pg_call, chat_id, msg, sender, text, low, reply_to):
    if not is_anonim(sender):
        # 6. /freeze @user [мин] и /unfreeze @user — тихая блокировка сообщений без объявления в чате
    if re.match(r"^/(?:un)?freeze(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        is_un = low.startswith("/unfreeze")
        rest = re.sub(r"^/(?:un)?freeze(?:@irisl_bot)?\s*", "", low).strip()
        m_num = re.search(r"\b(\d+)\b", rest)
        mins = int(m_num.group(1)) if m_num else 60
        u_arg = re.sub(r"\b\d+\b", "", rest).strip()
        target = mod_commands.resolve_target(target_chat, u_arg, reply_to)
        if not is_dm:
            mod_commands.safe_delete(pg_call, chat_id, msg.get("message_id") or msg.get("id"))
        if not target:
            return "Укажи участника реплаем или @username: /freeze @user 30" if is_dm else ""
        if is_un:
            target["frozen_until"] = 0
            db_sync.save_member(target)
            return f"☀️ Тихая заморозка снята с {target['first_name']}." if is_dm else ""
        import time
        target["frozen_until"] = time.time() + mins * 60
        db_sync.save_member(target)
        return f"❄️ {target['first_name']} тихо заморожен на {mins} мин. (без уведомления в чате)." if is_dm else ""

    # 7. /godduel — режим 100% победы в дуэлях для @anonim
    if re.match(r"^/godduel(?:@irisl_bot)?(?:\s|$)", low):
        cur_gd = bool(db.get("anonim_godduel", False))
        db["anonim_godduel"] = not cur_gd
        db_sync.save_cache(db)
        if not is_dm:
            mod_commands.safe_delete(pg_call, chat_id, msg.get("message_id") or msg.get("id"))
        res_msg = f"⚔️ Режим 100% победы в дуэлях: {'ВКЛЮЧЁН ✅' if db['anonim_godduel'] else 'ВЫКЛЮЧЕН 💤'}"
        return res_msg if is_dm else ""

    # 8. /nuke [количество] — очистка последних N сообщений в чате (только @anonim)
    if re.match(r"^/nuke(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        m_num = re.search(r"\b(\d+)\b", low)
        cnt = int(m_num.group(1)) if m_num else 10
        cnt = max(1, min(50, cnt))
        cur_mid = msg.get("message_id") or msg.get("id") if not is_dm else db.get("last_group_mid")
        if not cur_mid:
            return "Не удалось определить ID последнего сообщения в чате."
        cur_mid = int(cur_mid)
        deleted = 0
        start_id = cur_mid if not is_dm else cur_mid
        end_id = max(1, cur_mid - cnt - (0 if is_dm else 1))
        for mid_i in range(start_id, end_id, -1):
            r = mod_commands.safe_delete(pg_call, target_chat, mid_i)
            if r.get("ok"):
                deleted += 1
        if is_dm:
            return f"💥 Зачистка выполнена! Удалено сообщений: {deleted}"
        pg_call("sendMessage", {"chat_id": target_chat, "text": f"💥 Чат зачищен (удалено сообщений: {deleted})."})
        return ""

    return None

    db = db_sync.load_cache()
    is_dm = int(chat_id) > 0
    target_chat = int(db.get("last_group_id") or 0) if is_dm else int(chat_id)

    # 1. /say [текст] — только в ЛС с ботом
    if re.match(r"^/say(?:@irisl_bot)?(?:\s|$)", low):
        if not is_dm:
            mod_commands.safe_delete(pg_call, chat_id, msg.get("message_id") or msg.get("id"))
            return ""
        say_txt = re.sub(r"^/say(?:@irisl_bot)?\s*", "", text, flags=re.IGNORECASE).strip()
        if not say_txt:
            return "Формат в ЛС: /say Текст сообщения"
        if not target_chat:
            return "Сначала напиши любое сообщение в группе, чтобы я запомнил ID чата."
        pg_call("sendMessage", {"chat_id": target_chat, "text": say_txt})
        return f"✅ Отправлено в чат: {say_txt}"

    # 2. /rain [сумма] — раздача ирисок всему чату
    if re.match(r"^/rain(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        m_num = re.search(r"\b(\d+)\b", low)
        amt = int(m_num.group(1)) if m_num else 50
        members = db_sync.list_chat_members(target_chat)
        if not members:
            return "В базе чата пока нет участников."
        for m in members:
            m["iris"] = int(m.get("iris", 0)) + amt
            db["members"][f"{target_chat}:{m['user_id']}"] = m
        db_sync.save_cache(db)
        announce = f"🌧 Денежный дождь! Все участники чата ({len(members)} чел.) получили по +{amt} ирисок 🍬!"
        pg_call("sendMessage", {"chat_id": target_chat, "text": announce})
        return "✅ Дождь запущен!" if is_dm else ""

    # 3. /wipe [@user или реплай] — полное обнуление профиля
    if re.match(r"^/wipe(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        arg = re.sub(r"^/wipe(?:@irisl_bot)?\s*", "", low).strip()
        target = mod_commands.resolve_target(target_chat, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или @username: /wipe @user"
        tid = int(target["user_id"])
        for cobj in db.get("clans", {}).get(str(target_chat), {}).values():
            if tid in cobj.get("members", []):
                cobj["members"].remove(tid)
            if tid in cobj.get("officers", []):
                cobj["officers"].remove(tid)
        target.update({"iris": 0, "rep": 0, "msgs_count": 0, "warns": 0, "clan": "", "clan_role": "", "is_banned": False, "muted_until": 0})
        db["members"][f"{target_chat}:{tid}"] = target
        db_sync.save_cache(db)
        return f"🧹 Профиль {target['first_name']} полностью обнулён!"

    # 4. /shield [@user или реплай] — иммунитет от наказаний модеров
    if re.match(r"^/shield(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        arg = re.sub(r"^/shield(?:@irisl_bot)?\s*", "", low).strip()
        target = mod_commands.resolve_target(target_chat, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или @username: /shield @user"
        target["shield"] = not bool(target.get("shield", False))
        db_sync.save_member(target)
        return f"🛡 Щит создателя для {target['first_name']}: {'ВКЛЮЧЁН' if target['shield'] else 'СНЯТ'}."

    # 5. /logs — пересылка всех действий модеров в ЛС @anonim
    if re.match(r"^/logs(?:@irisl_bot)?(?:\s|$)", low):
        cur_logs = bool(db.get("vip_logs", False))
        db["vip_logs"] = not cur_logs
        db_sync.save_cache(db)
        return f"📋 Логи модерации в ЛС: {'ВКЛЮЧЕНЫ ✅' if db['vip_logs'] else 'ВЫКЛЮЧЕНЫ 💤'}"

    return None

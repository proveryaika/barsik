import re, time
import db_sync

RANK_NAMES = {
    0: "Участник",
    1: "Младший модератор ⭐",
    2: "Старший модератор ⭐⭐",
    3: "Зам. администратора ⭐⭐⭐",
    4: "Администратор ⭐⭐⭐⭐",
    5: "Создатель чата 👑"
}

def resolve_target(chat_id, text_arg, reply_to):
    if reply_to:
        rf = reply_to.get("from") or {}
        if rf.get("id") and not rf.get("is_bot"):
            return db_sync.get_member(chat_id, rf["id"], rf.get("first_name") or "Участник", rf.get("username") or "")
    clean_arg = text_arg.strip().lstrip("@").lower()
    if clean_arg:
        for m in db_sync.list_chat_members(chat_id):
            if m.get("username") == clean_arg or str(m.get("user_id")) == clean_arg or m.get("first_name", "").lower() == clean_arg:
                return m
        db = db_sync.load_cache()
        for m in db.get("members", {}).values():
            if m.get("username") == clean_arg or str(m.get("user_id")) == clean_arg or m.get("first_name", "").lower() == clean_arg:
                return db_sync.get_member(chat_id, m["user_id"], m.get("first_name") or "Участник", m.get("username") or "")
    return None

def handle_moderation(pg_call, chat_id, msg, sender, text, low, reply_to):
    uid = sender["id"]
    actor = db_sync.get_member(chat_id, uid, sender.get("first_name") or "Участник", sender.get("username") or "")
    cfg = db_sync.get_chat_cfg(chat_id)

    if cfg.get("antispam") and actor["rank"] == 0:
        if re.search(r"(?:https?://|t\.me/|peargram\.|@[a-zA-Z0-9_]{4,})", low):
            try:
                pg_call("deleteMessage", {"chat_id": chat_id, "message_id": msg["message_id"]})
                return f"🛡 Антиспам: сообщение от **{actor['first_name']}** удалено (ссылки запрещены)."
            except Exception:
                pass

    if low in ("правила", "/rules"):
        return f"📜 **Правила чата:**\n\n{cfg.get('rules')}"

    if low.startswith("установить правила ") or low.startswith("/setrules "):
        if actor["rank"] < 4:
            return "⛔ Устанавливать правила могут только Администраторы (ранг 4+)."
        new_rules = re.sub(r"^(?:установить правила|/setrules)\s+", "", text, flags=re.IGNORECASE).strip()
        db_sync.update_chat_cfg(chat_id, rules=new_rules)
        return "✅ Новые правила чата сохранены!"

    if low.startswith("приветствие ") or low.startswith("/welcome "):
        if actor["rank"] < 4:
            return "⛔ Менять приветствие могут только Администраторы (ранг 4+)."
        w_txt = re.sub(r"^(?:приветствие|/welcome)\s+", "", text, flags=re.IGNORECASE).strip()
        db_sync.update_chat_cfg(chat_id, welcome_text=w_txt)
        return f"✅ Приветствие обновлено:\n{w_txt}"

    if low in ("+антиспам", "/antispam on"):
        if actor["rank"] < 4:
            return "⛔ Нужен ранг 4+."
        db_sync.update_chat_cfg(chat_id, antispam=True)
        return "🛡 **Антиспам включён!** Ссылки от участников ранга 0 будут удаляться."

    if low in ("-антиспам", "/antispam off"):
        if actor["rank"] < 4:
            return "⛔ Нужен ранг 4+."
        db_sync.update_chat_cfg(chat_id, antispam=False)
        return "🛡 **Антиспам выключен.**"

    if low in ("кто админ", "админы", "модераторы", "/admins", "/staff"):
        members = [m for m in db_sync.list_chat_members(chat_id) if m.get("rank", 0) > 0]
        if not members:
            return "👮 В этом чате пока не назначены модераторы. Назначить: `повысить 4` в ответ на сообщение."
        members.sort(key=lambda x: x["rank"], reverse=True)
        lines = [f"• **{m['first_name']}** — {RANK_NAMES.get(m['rank'], m['rank'])} (ранг {m['rank']})" for m in members]
        return "👮 **Состав администрации чата:**\n\n" + "\n".join(lines)
    if low.startswith(("повысить", "/rank")):
        if not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Назначать и повышать модераторов могут только @anonim и @creator."
        rest = re.sub(r"^(?:повысить|/rank)\s*", "", low).strip()
        m_lvl = re.search(r"\b([1-5])\b", rest)
        lvl = int(m_lvl.group(1)) if m_lvl else 1
        u_arg = re.sub(r"\b[1-5]\b", "", rest).strip()
        target = resolve_target(chat_id, u_arg, reply_to)
        if not target:
            return "Укажи участника реплаем или через `@username`: `повысить 3 @user`"
        target["rank"] = lvl
        db_sync.save_member(target)
        return f"🎖 **{target['first_name']}** назначен на должность: **{RANK_NAMES[lvl]}** (ранг {lvl})!"

    if low.startswith(("понизить", "разжаловать", "снять", "/unrank")):
        if not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Понижать модераторов могут только @anonim и @creator."
        arg = re.sub(r"^(?:понизить|/unrank)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или `@username`."
        if target["rank"] >= actor["rank"] and not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Нельзя понизить старшего по рангу."
        target["rank"] = 0
        db_sync.save_member(target)
        return f"📉 **{target['first_name']}** снят с должности модератора (ранг 0)."

    if low in ("-смс", "удалить", "/del"):
        if actor["rank"] < 1:
            return "⛔ Нужен ранг 1+."
        if reply_to and reply_to.get("message_id"):
            r1 = pg_call("deleteMessage", {"chat_id": chat_id, "message_id": reply_to["message_id"]})
            if not r1.get("ok"):
                return f"Не смог удалить сообщение: {r1.get('description', 'дай боту права админа в чате')}"
            pg_call("deleteMessage", {"chat_id": chat_id, "message_id": msg["message_id"]})
            return ""
        return "Ответь этой командой на сообщение, которое нужно удалить."

    if low.startswith("варн") or low.startswith("/warn"):
        if actor["rank"] < 1:
            return "⛔ Выдавать варны могут модераторы (ранг 1+)."
        parts = text.split(None, 2)
        arg_user = parts[1] if len(parts) > 1 and parts[1].startswith("@") else ""
        reason = " ".join(parts[2:]) if arg_user else (" ".join(parts[1:]) if len(parts) > 1 else "Нарушение правил")
        target = resolve_target(chat_id, arg_user, reply_to)
        if not target:
            return "Ответь на сообщение нарушителя: варн [причина]"
        if target["rank"] >= actor["rank"] and not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Нельзя выдать варн модератору своего или старшего ранга."
        target["warns"] = target.get("warns", 0) + 1
        max_w = cfg.get("max_warns", 3)
        if target["warns"] >= max_w:
            target["warns"] = 0
            db_sync.save_member(target)
            rb = pg_call("banChatMember", {"chat_id": chat_id, "user_id": target["user_id"]})
            if not rb.get("ok"):
                rb = pg_call("kickChatMember", {"chat_id": chat_id, "user_id": target["user_id"]})
            extra = "" if rb.get("ok") else f" (не смог забанить: {rb.get('description', 'нет прав админа')})"
            return f"🚫 {target['first_name']} получил последний варн ({max_w}/{max_w}) и забанен!{extra}\nПричина: {reason}"
        db_sync.save_member(target)
        return f"⚠️ {target['first_name']} получил предупреждение ({target['warns']}/{max_w}).\nПричина: {reason}"

    if low.startswith("снять варн") or low.startswith("/unwarn"):
        if actor["rank"] < 1:
            return "⛔ Нужен ранг 1+."
        arg = re.sub(r"^(?:снять варн|/unwarn)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или @username."
        target["warns"] = max(0, target.get("warns", 0) - 1)
        db_sync.save_member(target)
        return f"✅ С участника {target['first_name']} снят 1 варн. Осталось: {target['warns']}/{cfg.get('max_warns', 3)}."

    if low.startswith("мут") or low.startswith("/mute"):
        if actor["rank"] < 2:
            return "⛔ Выдавать мут могут Старшие модераторы (ранг 2+)."
        m_num = re.search(r"\b(\d+)\b", low)
        mins = int(m_num.group(1)) if m_num else 30
        arg_u = re.search(r"(@\w+)", low)
        target = resolve_target(chat_id, arg_u.group(1) if arg_u else "", reply_to)
        if not target:
            return "Ответь на сообщение: мут 30 (в минутах) или напиши мут @username 30"
        if target["rank"] >= actor["rank"] and not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Нельзя замутить старшего по рангу."
        until_ts = int(time.time()) + mins * 60
        res = pg_call("restrictChatMember", {
            "chat_id": chat_id,
            "user_id": target["user_id"],
            "permissions": {
                "can_send_messages": False,
                "can_send_media_messages": False,
                "can_send_polls": False,
                "can_send_other_messages": False
            },
            "can_send_messages": False,
            "until_date": until_ts
        })
        if not res.get("ok"):
            return f"Не удалось выдать мут: {res.get('description', 'назначь @irisl_bot админом с правом блокировки участников')}"
        return f"🔇 {target['first_name']} отправлен в мут на {mins} мин."

    if low.startswith("размут") or low.startswith("/unmute"):
        if actor["rank"] < 2:
            return "⛔ Нужен ранг 2+."
        arg = re.sub(r"^(?:размут|/unmute)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или @username."
        res = pg_call("restrictChatMember", {
            "chat_id": chat_id,
            "user_id": target["user_id"],
            "permissions": {
                "can_send_messages": True,
                "can_send_media_messages": True,
                "can_send_polls": True,
                "can_send_other_messages": True
            },
            "can_send_messages": True
        })
        if not res.get("ok"):
            return f"Ошибка размута: {res.get('description', 'нет прав админа')}"
        return f"🔊 С участника {target['first_name']} снят мут!"

    if low.startswith(("бан", "кик", "/ban", "/kick")):
        if actor["rank"] < 3:
            return "⛔ Банить и кикать могут Зам. админа и выше (ранг 3+)."
        is_kick = low.startswith(("кик", "/kick"))
        arg_u = re.search(r"(@\w+)", low)
        target = resolve_target(chat_id, arg_u.group(1) if arg_u else "", reply_to)
        if not target:
            return "Ответь на сообщение участника или укажи @username."
        if target["rank"] >= actor["rank"] and not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Нельзя забанить старшего по рангу."
        res = pg_call("banChatMember", {"chat_id": chat_id, "user_id": target["user_id"]})
        if not res.get("ok"):
            res = pg_call("kickChatMember", {"chat_id": chat_id, "user_id": target["user_id"]})
        if not res.get("ok"):
            return f"Не удалось забанить/кикнуть: {res.get('description', 'назначь @irisl_bot админом с правом бана')}"
        if is_kick:
            pg_call("unbanChatMember", {"chat_id": chat_id, "user_id": target["user_id"]})
            return f"👢 {target['first_name']} кикнут из чата."
        return f"🔨 {target['first_name']} навсегда забанен в чате!"

    if low.startswith("разбан") or low.startswith("/unban"):
        if actor["rank"] < 3:
            return "⛔ Нужен ранг 3+."
        arg = re.sub(r"^(?:разбан|/unban)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или @username."
        res = pg_call("unbanChatMember", {"chat_id": chat_id, "user_id": target["user_id"]})
        if not res.get("ok"):
            return f"Ошибка разбана: {res.get('description', 'нет прав админа')}"
        return f"🕊 {target['first_name']} разбанен в чате!"

    return None

def handle_moderation(pg_call, chat_id, msg, sender, text, low, reply_to):
    uid = sender["id"]
    actor = db_sync.get_member(chat_id, uid, sender.get("first_name") or "Участник", sender.get("username") or "")
    cfg = db_sync.get_chat_cfg(chat_id)

    if cfg.get("antispam") and actor["rank"] == 0:
        if re.search(r"(?:https?://|t\.me/|peargram\.|@[a-zA-Z0-9_]{4,})", low):
            try:
                pg_call("deleteMessage", {"chat_id": chat_id, "message_id": msg["message_id"]})
                return f"🛡 Антиспам: сообщение от **{actor['first_name']}** удалено (ссылки запрещены)."
            except Exception:
                pass

    if low in ("правила", "/rules"):
        return f"📜 **Правила чата:**\n\n{cfg.get('rules')}"

    if low.startswith("установить правила ") or low.startswith("/setrules "):
        if actor["rank"] < 4:
            return "⛔ Устанавливать правила могут только Администраторы (ранг 4+)."
        new_rules = re.sub(r"^(?:установить правила|/setrules)\s+", "", text, flags=re.IGNORECASE).strip()
        db_sync.update_chat_cfg(chat_id, rules=new_rules)
        return "✅ Новые правила чата сохранены!"

    if low.startswith("приветствие ") or low.startswith("/welcome "):
        if actor["rank"] < 4:
            return "⛔ Менять приветствие могут только Администраторы (ранг 4+)."
        w_txt = re.sub(r"^(?:приветствие|/welcome)\s+", "", text, flags=re.IGNORECASE).strip()
        db_sync.update_chat_cfg(chat_id, welcome_text=w_txt)
        return f"✅ Приветствие обновлено:\n{w_txt}"

    if low in ("+антиспам", "/antispam on"):
        if actor["rank"] < 4:
            return "⛔ Нужен ранг 4+."
        db_sync.update_chat_cfg(chat_id, antispam=True)
        return "🛡 **Антиспам включён!** Ссылки от участников ранга 0 будут удаляться."

    if low in ("-антиспам", "/antispam off"):
        if actor["rank"] < 4:
            return "⛔ Нужен ранг 4+."
        db_sync.update_chat_cfg(chat_id, antispam=False)
        return "🛡 **Антиспам выключен.**"

    if low in ("кто админ", "админы", "модераторы", "/admins", "/staff"):
        members = [m for m in db_sync.list_chat_members(chat_id) if m.get("rank", 0) > 0]
        if not members:
            return "👮 В этом чате пока не назначены модераторы. Назначить: `повысить 4` в ответ на сообщение."
        members.sort(key=lambda x: x["rank"], reverse=True)
        lines = [f"• **{m['first_name']}** — {RANK_NAMES.get(m['rank'], m['rank'])} (ранг {m['rank']})" for m in members]
        return "👮 **Состав администрации чата:**\n\n" + "\n".join(lines)
    if low.startswith(("повысить", "/rank")):
        if not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Назначать и повышать модераторов могут только @anonim и @creator."
        rest = re.sub(r"^(?:повысить|/rank)\s*", "", low).strip()
        m_lvl = re.search(r"\b([1-5])\b", rest)
        lvl = int(m_lvl.group(1)) if m_lvl else 1
        u_arg = re.sub(r"\b[1-5]\b", "", rest).strip()
        target = resolve_target(chat_id, u_arg, reply_to)
        if not target:
            return "Укажи участника реплаем или через `@username`: `повысить 3 @user`"
        target["rank"] = lvl
        db_sync.save_member(target)
        return f"🎖 **{target['first_name']}** назначен на должность: **{RANK_NAMES[lvl]}** (ранг {lvl})!"

    if low.startswith(("понизить", "разжаловать", "снять", "/unrank")):
        if not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Понижать модераторов могут только @anonim и @creator."
        arg = re.sub(r"^(?:понизить|/unrank)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или `@username`."
        if target["rank"] >= actor["rank"] and not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Нельзя понизить старшего по рангу."
        target["rank"] = 0
        db_sync.save_member(target)
        return f"📉 **{target['first_name']}** снят с должности модератора (ранг 0)."

    if low in ("-смс", "удалить", "/del"):
        if actor["rank"] < 1:
            return "⛔ Нужен ранг 1+."
        if reply_to and reply_to.get("message_id"):
            try:
                pg_call("deleteMessage", {"chat_id": chat_id, "message_id": reply_to["message_id"]})
                pg_call("deleteMessage", {"chat_id": chat_id, "message_id": msg["message_id"]})
                return ""
            except Exception as e:
                return f"Не смог удалить (проверь права админа у бота): {e}"
        return "Ответь этой командой на сообщение, которое нужно удалить."

    if low in ("варны", "мои варны", "/warns") or low.startswith("варны "):
        arg = re.sub(r"^(?:варны|мои варны|/warns)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to) or actor
        return f"⚠️ Предупреждения {target['first_name']}: {target.get('warns', 0)}/{cfg.get('max_warns', 3)}"

    if low.startswith("варн") or low.startswith("/warn"):
        if actor["rank"] < 1:
            return "⛔ Выдавать варны могут модераторы (ранг 1+)."
        parts = text.split(None, 2)
        arg_user = parts[1] if len(parts) > 1 and parts[1].startswith("@") else ""
        reason = " ".join(parts[2:]) if arg_user else (" ".join(parts[1:]) if len(parts) > 1 else "Нарушение правил")
        target = resolve_target(chat_id, arg_user, reply_to)
        if not target:
            return "Ответь на сообщение нарушителя: `варн [причина]`"
        if target["rank"] >= actor["rank"] and not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Нельзя выдать варн модератору своего или старшего ранга."
        target["warns"] = target.get("warns", 0) + 1
        max_w = cfg.get("max_warns", 3)
        if target["warns"] >= max_w:
            target["warns"] = 0
            db_sync.save_member(target)
            try:
                pg_call("banChatMember", {"chat_id": chat_id, "user_id": target["user_id"]})
            except Exception:
                pass
            return f"🚫 **{target['first_name']}** получил последний варн ({max_w}/{max_w}) и **забанен**!\nПричина: {reason}"
        db_sync.save_member(target)
        return f"⚠️ **{target['first_name']}** получил предупреждение (**{target['warns']}/{max_w}**).\nПричина: {reason}"

    if low.startswith("снять варн") or low.startswith("/unwarn"):
        if actor["rank"] < 1:
            return "⛔ Нужен ранг 1+."
        arg = re.sub(r"^(?:снять варн|/unwarn)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или `@username`."
        target["warns"] = max(0, target.get("warns", 0) - 1)
        db_sync.save_member(target)
        return f"✅ С участника **{target['first_name']}** снят 1 варн. Осталось: **{target['warns']}/{cfg.get('max_warns', 3)}**."
    if low.startswith("мут") or low.startswith("/mute"):
        if actor["rank"] < 2:
            return "⛔ Выдавать мут могут Старшие модераторы (ранг 2+)."
        m_num = re.search(r"\b(\d+)\b", low)
        mins = int(m_num.group(1)) if m_num else 30
        arg_u = re.search(r"(@\w+)", low)
        target = resolve_target(chat_id, arg_u.group(1) if arg_u else "", reply_to)
        if not target:
            return "Ответь на сообщение: `мут 30` (в минутах)"
        if target["rank"] >= actor["rank"] and not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Нельзя замутить старшего по рангу."
        until_ts = int(time.time()) + mins * 60
        try:
            pg_call("restrictChatMember", {
                "chat_id": chat_id,
                "user_id": target["user_id"],
                "permissions": {"can_send_messages": False},
                "until_date": until_ts
            })
            return f"🔇 **{target['first_name']}** отправлен в мут на **{mins} мин.**"
        except Exception as e:
            return f"Не удалось выдать мут (нужны права админа у бота): {e}"

    if low.startswith("размут") or low.startswith("/unmute"):
        if actor["rank"] < 2:
            return "⛔ Нужен ранг 2+."
        arg = re.sub(r"^(?:размут|/unmute)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или `@username`."
        try:
            pg_call("restrictChatMember", {
                "chat_id": chat_id,
                "user_id": target["user_id"],
                "permissions": {
                    "can_send_messages": True,
                    "can_send_media_messages": True,
                    "can_send_other_messages": True
                }
            })
            return f"🔊 С участника **{target['first_name']}** снят мут!"
        except Exception as e:
            return f"Ошибка размута: {e}"

    if low.startswith("бан") or low.startswith("кик") or low.startswith("/ban") or low.startswith("/kick"):
        if actor["rank"] < 3:
            return "⛔ Банить и кикать могут Зам. админа и выше (ранг 3+)."
        is_kick = low.startswith("кик") or low.startswith("/kick")
        arg_u = re.search(r"(@\w+)", low)
        target = resolve_target(chat_id, arg_u.group(1) if arg_u else "", reply_to)
        if not target:
            return "Ответь на сообщение участника или укажи `@username`."
        if target["rank"] >= actor["rank"] and not db_sync.is_creator(uid, sender.get("username") or ""):
            return "⛔ Нельзя забанить старшего по рангу."
        try:
            pg_call("banChatMember", {"chat_id": chat_id, "user_id": target["user_id"]})
            if is_kick:
                pg_call("unbanChatMember", {"chat_id": chat_id, "user_id": target["user_id"]})
                return f"👢 **{target['first_name']}** кикнут из чата."
            return f"🔨 **{target['first_name']}** навсегда забанен в чате!"
        except Exception as e:
            return f"Ошибка бана/кика (проверь права админа у бота): {e}"

    if low.startswith("разбан") or low.startswith("/unban"):
        if actor["rank"] < 3:
            return "⛔ Нужен ранг 3+."
        arg = re.sub(r"^(?:разбан|/unban)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или `@username`."
        try:
            pg_call("unbanChatMember", {"chat_id": chat_id, "user_id": target["user_id"]})
            return f"🕊 **{target['first_name']}** разбанен в чате!"
        except Exception as e:
            return f"Ошибка разбана: {e}"

    return None

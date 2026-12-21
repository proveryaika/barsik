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

def safe_delete(pg_call, chat_id, msg_id):
    if not msg_id:
        return {"ok": False}
    cands = [chat_id]
    try:
        ci = int(chat_id)
        if ci < -1000000000000:
            raw_id = abs(ci) - 1000000000000
            cands.extend([raw_id, -raw_id])
        elif ci < 0:
            cands.append(abs(ci))
    except Exception:
        pass
    last_r = {"ok": False}
    for c in cands:
        r = pg_call("deleteMessage", {"chat_id": c, "message_id": msg_id})
        if r.get("ok"):
            return r
        last_r = r
    return last_r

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
    now = time.time()
    is_boss = db_sync.is_creator(uid, sender.get("username") or "")

    mid_cur = msg.get("message_id") or msg.get("id")
    if not is_boss and (actor.get("is_banned") or now < float(actor.get("muted_until") or 0) or now < float(actor.get("frozen_until") or 0)):
        r_del = safe_delete(pg_call, chat_id, mid_cur)
        print("DEL_MUTE:", chat_id, uid, r_del, flush=True)
        return ""

    bad_words = db_sync.load_cache().get("bad_words", [])
    if not is_boss and bad_words and any(bw in low for bw in bad_words):
        safe_delete(pg_call, chat_id, mid_cur)
        return ""

    if not is_boss and actor["rank"] == 0:
        if cfg.get("locked"):
            safe_delete(pg_call, chat_id, mid_cur)
            return ""
        if cfg.get("antispam") and re.search(r"(?:https?://|t\.me/|peargram\.|@[a-zA-Z0-9_]{4,})", low):
            safe_delete(pg_call, chat_id, mid_cur)
            return f"🛡 Антиспам: сообщение от {actor['first_name']} удалено (ссылки запрещены)."

    if low in ("правила", "/rules"):
        return f"📜 Правила чата:\n\n{cfg.get('rules')}"

    if low.startswith("установить правила ") or low.startswith("/setrules "):
        if actor["rank"] < 4 and not is_boss:
            return "⛔ Устанавливать правила могут только Администраторы (ранг 4+)."
        new_rules = re.sub(r"^(?:установить правила|/setrules)\s+", "", text, flags=re.IGNORECASE).strip()
        db_sync.update_chat_cfg(chat_id, rules=new_rules)
        return "✅ Новые правила чата сохранены!"

    if low.startswith("приветствие ") or low.startswith("/welcome "):
        if actor["rank"] < 4 and not is_boss:
            return "⛔ Менять приветствие могут только Администраторы (ранг 4+)."
        w_txt = re.sub(r"^(?:приветствие|/welcome)\s+", "", text, flags=re.IGNORECASE).strip()
        db_sync.update_chat_cfg(chat_id, welcome_text=w_txt)
        return f"✅ Приветствие обновлено:\n{w_txt}"

    if low in ("+антиспам", "/antispam on"):
        if actor["rank"] < 4 and not is_boss:
            return "⛔ Нужен ранг 4+."
        db_sync.update_chat_cfg(chat_id, antispam=True)
        return "🛡 Антиспам включён! Ссылки от участников ранга 0 будут удаляться."

    if low in ("-антиспам", "/antispam off"):
        if actor["rank"] < 4 and not is_boss:
            return "⛔ Нужен ранг 4+."
        db_sync.update_chat_cfg(chat_id, antispam=False)
        return "🛡 Антиспам выключен."

    if low in ("закрыть чат", "/lockchat"):
        if actor["rank"] < 4 and not is_boss:
            return "⛔ Закрывать чат могут только Администраторы (ранг 4+)."
        db_sync.update_chat_cfg(chat_id, locked=True)
        return "🔒 Чат закрыт! Писать могут только модераторы и админы."

    if low in ("открыть чат", "/unlockchat"):
        if actor["rank"] < 4 and not is_boss:
            return "⛔ Открывать чат могут только Администраторы (ранг 4+)."
        db_sync.update_chat_cfg(chat_id, locked=False)
        return "🔓 Чат открыт! Участники снова могут писать."

    if low in ("кто админ", "админы", "модераторы", "/admins", "/staff"):
        members = [m for m in db_sync.list_chat_members(chat_id) if m.get("rank", 0) > 0]
        if not members:
            return "👮 В этом чате пока не назначены модераторы. Назначить: повысить 4 в ответ на сообщение."
        members.sort(key=lambda x: x["rank"], reverse=True)
        lines = [f"• {m['first_name']} — {RANK_NAMES.get(m['rank'], m['rank'])} (ранг {m['rank']})" for m in members]
        return "👮 Состав администрации чата:\n\n" + "\n".join(lines)

    if low.startswith(("повысить", "/rank")):
        if not is_boss:
            return "⛔ Назначать и повышать модераторов могут только @anonim и @creator."
        rest = re.sub(r"^(?:повысить|/rank)\s*", "", low).strip()
        m_lvl = re.search(r"\b([1-5])\b", rest)
        lvl = int(m_lvl.group(1)) if m_lvl else 1
        u_arg = re.sub(r"\b[1-5]\b", "", rest).strip()
        target = resolve_target(chat_id, u_arg, reply_to)
        if not target:
            return "Укажи участника реплаем или через @username: повысить 3 @user"
        target["rank"] = lvl
        db_sync.save_member(target)
        return f"🎖 {target['first_name']} назначен на должность: {RANK_NAMES[lvl]} (ранг {lvl})!"

    if low.startswith(("понизить", "разжаловать", "снять", "/unrank")):
        if not is_boss:
            return "⛔ Понижать модераторов могут только @anonim и @creator."
        arg = re.sub(r"^(?:понизить|разжаловать|снять|/unrank)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или @username."
        target["rank"] = 0
        db_sync.save_member(target)
        return f"📉 {target['first_name']} снят с должности модератора (ранг 0)."
    if low in ("-смс", "удалить", "/del"):
        if actor["rank"] < 1 and not is_boss:
            return "⛔ Нужен ранг 1+."
        if reply_to and (reply_to.get("message_id") or reply_to.get("id")):
            safe_delete(pg_call, chat_id, reply_to.get("message_id") or reply_to.get("id"))
            safe_delete(pg_call, chat_id, mid_cur)
            return ""
        return "Ответь этой командой на сообщение, которое нужно удалить."

    if low in ("варны", "мои варны", "/warns") or low.startswith("варны "):
        arg = re.sub(r"^(?:варны|мои варны|/warns)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to) or actor
        return f"⚠️ Предупреждения {target['first_name']}: {target.get('warns', 0)}/{cfg.get('max_warns', 3)}"

    if low.startswith("варн") or low.startswith("/warn"):
        if actor["rank"] < 1 and not is_boss:
            return "⛔ Выдавать варны могут модераторы (ранг 1+)."
        parts = text.split(None, 2)
        arg_user = parts[1] if len(parts) > 1 and parts[1].startswith("@") else ""
        reason = " ".join(parts[2:]) if arg_user else (" ".join(parts[1:]) if len(parts) > 1 else "Нарушение правил")
        target = resolve_target(chat_id, arg_user, reply_to)
        if not target:
            return "Ответь на сообщение нарушителя: варн [причина]"
        if target["rank"] >= actor["rank"] and not is_boss:
            return "⛔ Нельзя выдать варн модератору своего или старшего ранга."
        if target.get("shield") and not is_boss:
            return f"🛡 У {target['first_name']} стоит щит создателя!"
        target["warns"] = target.get("warns", 0) + 1
        max_w = cfg.get("max_warns", 3)
        if target["warns"] >= max_w:
            target["warns"] = 0
            target["is_banned"] = True
            db_sync.save_member(target)
            return f"🚫 {target['first_name']} получил последний варн ({max_w}/{max_w}) и забанен!\nПричина: {reason}"
        db_sync.save_member(target)
        return f"⚠️ {target['first_name']} получил предупреждение ({target['warns']}/{max_w}).\nПричина: {reason}"

    if low.startswith("снять варн") or low.startswith("/unwarn"):
        if actor["rank"] < 1 and not is_boss:
            return "⛔ Нужен ранг 1+."
        arg = re.sub(r"^(?:снять варн|/unwarn)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или @username."
        target["warns"] = max(0, target.get("warns", 0) - 1)
        db_sync.save_member(target)
        return f"✅ С участника {target['first_name']} снят 1 варн. Осталось: {target['warns']}/{cfg.get('max_warns', 3)}."

    if low in ("муты", "список мутов", "/mutes"):
        muted = [m for m in db_sync.list_chat_members(chat_id) if now < float(m.get("muted_until", 0))]
        if not muted:
            return "🔊 В муте сейчас никого нет."
        lines = [f"• {m['first_name']} — осталось {max(1, int((float(m['muted_until']) - now) // 60))} мин." for m in muted]
        return "🔇 Участники в муте:\n\n" + "\n".join(lines)

    if low.startswith("мут") or low.startswith("/mute"):
        if actor["rank"] < 2 and not is_boss:
            return "⛔ Выдавать мут могут Старшие модераторы (ранг 2+)."
        m_num = re.search(r"\b(\d+)\b", low)
        mins = int(m_num.group(1)) if m_num else 30
        arg_u = re.search(r"(@\w+)", low)
        target = resolve_target(chat_id, arg_u.group(1) if arg_u else "", reply_to)
        if not target:
            return "Ответь на сообщение: мут 30 (в минутах) или напиши мут @username 30"
        if target["rank"] >= actor["rank"] and not is_boss:
            return "⛔ Нельзя замутить старшего по рангу."
        if target.get("shield") and not is_boss:
            return f"🛡 У {target['first_name']} стоит щит создателя!"
        target["muted_until"] = now + mins * 60
        db_sync.save_member(target)
        return f"🔇 {target['first_name']} отправлен в мут на {mins} мин. (любые его сообщения будут удаляться)."

    if low.startswith("размут") or low.startswith("/unmute"):
        if actor["rank"] < 2 and not is_boss:
            return "⛔ Нужен ранг 2+."
        arg = re.sub(r"^(?:размут|/unmute)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или @username."
        target["muted_until"] = 0
        db_sync.save_member(target)
        return f"🔊 С участника {target['first_name']} снят мут!"

    if low in ("банлист", "забаненные", "/banlist"):
        banned = [m for m in db_sync.list_chat_members(chat_id) if m.get("is_banned")]
        if not banned:
            return "🕊 Бан-лист чата пуст."
        return "🚫 Забаненные участники:\n\n" + "\n".join(f"• {m['first_name']}" for m in banned)

    if low.startswith(("бан", "кик", "/ban", "/kick")):
        if actor["rank"] < 3 and not is_boss:
            return "⛔ Банить могут Зам. админа и выше (ранг 3+)."
        arg_u = re.search(r"(@\w+)", low)
        target = resolve_target(chat_id, arg_u.group(1) if arg_u else "", reply_to)
        if not target:
            return "Ответь на сообщение участника или укажи @username."
        if target["rank"] >= actor["rank"] and not is_boss:
            return "⛔ Нельзя забанить старшего по рангу."
        if target.get("shield") and not is_boss:
            return f"🛡 У {target['first_name']} стоит щит создателя!"
        target["is_banned"] = True
        db_sync.save_member(target)
        return f"🔨 {target['first_name']} забанен в чате (все его сообщения будут автоматически удаляться)!"

    if low.startswith("разбан") or low.startswith("/unban"):
        if actor["rank"] < 3 and not is_boss:
            return "⛔ Нужен ранг 3+."
        arg = re.sub(r"^(?:разбан|/unban)\s*", "", low).strip()
        target = resolve_target(chat_id, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или @username."
        target["is_banned"] = False
        target["warns"] = 0
        db_sync.save_member(target)
        return f"🕊 {target['first_name']} разбанен в чате!"

    return None

import re, time, random
import db_sync, mod_commands

ACTIVE_CHECKS = {}

ANONIM_VIP_HELP = (
    "👑 Эксклюзивные команды создателя (только для @anonim):\n"
    "• /v @user [репа | ириски | сообщения] [число] — выдать (или реплаем)\n"
    "• /unv @user [репа | ириски | сообщения] [число] — списать (или реплаем)\n"
    "• /say [текст] — написать в чат от имени бота (только в ЛС)\n"
    "• /rain [сумма] — раздать ириски всем участникам чата\n"
    "• чек [сумма] — создать чек с кнопкой «Забрать» в чате\n"
    "• /wipe @user — полностью обнулить профиль и клан игрока\n"
    "• /shield @user — включить или снять иммунитет от модеров\n"
    "• /freeze @user [мин] и /unfreeze @user — тихая очистка сообщений без уведомления\n"
    "• /nuke [число] — удалить последние N сообщений в чате\n"
    "• /godduel — 100% победа в дуэлях (вкл/выкл)\n"
    "• /godcasino — 100% выигрыш в казино и кубике (вкл/выкл)\n"
    "• /resetrob @user — сбросить 10-часовой таймер ограблений\n"
    "• /resetfarm @user — сбросить 4-часовой таймер фермы\n"
    "• /spyall — пересылка всех сообщений из чата тебе в ЛС (вкл/выкл)\n• /logs — пересылка всех действий модеров тебе в ЛС (вкл/выкл)\n"
    "• повысить [1-5] / понизить — назначить или снять ранг модератора\n"
    "• /setdbkey [ключ] — подключить ключ API Supabase"
)

def is_anonim(sender):
    uid = str(sender.get("id") or "")
    uname = (sender.get("username") or "").lstrip("@").lower()
    return uid == "1780243353" or uname == "anonim"

def claim_check(chat_id, user_dict, chk_id):
    chk = ACTIVE_CHECKS.get(chk_id)
    if not chk:
        return "⏳ Этот чек уже забрали!", True
    ACTIVE_CHECKS.pop(chk_id, None)
    amt = int(chk["amount"])
    winner = db_sync.get_member(chat_id, user_dict["id"], user_dict.get("first_name") or "Участник", user_dict.get("username") or "")
    winner["iris"] = int(winner.get("iris", 0)) + amt
    db_sync.save_member(winner)
    uname = (winner.get("username") or "").strip().lstrip("@")
    who = f"@{uname}" if uname else winner["first_name"]
    return f"🍬 {who} первым активировал чек и забрал +{amt} ирисок 🍬! (В мешке: {winner['iris']} 🍬)", False

def handle_vip(pg_call, chat_id, msg, sender, text, low, reply_to):
    if not is_anonim(sender):
        return None

    db = db_sync.load_cache()
    is_dm = int(chat_id) > 0
    target_chat = int(db.get("last_group_id") or 0) if is_dm else int(chat_id)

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

    if re.match(r"^/spyall(?:@irisl_bot)?(?:\s|$)", low):
        cur_sp = bool(db.get("spy_all", True))
        db["spy_all"] = not cur_sp
        db_sync.save_cache(db)
        return f"📡 Пересылка всех сообщений из чата в ЛС: {'ВКЛЮЧЕНА ✅' if db['spy_all'] else 'ВЫКЛЮЧЕНА 💤'}"

    if re.match(r"^/logs(?:@irisl_bot)?(?:\s|$)", low):
        cur_logs = bool(db.get("vip_logs", False))
        db["vip_logs"] = not cur_logs
        db_sync.save_cache(db)
        return f"📋 Логи модерации в ЛС: {'ВКЛЮЧЕНЫ ✅' if db['vip_logs'] else 'ВЫКЛЮЧЕНЫ 💤'}"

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
        target["frozen_until"] = time.time() + mins * 60
        db_sync.save_member(target)
        return f"❄️ {target['first_name']} тихо заморожен на {mins} мин." if is_dm else ""

    if re.match(r"^/godduel(?:@irisl_bot)?(?:\s|$)", low):
        cur_gd = bool(db.get("anonim_godduel", False))
        db["anonim_godduel"] = not cur_gd
        db_sync.save_cache(db)
        if not is_dm:
            mod_commands.safe_delete(pg_call, chat_id, msg.get("message_id") or msg.get("id"))
        res_msg = f"⚔️ Режим 100% победы в дуэлях: {'ВКЛЮЧЁН ✅' if db['anonim_godduel'] else 'ВЫКЛЮЧЕН 💤'}"
        return res_msg if is_dm else ""

    if re.match(r"^/godcasino(?:@irisl_bot)?(?:\s|$)", low):
        cur_gc = bool(db.get("anonim_godcasino", False))
        db["anonim_godcasino"] = not cur_gc
        db_sync.save_cache(db)
        if not is_dm:
            mod_commands.safe_delete(pg_call, chat_id, msg.get("message_id") or msg.get("id"))
        res_msg = f"🎰 Режим 100% выигрыша в казино и кубике: {'ВКЛЮЧЁН ✅' if db['anonim_godcasino'] else 'ВЫКЛЮЧЕН 💤'}"
        return res_msg if is_dm else ""

    if re.match(r"^/resetrob(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        arg = re.sub(r"^/resetrob(?:@irisl_bot)?\s*", "", low).strip()
        target = mod_commands.resolve_target(target_chat, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или @username: /resetrob @user"
        target["last_rob"] = 0
        db_sync.save_member(target)
        return f"🥷 Таймер ограблений для {target['first_name']} сброшен!"

    if re.match(r"^/resetfarm(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        arg = re.sub(r"^/resetfarm(?:@irisl_bot)?\s*", "", low).strip()
        target = mod_commands.resolve_target(target_chat, arg, reply_to)
        if not target:
            return "Укажи участника реплаем или @username: /resetfarm @user"
        target["last_farm"] = 0
        db_sync.save_member(target)
        return f"🌾 Таймер фермы для {target['first_name']} сброшен!"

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
        end_id = max(1, cur_mid - cnt - (0 if is_dm else 1))
        for mid_i in range(cur_mid, end_id, -1):
            r = mod_commands.safe_delete(pg_call, target_chat, mid_i)
            if r.get("ok"):
                deleted += 1
        if is_dm:
            return f"💥 Зачистка выполнена! Удалено сообщений: {deleted}"
        pg_call("sendMessage", {"chat_id": target_chat, "text": f"💥 Чат зачищен (удалено сообщений: {deleted})."})
        return ""

    # Чек с кнопкой «Забрать» — создание доступно только @anonim
    if re.match(r"^(?:/check|чек)(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        m_num = re.search(r"\b(\d+)\b", low)
        if not m_num:
            return "Укажи сумму чека: чек 500"
        amt = int(m_num.group(1))
        if amt <= 0:
            return "Сумма чека должна быть больше 0."
        chk_id = f"{int(time.time() * 100) % 1000000}_{random.randint(10, 99)}"
        ACTIVE_CHECKS[chk_id] = {"amount": amt, "chat_id": target_chat}
        payload_chk = {
            "chat_id": target_chat,
            "text": f"🎫 Чек на {amt} ирисок 🍬!\nКто первый нажмёт кнопку ниже — заберёт всю сумму:",
            "reply_markup": {
                "inline_keyboard": [[{"text": f"🍬 Забрать {amt} ирисок", "callback_data": f"chk|{chk_id}"}]]
            }
        }
        pg_call("sendMessage", payload_chk)
        return f"✅ Чек на {amt} 🍬 отправлен в чат!" if is_dm else ""

    return None

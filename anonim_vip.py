import re, time, random
import db_sync, mod_commands

ACTIVE_CHECKS = {}

ANONIM_VIP_HELP = (
    "👑 Эксклюзивные команды создателя (только для @anonim):\n"
    "• /v @user [репа | ириски | сообщения] [число] — выдать (или реплаем)\n"
    "• /unv @user [репа | ириски | сообщения] [число] — списать (или реплаем)\n"
    "• /say [текст] — написать в чат от имени бота (только в ЛС)\n"
    "• /rain [сумма] — раздать ириски всем участникам чата\n"
    "• /tax [процент] — собрать налог в ирисках со всего чата в свой мешок\n"
    "• чек [сумма] — создать чек с кнопкой «Забрать» в чате\n"
    "• /wipe @user — полностью обнулить профиль и клан игрока\n"
    "• /swap @user1 @user2 — поменять местами ириски и репутацию двух игроков\n"
    "• /title @user [статус] — выдать уникальный статус в профиль кто я\n"
    "• /shield @user — включить или снять иммунитет от модеров\n"
    "• /freeze @user [мин] и /unfreeze @user — тихая заморозка без уведомления\n"
    "• /nuke [число] — удалить последние N сообщений в чате\n"
    "• /godduel — 100% победа в дуэлях (вкл/выкл)\n"
    "• /godcasino — 100% выигрыш в казино и кубике (вкл/выкл)\n"
    "• /resetrob @user — сбросить 10-часовой таймер ограблений\n"
    "• /resetfarm @user — сбросить 4-часовой таймер фермы\n"
    "• /clanset [название] [уровень | казна] [число] — изменить уровень/казну клана\n"
    "• /marryforce @user1 @user2 и /divorceforce @user — принудительный брак/развод\n"
    "• /filter [слово] и /unfilter [слово] — чёрный список слов в чате\n"
    "• /muteall и /unmuteall — общий режим тишины в чате\n"
    "• /unbanall — снять все баны, муты и заморозки в чате\n"
    "• /clearwarns @user — обнулить все предупреждения игрока\n"
    "• /spyall — пересылка всех сообщений из чата в ЛС (вкл/выкл)\n"
    "• /logs — пересылка всех действий модеров в ЛС (вкл/выкл)\n"
    "• /stats_admin — системная статистика базы и кланов\n"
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

    if re.match(r"^/tax(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        m_num = re.search(r"\b(\d+)\b", low)
        pct = max(1, min(90, int(m_num.group(1)) if m_num else 15))
        total_tax = 0
        for m in db_sync.list_chat_members(target_chat):
            if str(m["user_id"]) == "1780243353":
                continue
            cur_i = int(m.get("iris", 0))
            cut = int(cur_i * pct / 100)
            if cut > 0:
                m["iris"] = cur_i - cut
                total_tax += cut
                db["members"][f"{target_chat}:{m['user_id']}"] = m
        me_a = db_sync.get_member(target_chat, 1780243353, "anonim", "anonim")
        me_a["iris"] = int(me_a.get("iris", 0)) + total_tax
        db["members"][f"{target_chat}:1780243353"] = me_a
        db_sync.save_cache(db)
        return f"💸 Налог {pct}% собран! В твой мешок зачислено +{total_tax} ирисок 🍬."

    if re.match(r"^/clanset(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        parts = text.split()
        if len(parts) < 4:
            return "Формат: /clanset Название [уровень | казна] 10"
        val = int(re.sub(r"[^\d]", "", parts[-1]) or 0)
        mode = parts[-2].lower()
        cname = " ".join(parts[1:-2]).strip().lower()
        cobj = db.get("clans", {}).get(str(target_chat), {}).get(cname)
        if not cobj:
            return f"Клан «{cname}» не найден."
        if mode.startswith("ур"):
            cobj["level"] = max(1, val)
        else:
            cobj["treasury"] = max(0, val)
        db_sync.save_cache(db)
        return f"🏰 Клан «{cobj['name']}» обновлён: Ур. {cobj.get('level', 1)}, Казна: {cobj.get('treasury', 0)} 🍬."

    if re.match(r"^/marryforce(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        toks = text.split()[1:]
        if len(toks) < 2:
            return "Формат: /marryforce @user1 @user2"
        u1 = mod_commands.resolve_target(target_chat, toks[0], {})
        u2 = mod_commands.resolve_target(target_chat, toks[1], {})
        if not u1 or not u2:
            return "Не нашёл одного из участников."
        now_t = int(time.time())
        u1["partner_id"] = u2["user_id"]; u1["partner_name"] = u2["first_name"]; u1["married_at"] = now_t
        u2["partner_id"] = u1["user_id"]; u2["partner_name"] = u1["first_name"]; u2["married_at"] = now_t
        db_sync.save_member(u1); db_sync.save_member(u2)
        return f"💍 Принудительный брак заключён: {u1['first_name']} + {u2['first_name']}!"

    if re.match(r"^/divorceforce(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        arg = re.sub(r"^/divorceforce(?:@irisl_bot)?\s*", "", low).strip()
        u1 = mod_commands.resolve_target(target_chat, arg, reply_to)
        if not u1 or not u1.get("partner_id"):
            return "Участник не найден или не в браке."
        u2 = db_sync.get_member(target_chat, u1["partner_id"], u1.get("partner_name", ""))
        u1["partner_id"] = None; u1["partner_name"] = ""
        u2["partner_id"] = None; u2["partner_name"] = ""
        db_sync.save_member(u1); db_sync.save_member(u2)
        return f"💔 Брак {u1['first_name']} и {u2['first_name']} принудительно расторгнут."

    if re.match(r"^/filter(?:@irisl_bot)?(?:\s|$)", low):
        w = re.sub(r"^/filter(?:@irisl_bot)?\s*", "", low).strip()
        if not w:
            return "Формат: /filter запрещённое_слово"
        fl = db.setdefault("bad_words", [])
        if w not in fl:
            fl.append(w)
            db_sync.save_cache(db)
        return f"🚫 Слово «{w}» добавлено в авто-фильтр ({len(fl)} слов)."

    if re.match(r"^/unfilter(?:@irisl_bot)?(?:\s|$)", low):
        w = re.sub(r"^/unfilter(?:@irisl_bot)?\s*", "", low).strip()
        fl = db.setdefault("bad_words", [])
        if w in fl:
            fl.remove(w)
            db_sync.save_cache(db)
        return f"✅ Слово «{w}» убрано из фильтра."

    if re.match(r"^/title(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        parts = text.split(None, 2)
        if len(parts) < 3:
            return "Формат: /title @user Легенда"
        u1 = mod_commands.resolve_target(target_chat, parts[1], reply_to)
        if not u1:
            return "Участник не найден."
        u1["vip_title"] = parts[2].strip()[:35]
        db_sync.save_member(u1)
        return f"👑 Статус для {u1['first_name']} установлен: {u1['vip_title']}"

    if re.match(r"^/swap(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        toks = text.split()[1:]
        if len(toks) < 2:
            return "Формат: /swap @user1 @user2"
        u1 = mod_commands.resolve_target(target_chat, toks[0], {})
        u2 = mod_commands.resolve_target(target_chat, toks[1], {})
        if not u1 or not u2:
            return "Участники не найдены."
        u1["iris"], u2["iris"] = int(u2.get("iris", 0)), int(u1.get("iris", 0))
        u1["rep"], u2["rep"] = int(u2.get("rep", 0)), int(u1.get("rep", 0))
        db_sync.save_member(u1); db_sync.save_member(u2)
        return f"🔄 Балансы и репутация {u1['first_name']} и {u2['first_name']} поменялись местами!"

    if re.match(r"^/unbanall(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        for m in db_sync.list_chat_members(target_chat):
            m["is_banned"] = False; m["muted_until"] = 0; m["frozen_until"] = 0
            db["members"][f"{target_chat}:{m['user_id']}"] = m
        db_sync.save_cache(db)
        return "🕊 Все баны, муты и заморозки в чате сняты!"

    if re.match(r"^/clearwarns(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        arg = re.sub(r"^/clearwarns(?:@irisl_bot)?\s*", "", low).strip()
        u1 = mod_commands.resolve_target(target_chat, arg, reply_to)
        if not u1:
            return "Укажи участника: /clearwarns @user"
        u1["warns"] = 0
        db_sync.save_member(u1)
        return f"✅ Варны {u1['first_name']} полностью обнулены!"

    if re.match(r"^/(?:un)?muteall(?:@irisl_bot)?(?:\s|$)", low):
        if not target_chat:
            return "Нет активного чата."
        is_un = low.startswith("/unmuteall")
        db_sync.update_chat_cfg(target_chat, locked=(not is_un))
        return "🔓 Общий режим тишины снят!" if is_un else "🔒 Включён общий режим тишины (писать может только @anonim)."

    if re.match(r"^/stats_admin(?:@irisl_bot)?(?:\s|$)", low):
        tot_u = len(db.get("members", {}))
        tot_c = sum(len(v) for v in db.get("clans", {}).values())
        return f"📊 Статистика системы:\n• Участников в базе: {tot_u}\n• Кланов: {tot_c}\n• Фильтр слов: {len(db.get('bad_words', []))}"

    return None

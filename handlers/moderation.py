from aiogram import Router, types
from aiogram.filters import Command
from aiogram.types import ChatPermissions
import sqlite3
import re
from datetime import datetime, timedelta

router = Router()

# Инициализация БД
def init_db():
    db = sqlite3.connect("moderation.db")
    cur = db.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER,
            chat_id INTEGER,
            level INTEGER DEFAULT 0,
            warns INTEGER DEFAULT 0,
            muted_until TIMESTAMP,
            PRIMARY KEY (user_id, chat_id)
        )
    """)
    db.commit()
    db.close()

init_db()

# Проверка прав
async def get_user_level(user_id: int, chat_id: int) -> int:
    db = sqlite3.connect("moderation.db")
    cur = db.cursor()
    cur.execute("SELECT level FROM users WHERE user_id=? AND chat_id=?", (user_id, chat_id))
    row = cur.fetchone()
    db.close()
    return row[0] if row else 0

# ------------------------------------------------------------
# КОМАНДЫ МОДЕРАЦИИ
# ------------------------------------------------------------

@router.message(Command("ban"))
async def cmd_ban(message: types.Message):
    if message.reply_to_message is None:
        await message.reply("❌ Ответь на сообщение пользователя, которого хочешь забанить.")
        return

    user_level = await get_user_level(message.from_user.id, message.chat.id)
    if user_level < 2:
        await message.reply("⛔ У тебя нет прав на бан.")
        return

    target = message.reply_to_message.from_user
    reason = message.text.replace("/ban", "").strip() or "Без причины"

    try:
        await message.chat.ban_sender_chat(target.id)
        await message.reply(f"🔨 **Забанен:** {target.full_name}\n📋 **Причина:** {reason}")
    except Exception as e:
        await message.reply(f"❌ Ошибка: {e}")

@router.message(Command("kick"))
async def cmd_kick(message: types.Message):
    if message.reply_to_message is None:
        await message.reply("❌ Ответь на сообщение пользователя, которого хочешь выгнать.")
        return

    user_level = await get_user_level(message.from_user.id, message.chat.id)
    if user_level < 1:
        await message.reply("⛔ У тебя нет прав на кик.")
        return

    target = message.reply_to_message.from_user
    reason = message.text.replace("/kick", "").strip() or "Без причины"

    try:
        await message.chat.ban_sender_chat(target.id)
        await message.chat.unban_sender_chat(target.id)
        await message.reply(f"👢 **Выгнан:** {target.full_name}\n📋 **Причина:** {reason}")
    except Exception as e:
        await message.reply(f"❌ Ошибка: {e}")

@router.message(Command("mute"))
async def cmd_mute(message: types.Message):
    if message.reply_to_message is None:
        await message.reply("❌ Ответь на сообщение пользователя, которого хочешь замутить.")
        return

    user_level = await get_user_level(message.from_user.id, message.chat.id)
    if user_level < 1:
        await message.reply("⛔ У тебя нет прав на мут.")
        return

    args = message.text.split()
    if len(args) < 2:
        await message.reply("❌ Укажи время: `/mute 10m спам`")
        return

    time_str = args[1]
    reason = " ".join(args[2:]) or "Без причины"

    # Парсинг времени
    match = re.match(r"(\d+)([mhd])", time_str)
    if not match:
        await message.reply("❌ Неверный формат. Пример: 10m, 2h, 1d")
        return

    value, unit = int(match[1]), match[2]
    delta = {"m": timedelta(minutes=value), "h": timedelta(hours=value), "d": timedelta(days=value)}[unit]
    until = datetime.now() + delta

    target = message.reply_to_message.from_user

    try:
        await message.chat.restrict(
            target.id,
            ChatPermissions(can_send_messages=False),
            until_date=until
        )
        await message.reply(
            f"🔇 **Замучен:** {target.full_name}\n"
            f"⏱️ **Время:** {time_str}\n"
            f"📋 **Причина:** {reason}"
        )
    except Exception as e:
        await message.reply(f"❌ Ошибка: {e}")

@router.message(Command("unmute"))
async def cmd_unmute(message: types.Message):
    if message.reply_to_message is None:
        await message.reply("❌ Ответь на сообщение пользователя, которого хочешь размутить.")
        return

    user_level = await get_user_level(message.from_user.id, message.chat.id)
    if user_level < 1:
        await message.reply("⛔ У тебя нет прав на размут.")
        return

    target = message.reply_to_message.from_user

    try:
        await message.chat.restrict(
            target.id,
            ChatPermissions(can_send_messages=True, can_send_media_messages=True)
        )
        await message.reply(f"🔊 **Размучен:** {target.full_name}")
    except Exception as e:
        await message.reply(f"❌ Ошибка: {e}")

@router.message(Command("warn"))
async def cmd_warn(message: types.Message):
    if message.reply_to_message is None:
        await message.reply("❌ Ответь на сообщение пользователя, которого хочешь предупредить.")
        return

    user_level = await get_user_level(message.from_user.id, message.chat.id)
    if user_level < 1:
        await message.reply("⛔ У тебя нет прав на варны.")
        return

    target = message.reply_to_message.from_user
    reason = message.text.replace("/warn", "").strip() or "Без причины"

    db = sqlite3.connect("moderation.db")
    cur = db.cursor()
    cur.execute("""
        INSERT INTO users (user_id, chat_id, warns)
        VALUES (?, ?, 1)
        ON CONFLICT(user_id, chat_id) DO UPDATE SET warns = warns + 1
    """, (target.id, message.chat.id))
    db.commit()
    cur.execute("SELECT warns FROM users WHERE user_id=? AND chat_id=?", (target.id, message.chat.id))
    warns = cur.fetchone()[0]
    db.close()

    await message.reply(f"⚠️ **Предупреждение {target.full_name}**\n📋 **Причина:** {reason}\n⚠️ **Всего варнов:** {warns}")

@router.message(Command("warns"))
async def cmd_warns(message: types.Message):
    target = message.reply_to_message.from_user if message.reply_to_message else message.from_user

    db = sqlite3.connect("moderation.db")
    cur = db.cursor()
    cur.execute("SELECT warns FROM users WHERE user_id=? AND chat_id=?", (target.id, message.chat.id))
    row = cur.fetchone()
    db.close()

    warns = row[0] if row else 0
    await message.reply(f"📊 У {target.full_name} — **{warns}** предупреждений.")

@router.message(Command("clear"))
async def cmd_clear(message: types.Message):
    user_level = await get_user_level(message.from_user.id, message.chat.id)
    if user_level < 1:
        await message.reply("⛔ У тебя нет прав на очистку.")
        return

    args = message.text.split()
    if len(args) < 2:
        await message.reply("❌ Укажи количество сообщений: `/clear 10`")
        return

    try:
        count = int(args[1]) + 1
        await message.chat.purge(limit=count)
    except:
        await message.reply("❌ Ошибка при очистке.")

@router.message(Command("promote"))
async def cmd_promote(message: types.Message):
    if message.reply_to_message is None:
        await message.reply("❌ Ответь на сообщение пользователя, которого хочешь повысить.")
        return

    user_level = await get_user_level(message.from_user.id, message.chat.id)
    if user_level < 2:
        await message.reply("⛔ Только админ может назначать модеров.")
        return

    target = message.reply_to_message.from_user

    db = sqlite3.connect("moderation.db")
    cur = db.cursor()
    cur.execute("""
        INSERT INTO users (user_id, chat_id, level)
        VALUES (?, ?, 1)
        ON CONFLICT(user_id, chat_id) DO UPDATE SET level = 1
    """, (target.id, message.chat.id))
    db.commit()
    db.close()

    await message.reply(f"👑 {target.full_name} теперь **модератор**!")

@router.message(Command("demote"))
async def cmd_demote(message: types.Message):
    if message.reply_to_message is None:
        await message.reply("❌ Ответь на сообщение пользователя, которого хочешь понизить.")
        return

    user_level = await get_user_level(message.from_user.id, message.chat.id)
    if user_level < 2:
        await message.reply("⛔ Только админ может снимать модеров.")
        return

    target = message.reply_to_message.from_user

    db = sqlite3.connect("moderation.db")
    cur = db.cursor()
    cur.execute("UPDATE users SET level=0 WHERE user_id=? AND chat_id=?", (target.id, message.chat.id))
    db.commit()
    db.close()

    await message.reply(f"⬇️ {target.full_name} больше не модератор.")
@router.message(Command("admins"))
async def cmd_admins(message: types.Message):
    chat_id = message.chat.id
    
    db = sqlite3.connect("moderation.db")
    cur = db.cursor()
    
    # Получаем всех админов (level 2) и модеров (level 1)
    cur.execute("""
        SELECT user_id, level FROM users 
        WHERE chat_id=? AND level > 0 
        ORDER BY level DESC
    """, (chat_id,))
    
    rows = cur.fetchall()
    db.close()
    
    if not rows:
        await message.reply("📋 В этом чате нет назначенных админов или модеров.")
        return
    
    # Собираем информацию о каждом
    admins_list = []
    moders_list = []
    
    for user_id, level in rows:
        try:
            # Пробуем получить информацию о пользователе
            user = await message.bot.get_chat_member(chat_id, user_id)
            name = user.user.full_name
            username = f"@{user.user.username}" if user.user.username else ""
            
            if level == 2:
                admins_list.append(f"👑 {name} {username}")
            else:
                moders_list.append(f"🛡️ {name} {username}")
        except:
            # Если пользователь не найден в чате (покинул или удалён)
            # Удаляем его из БД
            db = sqlite3.connect("moderation.db")
            cur = db.cursor()
            cur.execute("DELETE FROM users WHERE user_id=? AND chat_id=?", (user_id, chat_id))
            db.commit()
            db.close()
    
    # Формируем ответ
    text = "📋 **Администрация чата:**\n\n"
    
    if admins_list:
        text += "**👑 Админы:**\n" + "\n".join(admins_list) + "\n\n"
    
    if moders_list:
        text += "**🛡️ Модеры:**\n" + "\n".join(moders_list)
    
    await message.reply(text)
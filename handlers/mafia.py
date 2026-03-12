from aiogram import Router, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
import random

router = Router()

# Хранилище игр: chat_id -> данные игры
games = {}

# ------------------------------------------------------------
# КОМАНДА /mafia И РЕГИСТРАЦИЯ
# ------------------------------------------------------------
@router.message(Command("mafia"))
async def cmd_mafia(message: types.Message):
    chat_id = message.chat.id

    if chat_id in games:
        await message.answer("🎮 Игра уже запущена в этом чате!")
        return

    games[chat_id] = {
        "players": [],          # список user_id
        "names": {},            # user_id -> имя
        "roles": {},            # user_id -> роль
        "phase": "registration",# registration / night / day
        "alive": [],            # живые игроки
        "mafia": [],            # user_id мафии
        "doctor": None,         # user_id доктора
        "night_kill": None,     # кого мафия хочет убить
        "night_save": None,     # кого доктор лечит
        "vote_kill": {},        # голоса днём: voter -> target
    }

    builder = InlineKeyboardBuilder()
    builder.button(text="🥸 Участвовать", callback_data=f"join_{chat_id}")
    builder.adjust(1)

    await message.answer(
        "🎲 **Мафия**\n\n"
        "Нажми кнопку, чтобы участвовать.\n"
        "Нужно минимум 4 игрока для начала.",
        reply_markup=builder.as_markup()
    )

@router.callback_query(lambda c: c.data.startswith("join_"))
async def join_game(callback: types.CallbackQuery):
    chat_id = callback.message.chat.id
    user_id = callback.from_user.id
    user_name = callback.from_user.full_name

    if chat_id not in games:
        await callback.answer("Игра не найдена. Начни новую командой /mafia", show_alert=True)
        return

    game = games[chat_id]

    if user_id in game["players"]:
        await callback.answer("Ты уже в игре!", show_alert=True)
        return

    game["players"].append(user_id)
    game["names"][user_id] = user_name

    players_list = "\n".join([f"👤 {game['names'][uid]}" for uid in game["players"]])
    await callback.message.edit_text(
        f"🎲 **Мафия**\n\n"
        f"Игроки ({len(game['players'])}):\n{players_list}\n\n"
        f"Ждём ещё... (минимум 4)",
        reply_markup=callback.message.reply_markup
    )

    await callback.answer("Ты в игре!")

    # Если набралось минимум 4 — добавляем кнопку старта
    if len(game["players"]) >= 4 and "start_button" not in game:
        game["start_button"] = True
        builder = InlineKeyboardBuilder()
        builder.button(text="▶️ Начать игру", callback_data=f"start_{chat_id}")
        await callback.message.edit_reply_markup(reply_markup=builder.as_markup())

@router.callback_query(lambda c: c.data.startswith("start_"))
async def start_game(callback: types.CallbackQuery):
    chat_id = callback.message.chat.id
    game = games.get(chat_id)

    if not game:
        await callback.answer("Игра не найдена", show_alert=True)
        return

    if game["phase"] != "registration":
        await callback.answer("Игра уже начата", show_alert=True)
        return

    players = game["players"]
    random.shuffle(players)

    # Определяем количество ролей
    num_players = len(players)
    num_mafia = max(1, num_players // 4)  # 1 мафия на 4 игроков
    num_doctor = 1 if num_players >= 5 else 0  # доктор есть при 5+ игроках

    roles = ["mafia"] * num_mafia + ["doctor"] * num_doctor + ["civilian"] * (num_players - num_mafia - num_doctor)
    random.shuffle(roles)

    # Назначаем роли
    for user_id, role in zip(players, roles):
        game["roles"][user_id] = role
        if role == "mafia":
            game["mafia"].append(user_id)
        elif role == "doctor":
            game["doctor"] = user_id

    game["alive"] = players.copy()
    game["phase"] = "night"

    # Сообщаем роли в личку
    for user_id in players:
        role = game["roles"][user_id]
        role_text = {
            "mafia": "🔪 Ты **мафия**. Ночью убиваешь.",
            "doctor": "💊 Ты **доктор**. Ночью лечишь.",
            "civilian": "👨‍🌾 Ты **мирный**. Днём голосуешь."
        }[role]
        try:
            await callback.bot.send_message(user_id, f"🎭 Твоя роль: {role_text}")
        except:
            pass  # если юзер заблокировал бота

    # Сообщение в чат
    await callback.message.edit_text(
        f"🌙 **Ночь**\n\n"
        f"Мафия выбирает жертву, доктор лечит.\n"
        f"Убивать и лечить — в личке с ботом."
    )

    # Отправляем мафии список живых
    if game["mafia"]:
        alive_list = "\n".join([f"{i+1}. {game['names'][uid]}" for i, uid in enumerate(game["alive"])])
        for mafia_id in game["mafia"]:
            try:
                await callback.bot.send_message(
                    mafia_id,
                    f"🔪 Живые игроки (для убийства):\n{alive_list}\n\n"
                    f"Напиши номер игрока, которого хочешь убить."
                )
            except:
                pass

    # Доктору — список живых
    if game["doctor"]:
        alive_list = "\n".join([f"{i+1}. {game['names'][uid]}" for i, uid in enumerate(game["alive"])])
        try:
            await callback.bot.send_message(
                game["doctor"],
                f"💊 Живые игроки (для лечения):\n{alive_list}\n\n"
                f"Напиши номер игрока, которого хочешь лечить."
            )
        except:
            pass

    await callback.answer()

# ------------------------------------------------------------
# НОЧНЫЕ ДЕЙСТВИЯ (личка)
# ------------------------------------------------------------
@router.message(lambda msg: msg.chat.type == "private")
async def handle_night_action(message: types.Message):
    user_id = message.from_user.id

    # Ищем игру, где этот пользователь жив и сейчас ночь
    game = None
    chat_id = None
    for cid, g in games.items():
        if user_id in g["alive"] and g["phase"] == "night":
            game = g
            chat_id = cid
            break

    if not game:
        return

    try:
        choice = int(message.text.strip()) - 1
        if choice < 0 or choice >= len(game["alive"]):
            await message.answer("❌ Неверный номер. Попробуй снова.")
            return
    except:
        await message.answer("❌ Напиши номер игрока.")
        return

    target_id = game["alive"][choice]

    # Мафия
    if user_id in game["mafia"] and game["night_kill"] is None:
        game["night_kill"] = target_id
        await message.answer(f"🔪 Цель выбрана: {game['names'][target_id]}")

    # Доктор
    if user_id == game["doctor"] and game["night_save"] is None:
        game["night_save"] = target_id
        await message.answer(f"💊 Лечишь: {game['names'][target_id]}")

    # Проверяем, все ли ночные действия сделаны
    all_actions_done = True
    if game["mafia"] and game["night_kill"] is None:
        all_actions_done = False
    if game["doctor"] and game["night_save"] is None:
        all_actions_done = False

    if all_actions_done:
        await resolve_night(chat_id, message.bot)

async def resolve_night(chat_id, bot):
    game = games[chat_id]
    killed = None

    # Если доктор спас того, кого убивали — никто не умирает
    if game["night_kill"] and game["night_kill"] != game["night_save"]:
        killed = game["night_kill"]

    # Убираем убитого
    if killed:
        game["alive"].remove(killed)
        await bot.send_message(chat_id, f"💀 **Убит:** {game['names'][killed]}")

    game["phase"] = "day"
    game["night_kill"] = None
    game["night_save"] = None
    game["vote_kill"] = {}  # словарь: voter -> target

    # Проверяем условия победы
    if len(game["mafia"]) == 0:
        await bot.send_message(chat_id, "👨‍🌾 **Мирные победили!** Мафия уничтожена.")
        del games[chat_id]
        return

    if len(game["mafia"]) >= len([u for u in game["alive"] if u not in game["mafia"]]):
        await bot.send_message(chat_id, "🔪 **Мафия победила!**")
        del games[chat_id]
        return

    # Дневное голосование
    alive_list = "\n".join([f"{i+1}. {game['names'][uid]}" for i, uid in enumerate(game["alive"])])
    await bot.send_message(
        chat_id,
        f"☀️ **День**\n\nЖивые:\n{alive_list}\n\n"
        f"Голосуйте за исключение: напишите номер игрока в чат."
    )

# ------------------------------------------------------------
# ДНЕВНЫЕ ГОЛОСОВАНИЯ (общий чат)
# ------------------------------------------------------------
@router.message()
async def handle_vote(message: types.Message):
    chat_id = message.chat.id
    user_id = message.from_user.id

    # Проверяем, идёт ли игра
    if chat_id not in games:
        return

    game = games[chat_id]



    if game["phase"] != "day":
        return

    try:
        choice = int(message.text.strip()) - 1
        if choice < 0 or choice >= len(game["alive"]):
            await message.reply("❌ Неверный номер.")
            return
    except:
        return

    target_id = game["alive"][choice]
    game["vote_kill"][user_id] = target_id
    await message.reply(f"✅ Голос засчитан за {game['names'][target_id]}")

    # Проверяем, все ли проголосовали
    if len(game["vote_kill"]) >= len(game["alive"]):
        await resolve_day(chat_id, message.bot)

async def resolve_day(chat_id, bot):
    game = games[chat_id]
    votes = {}

    for voter, target in game["vote_kill"].items():
        votes[target] = votes.get(target, 0) + 1

    if not votes:
        await bot.send_message(chat_id, "🤷 Никто не набрал голосов. Никого не казнили.")
    else:
        max_votes = max(votes.values())
        candidates = [uid for uid, count in votes.items() if count == max_votes]

        if len(candidates) == 1:
            executed = candidates[0]
            game["alive"].remove(executed)
            if executed in game["mafia"]:
                game["mafia"].remove(executed)
            await bot.send_message(chat_id, f"⚖️ **Казнён:** {game['names'][executed]}")
        else:
            await bot.send_message(chat_id, "🤷 Ничья — никто не казнён.")

    # Проверяем победу
    if len(game["mafia"]) == 0:
        await bot.send_message(chat_id, "👨‍🌾 **Мирные победили!**")
        del games[chat_id]
        return

    if len(game["mafia"]) >= len([u for u in game["alive"] if u not in game["mafia"]]):
        await bot.send_message(chat_id, "🔪 **Мафия победила!**")
        del games[chat_id]
        return

    # Новая ночь
    game["phase"] = "night"
    game["vote_kill"] = {}

    alive_list = "\n".join([f"{i+1}. {game['names'][uid]}" for i, uid in enumerate(game["alive"])])

    for mafia_id in game["mafia"]:
        try:
            await bot.send_message(
                mafia_id,
                f"🌙 **Ночь**\n\nЖивые:\n{alive_list}\n\nНапиши номер для убийства."
            )
        except:
            pass

    if game["doctor"]:
        try:
            await bot.send_message(
                game["doctor"],
                f"🌙 **Ночь**\n\nЖивые:\n{alive_list}\n\nНапиши номер для лечения."
            )
        except:
            pass
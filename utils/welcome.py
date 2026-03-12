from aiogram import Router, types
from aiogram.filters import Command, ChatMemberUpdatedFilter, IS_MEMBER, IS_NOT_MEMBER
from aiogram.types import ChatMemberUpdated

router = Router()

# Приветствие новых участников
@router.my_chat_member()
@router.chat_member()
async def on_user_join(event: ChatMemberUpdated):
    if event.new_chat_member.status == "member" and event.old_chat_member.status == "left":
        user = event.from_user
        await event.answer(
            f"🥒 Добро пожаловать, {user.full_name}!\n"
            "Я — Cucumber King. Сажай огурец командой /ogurec и не буянь."
        )

# Команда /start
@router.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.answer(
        "🥒 **Привет! Я Cucumber King!**\n\n"
        "Я умею:\n"
        "🎮 Играть в мафию, крокодил, дуэли(не щас но потом)\n"
        "🥒 Сражаться огурцами (расти и биться)(когда то потом)\n"
        "🛡️ Модерировать чат (бан, мут, преды)(в этом году)\n"
        "😂 Прикалываться (/pivo, /durak)(скоро)\n\n"
        "Напиши /help, чтобы увидеть все команды.(команды  /help еще нет)"
    ) 
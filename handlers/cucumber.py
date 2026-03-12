import sqlite3
import random
import time
from aiogram import Router, types
from aiogram.filters import Command

router = Router()

# Инициализация БД
def init_db():
    db = sqlite3.connect("cucumber.db")
    cur = db.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS cucumbers (
            user_id INTEGER PRIMARY KEY,
            length INTEGER DEFAULT 10,
            last_water REAL DEFAULT 0
        )
    """)
    db.commit()
    db.close()

init_db()

# Команда /ogurec — показать огурец или создать
@router.message(Command("ogurec"))
async def cmd_ogurec(message: types.Message):
    user_id = message.from_user.id
    name = message.from_user.first_name

    db = sqlite3.connect("cucumber.db")
    cur = db.cursor()

    cur.execute("SELECT length FROM cucumbers WHERE user_id=?", (user_id,))
    row = cur.fetchone()

    if row:
        length = row[0]
        await message.answer(
            f"🥒 {name}, твой огурец сейчас **{length} см**!\n"
            "Поливай командой /poliv"
        )
    else:
        new_length = random.randint(5, 20)
        cur.execute("INSERT INTO cucumbers (user_id, length) VALUES (?, ?)", (user_id, new_length))
        db.commit()
        await message.answer(
            f"🥒 У тебя вырос новый огурец! Размер: **{new_length} см**.\n"
            "Поливай командой /poliv"
        )

    db.close()

# Команда /poliv — полить огурец
@router.message(Command("poliv"))
async def cmd_poliv(message: types.Message):
    user_id = message.from_user.id
    name = message.from_user.first_name
    now = time.time()

    db = sqlite3.connect("cucumber.db")
    cur = db.cursor()

    cur.execute("SELECT length, last_water FROM cucumbers WHERE user_id=?", (user_id,))
    row = cur.fetchone()

    if not row:
        await message.answer("🥒 У тебя ещё нет огурца! Сначала создай его командой /ogurec")
        db.close()
        return

    length, last_water = row

    # Проверяем, прошло ли 10 минут (600 секунд)
    if now - last_water < 600:
        remaining = int(600 - (now - last_water))
        minutes = remaining // 60
        seconds = remaining % 60
        await message.answer(
            f"💧 Ещё рано поливать! Подожди {minutes} мин {seconds} сек."
        )
        db.close()
        return

    # Полив
    growth = random.randint(40, 100)
    new_length = length + growth

    cur.execute(
        "UPDATE cucumbers SET length=?, last_water=? WHERE user_id=?",
        (new_length, now, user_id)
    )
    db.commit()
    db.close()

    await message.answer(
        f"💧 Ты полил огурец! Он вырос на **{growth} см**.\n"
        f"🥒 Теперь его размер: **{new_length} см**."
    )
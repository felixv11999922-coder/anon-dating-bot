import asyncio
import sqlite3

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove

TOKEN = "8456643751:AAHwIXy4Kwc4P9THOH1PdO7OvD4d0XTRvqY"
ADMIN_IDS = [7355562321]

bot = Bot(token=TOKEN)
dp = Dispatcher()

db = sqlite3.connect("bot.db")
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    gender TEXT,
    age INTEGER
)
""")
db.commit()

SEARCHING = set()
CHATTING = {}

class Form(StatesGroup):
    rules = State()
    gender = State()
    age = State()

rules_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="✅ Мне есть 18 лет")]],
    resize_keyboard=True
)

gender_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="👨 Мужчина"), KeyboardButton(text="👩 Женщина")],
        [KeyboardButton(text="🧩 Другое")]
    ],
    resize_keyboard=True
)

menu_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="🔍 Найти собеседника")]],
    resize_keyboard=True
)

chat_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="❌ Выйти")]],
    resize_keyboard=True
)

@dp.message(Command("start"))
async def start(message: types.Message, state: FSMContext):
    await message.answer("🔞 Чат 18+\nПодтверди возраст:", reply_markup=rules_kb)
    await state.set_state(Form.rules)

@dp.message(Form.rules)
async def rules_ok(message: types.Message, state: FSMContext):
    if message.text != "✅ Мне есть 18 лет":
        return
    await message.answer("Твой пол:", reply_markup=gender_kb)
    await state.set_state(Form.gender)

@dp.message(Form.gender)
async def gender_step(message: types.Message, state: FSMContext):
    await state.update_data(gender=message.text)
    await message.answer("Возраст?")
    await state.set_state(Form.age)

@dp.message(Form.age)
async def age_step(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        return
    age = int(message.text)
    if age < 18 or age > 100:
        return

    data = await state.get_data()
    cursor.execute(
        "INSERT OR REPLACE INTO users VALUES (?, ?, ?)",
        (message.from_user.id, data["gender"], age)
    )
    db.commit()

    await state.clear()
    await message.answer("Анкета готова", reply_markup=ReplyKeyboardRemove())
    await message.answer("Главное меню", reply_markup=menu_kb)

@dp.message(lambda m: m.text == "🔍 Найти собеседника")
async def search(message: types.Message):
    uid = message.from_user.id

    # если уже в чате
    if uid in CHATTING:
        await message.answer("❗ Ты уже в чате")
        return

    # если уже ищем
    if uid in SEARCHING:
        await message.answer("⏳ Уже ищем собеседника...")
        return

    # ищем партнёра (НЕ СЕБЯ)
    for partner in list(SEARCHING):
        if partner != uid:
            SEARCHING.remove(partner)

            CHATTING[uid] = partner
            CHATTING[partner] = uid

            await bot.send_message(uid, "💬 Собеседник найден", reply_markup=chat_kb)
            await bot.send_message(partner, "💬 Собеседник найден", reply_markup=chat_kb)
            return

    # если никого не нашли — ставим в очередь
    SEARCHING.add(uid)
    await message.answer("⏳ Ищем собеседника...")

async def stop_chat(uid):
    if uid not in CHATTING:
        return
    partner = CHATTING.pop(uid)
    CHATTING.pop(partner, None)

    await bot.send_message(partner, "❌ Собеседник вышел", reply_markup=ReplyKeyboardRemove())
    await bot.send_message(partner, "Главное меню", reply_markup=menu_kb)

@dp.message(lambda m: m.text == "❌ Выйти")
async def exit_chat(message: types.Message):
    uid = message.from_user.id
    await stop_chat(uid)
    await message.answer("Ты вышел из чата", reply_markup=ReplyKeyboardRemove())
    await message.answer("Главное меню", reply_markup=menu_kb)

@dp.message()
async def relay(message: types.Message):
    uid = message.from_user.id
    if uid not in CHATTING:
        return
    partner = CHATTING[uid]
    if message.text:
        await bot.send_message(partner, message.text)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
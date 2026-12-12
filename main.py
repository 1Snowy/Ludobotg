import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import BOT_TOKEN
from database import init_db, get_balance, create_user, change_balance

logging.basicConfig(level=logging.INFO)

dp = Dispatcher()

GAMES = {
    "dice": {"emoji": "🎲", "name": "Кости", "type": "number"},
    "darts": {"emoji": "🎯", "name": "Дартс", "type": "number"},
    "bowling": {"emoji": "🎳", "name": "Боулинг", "type": "number"},
    "football": {"emoji": "⚽", "name": "Футбол", "type": "hit"},
    "basketball": {"emoji": "🏀", "name": "Баскетбол", "type": "hit"},
}

bets = {}


def main_menu():
    builder = InlineKeyboardBuilder()
    for game_id, game in GAMES.items():
        builder.button(text=f"{game['emoji']} {game['name']}", callback_data=f"game:{game_id}")
    builder.button(text="💎 Баланс", callback_data="balance")
    builder.adjust(1)
    return builder.as_markup()


def number_menu(game_id):
    builder = InlineKeyboardBuilder()
    for number in range(1, 7):
        builder.button(text=str(number), callback_data=f"choice:{game_id}:{number}")
    builder.button(text="🔙 Назад", callback_data="back")
    builder.adjust(3, 3, 1)
    return builder.as_markup()


def hit_menu(game_id):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Попал", callback_data=f"choice:{game_id}:hit")
    builder.button(text="❌ Не попал", callback_data=f"choice:{game_id}:miss")
    builder.button(text="🔙 Назад", callback_data="back")
    builder.adjust(2, 1)
    return builder.as_markup()


@dp.message(CommandStart())
async def start(message: Message):
    create_user(message.from_user.id)
    balance = get_balance(message.from_user.id)

    await message.answer(
        f"🎮 <b>Crystal Games</b>\n\n"
        f"Добро пожаловать!\n"
        f"💎 Ваш баланс: <b>{balance}</b> кристаллов\n\n"
        f"Выберите игру:",
        reply_markup=main_menu()
    )


@dp.callback_query(F.data == "balance")
async def balance(callback: CallbackQuery):
    value = get_balance(callback.from_user.id)
    await callback.answer()
    await callback.message.edit_text(
        f"💎 <b>Ваш баланс</b>\n\n"
        f"У вас: <b>{value}</b> кристаллов.",
        reply_markup=main_menu()
    )


@dp.callback_query(F.data == "back")
async def back(callback: CallbackQuery):
    await callback.answer()
    balance = get_balance(callback.from_user.id)
    await callback.message.edit_text(
        f"🎮 <b>Crystal Games</b>\n\n"
        f"💎 Баланс: <b>{balance}</b>\n\n"
        f"Выберите игру:",
        reply_markup=main_menu()
    )


@dp.callback_query(F.data.startswith("game:"))
async def select_game(callback: CallbackQuery):
    game_id = callback.data.split(":")[1]
    game = GAMES[game_id]

    bets.pop(callback.from_user.id, None)

    await callback.answer()

    text = (
        f"{game['emoji']} <b>{game['name']}</b>\n\n"
        f"Выберите результат, который хотите предсказать:"
    )

    if game["type"] == "number":
        markup = number_menu(game_id)
    else:
        markup = hit_menu(game_id)

    await callback.message.edit_text(text, reply_markup=markup)


@dp.callback_query(F.data.startswith("choice:"))
async def select_choice(callback: CallbackQuery):
    _, game_id, choice = callback.data.split(":")
    game = GAMES[game_id]

    bets[callback.from_user.id] = {
        "game": game_id,
        "choice": choice
    }

    await callback.answer()

    await callback.message.answer(
        f"{game['emoji']} <b>{game['name']}</b>\n\n"
        f"Ваш выбор: <b>{choice if game['type'] == 'number' else ('Попал' if choice == 'hit' else 'Не попал')}</b>\n\n"
        f"💎 Введите размер ставки целым числом.\n"
        f"Например: <code>10</code>"
    )


@dp.message(F.text)
async def receive_bet(message: Message):
    user_id = message.from_user.id

    if user_id not in bets:
        return

    text = message.text.strip()

    try:
        amount = int(text)
    except ValueError:
        await message.answer("❌ Введите ставку целым числом, например: 10")
        return

    if amount <= 0:
        await message.answer("❌ Ставка должна быть больше 0.")
        return

    balance = get_balance(user_id)

    if amount > balance:
        await message.answer(
            f"❌ Недостаточно кристаллов.\n"
            f"Ваш баланс: 💎 {balance}"
        )
        return

    bet = bets.pop(user_id)
    game_id = bet["game"]
    choice = bet["choice"]
    game = GAMES[game_id]

    change_balance(user_id, -amount)

    sent = await message.answer_dice(emoji=game["emoji"])
    value = sent.dice.value

    if game["type"] == "number":
        win = int(choice) == value
        result_text = str(value)
        choice_text = str(choice)
    else:
        hit = value in (3, 4, 5)
        actual = "hit" if hit else "miss"
        win = choice == actual
        result_text = "Попал" if hit else "Не попал"
        choice_text = "Попал" if choice == "hit" else "Не попал"

    if win:
        change_balance(user_id, amount * 2)
        result = (
            f"🎉 <b>Вы выиграли!</b>\n"
            f"💎 Выигрыш: +{amount}"
        )
    else:
        result = (
            f"😔 <b>Вы проиграли.</b>\n"
            f"💎 Потеря: -{amount}"
        )

    new_balance = get_balance(user_id)

    await message.answer(
        f"{game['emoji']} <b>{game['name']}</b>\n\n"
        f"Ваш выбор: <b>{choice_text}</b>\n"
        f"Результат: <b>{result_text}</b>\n\n"
        f"{result}\n"
        f"💰 Баланс: <b>{new_balance}</b> кристаллов",
        reply_markup=main_menu()
    )


async def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "Не найден BOT_TOKEN. Заполните файл .env"
        )

    init_db()

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )

    print("Бот запущен!")

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())

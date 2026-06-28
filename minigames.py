import asyncio
import logging
import os
import random
from dataclasses import dataclass, field

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)
from dotenv import load_dotenv


load_dotenv()

BOT_TOKEN = "8946032235:AAF5XE9T3m4lI4ryjaG9i8RmFtQjWG1JjAQ"

if not BOT_TOKEN:
    raise RuntimeError("Set BOT_TOKEN in .env or hosting environment variables")

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


@dataclass
class TicTacToeGame:
    board: list[str] = field(default_factory=lambda: [" "] * 9)
    finished: bool = False


@dataclass
class BattleshipGame:
    user_ships: set[tuple[int, int]] = field(default_factory=set)
    bot_ships: set[tuple[int, int]] = field(default_factory=set)
    user_hits: set[tuple[int, int]] = field(default_factory=set)
    user_misses: set[tuple[int, int]] = field(default_factory=set)
    bot_hits: set[tuple[int, int]] = field(default_factory=set)
    bot_misses: set[tuple[int, int]] = field(default_factory=set)
    placing: bool = True
    finished: bool = False


ttt_games = {}
bs_games = {}


def games_panel():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="Крестики-нолики"),
                KeyboardButton(text="Морской бой"),
            ],
            [
                KeyboardButton(text="Камень, ножницы, бумага, колодец"),
            ],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выбери мини-игру",
    )


def main_menu():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Крестики-нолики", callback_data="menu:ttt")],
            [InlineKeyboardButton(text="Морской бой", callback_data="menu:bs")],
            [InlineKeyboardButton(text="Камень, ножницы, бумага, колодец", callback_data="menu:rps")],
        ]
    )


def back_row():
    return [InlineKeyboardButton(text="Главное меню", callback_data="menu:main")]


def restart_row(game_name):
    return [InlineKeyboardButton(text="Играть заново", callback_data=f"menu:{game_name}")]


def pretty_header(title):
    return f"{title}\n━━━━━━━━━━━━━━\n\n"


def ttt_keyboard(game):
    rows = []

    for row in range(3):
        buttons = []

        for col in range(3):
            index = row * 3 + col
            value = game.board[index]

            if value == "X":
                text = "❌"
            elif value == "O":
                text = "⭕"
            else:
                text = "⬜"

            buttons.append(
                InlineKeyboardButton(
                    text=text,
                    callback_data=f"ttt:{index}",
                )
            )

        rows.append(buttons)

    if game.finished:
        rows.append(restart_row("ttt"))

    rows.append(back_row())
    return InlineKeyboardMarkup(inline_keyboard=rows)


def rps_keyboard(finished=False):
    rows = [
        [
            InlineKeyboardButton(text="Камень", callback_data="rps:rock"),
            InlineKeyboardButton(text="Ножницы", callback_data="rps:scissors"),
        ],
        [
            InlineKeyboardButton(text="Бумага", callback_data="rps:paper"),
            InlineKeyboardButton(text="Колодец", callback_data="rps:well"),
        ],
    ]

    if finished:
        rows.append(restart_row("rps"))

    rows.append(back_row())
    return InlineKeyboardMarkup(inline_keyboard=rows)


def check_ttt_winner(board):
    lines = [
        (0, 1, 2), (3, 4, 5), (6, 7, 8),
        (0, 3, 6), (1, 4, 7), (2, 5, 8),
        (0, 4, 8), (2, 4, 6),
    ]

    for a, b, c in lines:
        if board[a] != " " and board[a] == board[b] == board[c]:
            return board[a]

    if " " not in board:
        return "draw"

    return None


def best_ttt_move(board):
    empty = [i for i, value in enumerate(board) if value == " "]

    for mark in ("O", "X"):
        for index in empty:
            copy = board[:]
            copy[index] = mark

            if check_ttt_winner(copy) == mark:
                return index

    if board[4] == " ":
        return 4

    corners = [i for i in (0, 2, 6, 8) if board[i] == " "]
    if corners:
        return random.choice(corners)

    return random.choice(empty) if empty else None


def ttt_text(game):
    winner = check_ttt_winner(game.board)

    if winner == "X":
        game.finished = True
        return (
            pretty_header("Крестики-нолики")
            + "Победа!\n\n"
            + "Ты собрал линию из крестиков.\n"
            + "Можно сыграть еще раз."
        )

    if winner == "O":
        game.finished = True
        return (
            pretty_header("Крестики-нолики")
            + "Поражение.\n\n"
            + "Бот собрал линию из ноликов.\n"
            + "Нажми «Играть заново», чтобы взять реванш."
        )

    if winner == "draw":
        game.finished = True
        return (
            pretty_header("Крестики-нолики")
            + "Ничья.\n\n"
            + "Все клетки заполнены, победителя нет.\n"
            + "Можно переиграть."
        )

    return (
        pretty_header("Крестики-нолики")
        + "Ты играешь за ❌.\n"
        + "Бот играет за ⭕.\n\n"
        + "Выбери свободную клетку."
    )


def rps_result(user_choice, bot_choice):
    labels = {
        "rock": "Камень",
        "scissors": "Ножницы",
        "paper": "Бумага",
        "well": "Колодец",
    }

    wins_against = {
        "rock": {"scissors"},
        "scissors": {"paper"},
        "paper": {"rock", "well"},
        "well": {"rock", "scissors"},
    }

    if user_choice == bot_choice:
        result = "Ничья."
        final = "Никто не победил. Можно сыграть еще раз."
    elif bot_choice in wins_against[user_choice]:
        result = "Победа!"
        final = "Твой ход оказался сильнее."
    else:
        result = "Поражение."
        final = "В этот раз бот оказался сильнее."

    return (
        pretty_header("Камень, ножницы, бумага, колодец")
        + f"Твой выбор: {labels[user_choice]}\n"
        + f"Выбор бота: {labels[bot_choice]}\n\n"
        + f"{result}\n"
        + final
    )


def place_ships(size=5, ship_lengths=(3, 2, 2)):
    ships = set()

    for length in ship_lengths:
        while True:
            horizontal = random.choice([True, False])

            if horizontal:
                row = random.randrange(size)
                col = random.randrange(size - length + 1)
                cells = {(row, col + offset) for offset in range(length)}
            else:
                row = random.randrange(size - length + 1)
                col = random.randrange(size)
                cells = {(row + offset, col) for offset in range(length)}

            if ships.isdisjoint(cells):
                ships.update(cells)
                break

    return ships


def new_battleship_game():
    return BattleshipGame(
        user_ships=set(),
        bot_ships=place_ships(),
        placing=True,
    )


def battleship_keyboard(game):
    rows = []

    for row in range(5):
        buttons = []

        for col in range(5):
            cell = (row, col)

            if game.placing:
                text = "🚢" if cell in game.user_ships else "⬜"
            else:
                if cell in game.user_hits:
                    text = "🔥"
                elif cell in game.user_misses:
                    text = "🌊"
                else:
                    text = "⬛"

            buttons.append(
                InlineKeyboardButton(
                    text=text,
                    callback_data=f"bs:{row}:{col}",
                )
            )

        rows.append(buttons)

    if game.placing and len(game.user_ships) == 7:
        rows.append([InlineKeyboardButton(text="Начать бой", callback_data="bs_start")])

    if game.finished:
        rows.append(restart_row("bs"))

    rows.append(back_row())
    return InlineKeyboardMarkup(inline_keyboard=rows)


def battleship_text(game, last_turn=""):
    if game.placing:
        return (
            pretty_header("Расстановка кораблей")
            + "Выбери 7 клеток для своего флота.\n\n"
            + "🚢 твой корабль\n"
            + "⬜ свободная клетка\n\n"
            + f"Выбрано: {len(game.user_ships)} из 7"
        )

    user_left = len(game.user_ships - game.bot_hits)
    bot_left = len(game.bot_ships - game.user_hits)

    text = (
        pretty_header("Морской бой")
        + "Поле 5x5.\n"
        + "У каждого флота 7 палуб.\n\n"
        + "⬛ неизвестно\n"
        + "🔥 попадание\n"
        + "🌊 мимо\n\n"
    )

    if last_turn:
        text += f"{last_turn}\n\n"
    else:
        text += "Выбери клетку для выстрела.\n\n"

    text += f"Твои палубы: {user_left}\nПалубы бота: {bot_left}"
    return text


def bot_battleship_shot(game):
    available = [
        (row, col)
        for row in range(5)
        for col in range(5)
        if (row, col) not in game.bot_hits and (row, col) not in game.bot_misses
    ]

    shot = random.choice(available)
    row, col = shot

    if shot in game.user_ships:
        game.bot_hits.add(shot)
        return f"Бот стреляет в {row + 1}:{col + 1} и попадает."

    game.bot_misses.add(shot)
    return f"Бот стреляет в {row + 1}:{col + 1} и промахивается."


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        pretty_header("Мини-игры")
        + "Панель игр появилась внизу.\n"
        + "Выбери игру кнопкой.",
        reply_markup=games_panel(),
    )

    await message.answer(
        "Быстрое меню:",
        reply_markup=main_menu(),
    )


@dp.callback_query(F.data == "menu:main")
async def show_main_menu(callback: CallbackQuery):
    await callback.message.edit_text(
        pretty_header("Мини-игры")
        + "Выбери игру ниже.",
        reply_markup=main_menu(),
    )
    await callback.answer()


@dp.callback_query(F.data == "menu:ttt")
async def start_ttt(callback: CallbackQuery):
    game = TicTacToeGame()
    ttt_games[callback.from_user.id] = game

    await callback.message.edit_text(
        ttt_text(game),
        reply_markup=ttt_keyboard(game),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("ttt:"))
async def play_ttt(callback: CallbackQuery):
    user_id = callback.from_user.id
    game = ttt_games.get(user_id)

    if not game or game.finished:
        game = TicTacToeGame()
        ttt_games[user_id] = game

    index = int(callback.data.split(":")[1])

    if game.board[index] != " ":
        await callback.answer("Эта клетка уже занята.", show_alert=True)
        return

    game.board[index] = "X"

    if not check_ttt_winner(game.board):
        bot_move = best_ttt_move(game.board)

        if bot_move is not None:
            game.board[bot_move] = "O"

    await callback.message.edit_text(
        ttt_text(game),
        reply_markup=ttt_keyboard(game),
    )
    await callback.answer()


@dp.callback_query(F.data == "menu:rps")
async def start_rps(callback: CallbackQuery):
    await callback.message.edit_text(
        pretty_header("Камень, ножницы, бумага, колодец")
        + "Выбери свой ход.",
        reply_markup=rps_keyboard(),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("rps:"))
async def play_rps(callback: CallbackQuery):
    user_choice = callback.data.split(":")[1]
    bot_choice = random.choice(["rock", "scissors", "paper", "well"])

    await callback.message.edit_text(
        rps_result(user_choice, bot_choice),
        reply_markup=rps_keyboard(finished=True),
    )
    await callback.answer()


@dp.callback_query(F.data == "menu:bs")
async def start_battleship(callback: CallbackQuery):
    game = new_battleship_game()
    bs_games[callback.from_user.id] = game

    await callback.message.edit_text(
        battleship_text(game),
        reply_markup=battleship_keyboard(game),
    )
    await callback.answer()


@dp.callback_query(F.data == "bs_start")
async def start_real_battleship(callback: CallbackQuery):
    game = bs_games.get(callback.from_user.id)

    if not game:
        game = new_battleship_game()
        bs_games[callback.from_user.id] = game

    if len(game.user_ships) < 7:
        await callback.answer("Сначала выбери 7 клеток кораблей.", show_alert=True)
        return

    game.placing = False

    await callback.message.edit_text(
        battleship_text(game, "Флот расставлен. Бой начинается!"),
        reply_markup=battleship_keyboard(game),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("bs:"))
async def play_battleship(callback: CallbackQuery):
    user_id = callback.from_user.id
    game = bs_games.get(user_id)

    if not game or game.finished:
        game = new_battleship_game()
        bs_games[user_id] = game

    _, row_text, col_text = callback.data.split(":")
    shot = (int(row_text), int(col_text))

    if game.placing:
        if shot in game.user_ships:
            game.user_ships.remove(shot)
        else:
            if len(game.user_ships) >= 7:
                await callback.answer("Можно выбрать только 7 клеток.", show_alert=True)
                return

            game.user_ships.add(shot)

        await callback.message.edit_text(
            battleship_text(game),
            reply_markup=battleship_keyboard(game),
        )
        await callback.answer()
        return

    if shot in game.user_hits or shot in game.user_misses:
        await callback.answer("Ты уже стрелял в эту клетку.", show_alert=True)
        return

    row, col = shot

    if shot in game.bot_ships:
        game.user_hits.add(shot)
        user_turn = f"Ты стреляешь в {row + 1}:{col + 1} и попадаешь."
    else:
        game.user_misses.add(shot)
        user_turn = f"Ты стреляешь в {row + 1}:{col + 1} и промахиваешься."

    if game.bot_ships <= game.user_hits:
        game.finished = True
        await callback.message.edit_text(
            battleship_text(game, f"{user_turn}\n\nПобеда! Ты потопил флот бота."),
            reply_markup=battleship_keyboard(game),
        )
        await callback.answer()
        return

    bot_turn = bot_battleship_shot(game)

    if game.user_ships <= game.bot_hits:
        game.finished = True
        result = f"{user_turn}\n{bot_turn}\n\nПоражение. Бот потопил твой флот."
    else:
        result = f"{user_turn}\n{bot_turn}\n\nВыбери следующую клетку."

    await callback.message.edit_text(
        battleship_text(game, result),
        reply_markup=battleship_keyboard(game),
    )
    await callback.answer()


@dp.message(F.text == "Крестики-нолики")
async def start_ttt_from_panel(message: Message):
    game = TicTacToeGame()
    ttt_games[message.from_user.id] = game

    await message.answer(
        ttt_text(game),
        reply_markup=ttt_keyboard(game),
    )


@dp.message(F.text == "Камень, ножницы, бумага, колодец")
async def start_rps_from_panel(message: Message):
    await message.answer(
        pretty_header("Камень, ножницы, бумага, колодец")
        + "Выбери свой ход.",
        reply_markup=rps_keyboard(),
    )


@dp.message(F.text == "Морской бой")
async def start_battleship_from_panel(message: Message):
    game = new_battleship_game()
    bs_games[message.from_user.id] = game

    await message.answer(
        battleship_text(game),
        reply_markup=battleship_keyboard(game),
    )


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())

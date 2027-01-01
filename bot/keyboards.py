from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from services.games import GAMES
from utils import site_url

# Тексты кнопок главного меню (держать в одном месте, чтобы не разъезжались с хендлерами)
BTN_CREATE = "🎮 Создать комнату"
BTN_VSBOT = "🤖 Играть с ботом"
BTN_BALANCE = "💰 Баланс"
BTN_HISTORY = "📜 История"
BTN_STATS = "📊 Моя статистика"
BTN_WITHDRAW = "💸 Вывод средств"
BTN_TRANSFER = "📤 Перевод баланса"
BTN_DONATE = "💝 Донат"
BTN_PROMO = "🎁 Промокод"
BTN_TOP = "🏆 Топ игроков"
BTN_CONVERT = "🔄 Обмен очков ⭐"
BTN_DEPOSIT = "💳 Пополнить счёт"
BTN_SITE = "🌐 Войти на сайт"
BTN_MY_ID = "🆔 Мой ID"


def main_kb() -> ReplyKeyboardMarkup:
    # В режиме «Развлечение» денежные кнопки не показываем — играем ради веселья.
    try:
        from config import payments_enabled
        business = payments_enabled()
    except Exception:
        business = True

    rows = [
        [KeyboardButton(text=BTN_CREATE), KeyboardButton(text=BTN_VSBOT)],
        [KeyboardButton(text=BTN_BALANCE), KeyboardButton(text=BTN_HISTORY)],
        [KeyboardButton(text=BTN_STATS), KeyboardButton(text=BTN_TOP)],
    ]
    if business:
        rows.extend([
            [KeyboardButton(text=BTN_WITHDRAW), KeyboardButton(text=BTN_TRANSFER)],
            [KeyboardButton(text=BTN_DONATE), KeyboardButton(text=BTN_PROMO)],
            [KeyboardButton(text=BTN_DEPOSIT), KeyboardButton(text=BTN_CONVERT)],
        ])
    else:
        rows.append([KeyboardButton(text=BTN_PROMO), KeyboardButton(text=BTN_CONVERT)])
    rows.append([KeyboardButton(text=BTN_SITE), KeyboardButton(text=BTN_MY_ID)])

    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def games_kb(vs_bot: bool) -> InlineKeyboardMarkup:
    vb = "1" if vs_bot else "0"
    rows = [
        [InlineKeyboardButton(text=f"{g['emoji']} {g['name']}", callback_data=f"choose_game:{vb}:{key}")]
        for key, g in GAMES.items()
    ]
    rows.append([InlineKeyboardButton(text="🚫 Отмена", callback_data="cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🚫 Отмена", callback_data="cancel")]]
    )


def empty_kb() -> InlineKeyboardMarkup:
    """Пустая клавиатура — используется, чтобы убрать старые кнопки при правке сообщения."""
    return InlineKeyboardMarkup(inline_keyboard=[])


def room_kb(room_id: str, invite_url: str | None = None) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="🎮 Присоединиться", callback_data=f"room:join:{room_id}")],
    ]
    if invite_url:
        rows.append([InlineKeyboardButton(text="🌐 Открыть на сайте", url=invite_url)])
    rows.append([InlineKeyboardButton(text="❌ Отменить комнату", callback_data=f"room:cancel:{room_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def throw_kb(room) -> InlineKeyboardMarkup:
    if room.game_key == "coin":
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="🦅 Орёл", callback_data=f"game:side:{room.room_id}:heads"),
                    InlineKeyboardButton(text="🪙 Решка", callback_data=f"game:side:{room.room_id}:tails"),
                ],
                [InlineKeyboardButton(text="🏳️ Сдаться", callback_data=f"game:fold:{room.room_id}")],
            ]
        )
    g = GAMES[room.game_key]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"{g['emoji']} Бросить", callback_data=f"game:throw:{room.room_id}")],
            [InlineKeyboardButton(text="🏳️ Сдаться", callback_data=f"game:fold:{room.room_id}")],
        ]
    )


def result_kb(room) -> InlineKeyboardMarkup:
    """Кнопки под итогом игры: быстрый реванш и переход на сайт."""
    flag = "p" if room.points else "b"
    again = InlineKeyboardButton(
        text="🔄 Играть ещё",
        callback_data=f"room:again:{flag}:{room.game_key}:{room.bet}",
    )
    site = site_url("/")
    row = [again]
    if site:
        row.append(InlineKeyboardButton(text="🌐 Открыть сайт", url=site))
    return InlineKeyboardMarkup(inline_keyboard=[row])


def admin_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🌐 Войти в веб-админку (код)", callback_data="admin:webcode")],
            [InlineKeyboardButton(text="📊 Статистика", callback_data="admin:stats")],
            [InlineKeyboardButton(text="⚙️ Настройки", callback_data="admin:settings")],
            [InlineKeyboardButton(text="💰 Пополнить баланс", callback_data="admin:deposit")],
            [InlineKeyboardButton(text="💳 Заявки на пополнение", callback_data="admin:deposits")],
            [InlineKeyboardButton(text="💸 Заявки на вывод", callback_data="admin:withdrawals")],
            [InlineKeyboardButton(text="🎁 Создать промокод", callback_data="admin:promo")],
            [InlineKeyboardButton(text="📜 Список промокодов", callback_data="admin:promos")],
            [InlineKeyboardButton(text="🖼 Баннеры", callback_data="admin:banners")],
            [InlineKeyboardButton(text="🧾 Все операции", callback_data="admin:txs")],
        ]
    )


def admin_back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="↩️ Назад", callback_data="admin:menu")]]
    )

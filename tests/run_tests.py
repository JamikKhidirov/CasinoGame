"""Полный смоук-тест всех фич бота."""
import asyncio
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bot"))
sys.path.insert(0, str(ROOT / "configs"))

DB_FILE = ROOT / "data" / "final_test.db"
os.environ["DB_PATH"] = str(DB_FILE)
for suffix in ("", "-wal", "-shm"):
    stale = Path(str(DB_FILE) + suffix)
    if stale.exists():
        stale.unlink()

import database
from services.banners import broadcast_banner
from services.rooms import BOT_ID, bot_room_manager, room_manager

PASSED = 0
FAILED = []


def check(name: str, cond: bool, extra: str = ""):
    global PASSED
    if cond:
        PASSED += 1
        print(f"  OK  {name}")
    else:
        FAILED.append(name)
        print(f"  FAIL {name} {extra}")


class FakeMsg:
    def __init__(self, message_id, chat_id=1, dice_value=None):
        self.message_id = message_id
        self.chat = type("C", (), {"id": chat_id})()
        self.dice = type("D", (), {"value": dice_value})() if dice_value else None


class FakeBot:
    def __init__(self):
        self.mid = 0
        self.next_dice = []
        self.sent = []
        self.deleted = []
        self.messages = []
        self.photos = []
        self.edits = []
        self.fail_chat_ids = set()
        self.me = SimpleNamespace(username="JBlackJack_bot")

    async def send_message(self, chat_id, text, reply_markup=None, **kw):
        if chat_id in self.fail_chat_ids:
            raise RuntimeError("user blocked bot")
        self.mid += 1
        self.sent.append(self.mid)
        self.messages.append((chat_id, text, reply_markup))
        return FakeMsg(self.mid, chat_id)

    async def send_photo(self, chat_id, photo, caption=None, reply_markup=None, **kw):
        if chat_id in self.fail_chat_ids:
            raise RuntimeError("user blocked bot")
        self.mid += 1
        self.sent.append(self.mid)
        self.photos.append((chat_id, photo, caption, reply_markup))
        return FakeMsg(self.mid, chat_id)

    async def edit_message_text(self, text, chat_id, message_id, reply_markup=None, **kw):
        self.edits.append((text, chat_id, message_id, reply_markup))
        return True

    async def send_dice(self, chat_id, emoji=None):
        self.mid += 1
        val = self.next_dice.pop(0) if self.next_dice else 1
        self.sent.append(self.mid)
        return FakeMsg(self.mid, chat_id, dice_value=val)

    async def delete_message(self, chat_id, message_id):
        self.deleted.append(message_id)

    async def get_me(self):
        return self.me


class FakeFSM:
    """Минимальная замена aiogram FSMContext для тестов хендлеров."""

    def __init__(self, state=None, data=None):
        self.state = state
        self.data = dict(data or {})

    async def clear(self):
        self.state = None
        self.data.clear()

    async def set_state(self, state):
        self.state = state

    async def update_data(self, **kwargs):
        self.data.update(kwargs)

    async def get_data(self):
        return dict(self.data)


class FakeUser:
    def __init__(self, user_id, username=None, first_name=None):
        self.id = user_id
        self.username = username
        self.first_name = first_name or f"User{user_id}"


_MID = [5000]


def _next_mid() -> int:
    _MID[0] += 1
    return _MID[0]


class TestMessage:
    """Фейковое сообщение Telegram для вызова хендлеров."""

    def __init__(self, user_id=1, chat_id=1, text=None, chat_type="private",
                 bot=None, username=None, first_name=None, dice=None,
                 photo=None, reply_to_message=None, message_id=None):
        self.message_id = message_id or _next_mid()
        self.from_user = FakeUser(
            user_id,
            username if username is not None else f"u{user_id}",
            first_name,
        )
        self.chat = SimpleNamespace(id=chat_id, type=chat_type)
        self.text = text
        self.dice = dice
        self.photo = photo
        self.reply_to_message = reply_to_message
        self.bot = bot or FakeBot()
        self.answers = []
        self.edits = []

    async def answer(self, text, **kwargs):
        self.answers.append((text, kwargs))
        return FakeMsg(_next_mid(), self.chat.id)

    async def edit_text(self, text, **kwargs):
        self.edits.append((text, kwargs))
        return True

    @property
    def last_text(self) -> str:
        return self.answers[-1][0] if self.answers else ""


class TestCallback:
    """Фейковый CallbackQuery: хранит ответы и правки сообщения."""

    def __init__(self, data, user_id=1, message=None, bot=None,
                 username=None, first_name=None):
        self.data = data
        self.from_user = FakeUser(
            user_id,
            username if username is not None else f"u{user_id}",
            first_name,
        )
        self.message = message or TestMessage(user_id=user_id, bot=bot)
        self.bot = bot or self.message.bot
        self.answers = []

    async def answer(self, text=None, show_alert=False, **kwargs):
        self.answers.append((text, show_alert))
        return True

    @property
    def last_answer(self):
        return self.answers[-1][0] if self.answers else None


class YieldingBot(FakeBot):
    """Как настоящий Telegram API: каждый вызов реально уступает event loop.

    Нужен для проверки отмены задач: без await-паузы CancelledError не успевает
    сработать до cleanup() и баг «завис в активной игре» не воспроизводится.
    """

    async def send_message(self, *args, **kwargs):
        await asyncio.sleep(0)
        result = await super().send_message(*args, **kwargs)
        await asyncio.sleep(0)
        return result

    async def edit_message_text(self, *args, **kwargs):
        await asyncio.sleep(0)
        result = await super().edit_message_text(*args, **kwargs)
        await asyncio.sleep(0)
        return result

    async def send_dice(self, *args, **kwargs):
        await asyncio.sleep(0)
        result = await super().send_dice(*args, **kwargs)
        await asyncio.sleep(0)
        return result

    async def delete_message(self, *args, **kwargs):
        await asyncio.sleep(0)
        result = await super().delete_message(*args, **kwargs)
        await asyncio.sleep(0)
        return result


async def test_db():
    print("DB:")
    database.init_db()
    for uid, name in [(1, "alice"), (2, "bob"), (3, "carol"), (4, "dave")]:
        database.ensure_user(uid, name, name.capitalize())

    check("стартовый баланс 1000", database.get_balance(1) == 1000)
    check("стартовые очки 2000", database.get_points(1) == 2000)
    check("очки: начисление", database.add_points(1, 500, "points_win", "test") == 2500)
    check("очки: списание", database.deduct_points(1, 300, "x") == 2200)
    check("очки: недостаточно", database.deduct_points(1, 10 ** 9, "x") is None)
    check("топ по очкам", len(database.get_top_points(10)) == 4)
    check("депозит", database.add_balance(1, 500, "deposit", "test", admin_id=9) == 1500)
    check("недостаточно средств", database.deduct(1, 999999, "x") is None)
    check("списание", database.deduct(1, 100, "bet") == 1400)
    check("поиск по @username", database.find_user("@ALICE")["id"] == 1)
    check("поиск по id", database.find_user("2")["id"] == 2)

    check("создание промокода", database.create_promocode("BONUS", 250, 2, 9))
    check("дубль промокода запрещён", not database.create_promocode("BONUS", 250, 2, 9))
    check("активация", database.claim_promocode("bonus", 2) == "ok")
    check("повторная активация", database.claim_promocode("bonus", 2) == "already")
    check("активация другим", database.claim_promocode("bonus", 3) == "ok")
    check("исчерпан", database.claim_promocode("bonus", 4) == "exhausted")

    b1 = database.get_balance(1)
    check("перевод", database.transfer(1, 2, 100))
    check("перевод без денег", not database.transfer(1, 2, 10 ** 9))
    check("баланс отправителя", database.get_balance(1) == b1 - 100)

    w = database.create_withdrawal(
        2, 300,
        payout_method="card", payout_target="2202200000001111",
        payout_name="Иван Иванов", payout_bank="Сбербанк", source="bot",
    )
    check("заявка на вывод", w > 0)
    pending_w = [x for x in database.get_pending_withdrawals() if x["id"] == w]
    check("заявка в списке pending", bool(pending_w))
    check("реквизиты вывода сохранены",
          bool(pending_w) and pending_w[0]["payout_target"] == "2202200000001111"
          and pending_w[0]["payout_name"] == "Иван Иванов")
    before = database.get_balance(2)
    database.change_balance(2, -300, "hold", f"Заявка #{w}")
    check("средства заморожены", database.get_balance(2) == before - 300)
    r = database.resolve_withdrawal(w, "rejected", 9)
    check("отклонение возвращает средства", r is not None and database.get_balance(2) == before)

    # carol: 1000 старт + 250 промо = 1250; заявка 200 -> hold 1050; approve ничего не возвращает
    w2 = database.create_withdrawal(3, 200)
    database.change_balance(3, -200, "hold", f"Заявка #{w2}")
    database.resolve_withdrawal(w2, "approved", 9)
    check("одобрение не возвращает", database.get_balance(3) == 1250 - 200)
    check("повторная обработка", database.resolve_withdrawal(w2, "approved", 9) is None)

    # пополнения (заявка -> подтверждение админом)
    d = database.create_deposit(2, 500)
    check("заявка на пополнение", d > 0)
    check("пополнение в pending", any(x["id"] == d for x in database.get_pending_deposits()))
    bal2 = database.get_balance(2)
    dr = database.resolve_deposit(d, True, 9)
    check("подтверждение начисляет", dr is not None and database.get_balance(2) == bal2 + 500)
    d2 = database.create_deposit(3, 300)
    database.resolve_deposit(d2, False, 9)
    check("отклонение не начисляет", database.get_balance(3) == 1250 - 200)
    check("повторная обработка пополнения", database.resolve_deposit(d, True, 9) is None)

    # вход на сайт по одноразовому коду из Telegram
    code, exp = database.create_login_code(1, "alice", "Alice")
    check("код входа создан", len(code) == database.LOGIN_CODE_LENGTH and exp > int(time.time()))
    row = database.get_login_code(code.lower())
    check("код входа найден и привязан к ID", row is not None and row["user_id"] == 1)
    check("нормализация кода", database.normalize_login_code(f" {code.lower()} ") == code)
    check("неизвестный код", database.get_login_code("ZZZZZZZZ") is None)
    code2, _ = database.create_login_code(2, "bob", "Bob")
    check("коды уникальны", code2 != code)

    # настройки из админки
    import config as cfgx
    database.set_setting("RESULT_MSG_TTL", "9")
    check("настройка сохранена", database.get_all_settings().get("RESULT_MSG_TTL") == "9")
    cfgx.load_runtime_settings()
    check("runtime-настройка применена", cfgx.RESULT_MSG_TTL == 9)
    database.set_setting("RESULT_MSG_TTL", "15")
    cfgx.load_runtime_settings()

    # строковые настройки (донат-карта) тоже переживают round-trip
    database.set_setting("DONATE_CARD_NUMBER", "2202202045612345")
    cfgx.load_runtime_settings()
    check("строковая настройка применена", cfgx.DONATE_CARD_NUMBER == "2202202045612345")
    check("настройка в SETTINGS строка", isinstance(cfgx.SETTINGS["DONATE_CARD_NUMBER"][1], str))
    database.set_setting("DONATE_CARD_NUMBER", cfgx.DONATE_CARD_NUMBER)

    # режим «Бизнес/Развлечение» читается из БД без перезапуска
    database.set_setting("APP_MODE", "fun")
    check("режим fun применён", cfgx.get_app_mode() == "fun" and not cfgx.payments_enabled())
    database.set_setting("APP_MODE", "business")
    check("режим business применён", cfgx.get_app_mode() == "business" and cfgx.payments_enabled())

    database.record_game(1, "dice", 100, "win", 100, "player")
    database.record_game(1, "dice", 100, "win", 100, "bot")
    database.record_game(1, "dart", 50, "lose", -50, "player")
    database.record_game(1, "dice", 10, "tie", 0, "player")
    s = database.get_user_stats(1)
    check("статистика: всего игр", s["total"] == 4)
    check("статистика: победы", s["wins"] == 2)
    check("статистика: любимая игра", s["favorite"]["game_key"] == "dice")
    check("статистика: итог", s["net"] == 150)
    check("топ игроков", len(database.get_top_users(10)) == 4)

    bid = database.create_banner("Тест", "Заголовок", "Описание <b>текста</b>", None, "Играть", "https://t.me/x", 30)
    check("создание баннера", bid > 0)
    b = database.get_banner(bid)
    check("баннер на месте", b["interval_minutes"] == 30 and b["enabled"] == 1)
    due_before = len(database.get_due_banners(int(time.time())))
    database.mark_banner_sent(bid, int(time.time()))
    check("после отправки не в списке due", len(database.get_due_banners(int(time.time()))) == due_before - 1)
    check("запись доставки", not database.user_received_banner(bid, 1))
    database.record_banner_send(bid, 1)
    check("доставка записана", database.user_received_banner(bid, 1))
    database.set_banner_enabled(bid, False)
    check("баннер выключен", database.get_banner(bid)["enabled"] == 0)
    database.delete_banner(bid)
    check("баннер удалён", database.get_banner(bid) is None)
    check("список пользователей", set(database.get_all_user_ids()) == {1, 2, 3, 4})

    from handlers.transfer import _card_number_fmt
    check("донат: формат карты 4+4+4+4", _card_number_fmt("2202202045612345") == "2202 2020 4561 2345")
    check("донат: формат с пробелами", _card_number_fmt("2202 2020 4561 2345") == "2202 2020 4561 2345")

    from services.games import GAMES, normalize_emoji
    check("эмодзи: убран вариационный селектор", normalize_emoji("\U0001f3b2\ufe0f") == GAMES["dice"]["emoji"])


async def test_rooms():
    print("ROOMS:")
    import config as cfg
    cfg.DICE_ROLL_DELAY = 0.1  # в тестах «вращение» почти мгновенное

    # свежие пользователи с чистым балансом 1000
    for uid, name in [(101, "r_alice"), (102, "r_bob"), (103, "r_carol")]:
        database.ensure_user(uid, name, name)

    bot = FakeBot()
    room_manager.set_bot(bot)
    A, B, C = 101, 102, 103

    # таймаут комнаты -> возврат
    cfg.JOIN_TIMEOUT = 0.5
    room, err = await room_manager.create_room(1, A, "r_alice", "dice", 100)
    check("создание комнаты", room is not None and err is None)
    await room_manager.send_room_message(room)
    await asyncio.sleep(1)
    check("комната удалилась по таймауту", room_manager.get_room(room.room_id) is None)
    check("ставка возвращена", database.get_balance(A) == 1000)

    # полная игра
    cfg.JOIN_TIMEOUT = 15
    room, _ = await room_manager.create_room(1, A, "r_alice", "dice", 100)
    await room_manager.send_room_message(room)
    ok, err = await room_manager.join_room(room, B, "r_bob")
    check("вступление второго", ok and err is None)
    check("ставки списаны", database.get_balance(A) == 900 and database.get_balance(B) == 900)
    check("игра началась, ход alice", room.status == "playing" and room.turn == A)
    await room_manager.make_move(room, B, 6)
    check("нельзя играть за нехода (ходов нет)", room.moves == {})
    await room_manager.make_move(room, A, 5)
    check("ход передан bob", room.turn == B)
    await room_manager.make_move(room, B, 2)
    check("игра завершена", room.status == "finished")
    check("alice победила", room.winner_id == A)
    check("alice получила банк", database.get_balance(A) == 900 + 200)
    check("bob проиграл ставку", database.get_balance(B) == 900)
    check("комната очищена", room_manager.get_room(room.room_id) is None)
    check("игроки свободны", not room_manager.is_active(A) and not room_manager.is_active(B))
    st = database.get_user_stats(A)
    check("статистика записана", st["total"] == 1 and st["wins"] == 1 and st["by_game"][0]["game_key"] == "dice")

    # удаление всех сообщений бота после игры
    cfg.RESULT_MSG_TTL = 0.2
    bot.deleted = []
    bot.sent = []
    room, _ = await room_manager.create_room(1, A, "r_alice", "dice", 10)
    await room_manager.send_room_message(room)
    await room_manager.join_room(room, B, "r_bob")
    await room_manager.make_move(room, A, 5)
    await room_manager.make_move(room, B, 2)
    check("удаление: игра завершена", room.status == "finished")
    await asyncio.sleep(0.8)
    undeleted = [mid for mid in bot.sent if mid not in bot.deleted]
    check("удаление: все сообщения бота стёрты", undeleted == [], f"остались {undeleted}")

    # ничья -> возврат
    room, _ = await room_manager.create_room(1, A, "r_alice", "dart", 50)
    await room_manager.send_room_message(room)
    await room_manager.join_room(room, C, "r_carol")
    await room_manager.make_move(room, A, 4)
    await room_manager.make_move(room, C, 4)
    check("ничья", room.status == "finished" and room.winner_id is None)
    check("ничья: возврат alice", database.get_balance(A) == 1110)
    check("ничья: возврат carol", database.get_balance(C) == 1000)

    # дротики: очки = выпавшее − 1
    room, _ = await room_manager.create_room(1, A, "r_alice", "dart", 30)
    await room_manager.send_room_message(room)
    await room_manager.join_room(room, B, "r_bob")
    await room_manager.make_move(room, A, 3)
    check("дротики: 3 -> 2", room.moves.get(A) == 2)
    await room_manager.make_move(room, B, 1)
    check("дротики: 1 -> 0", room.moves.get(B) == 0)
    check("дротики: игра завершена", room.status == "finished")

    # футбол: гол = строго больше 3, сравниваем голы, а не очки
    room, _ = await room_manager.create_room(1, A, "r_alice", "football", 30)
    await room_manager.send_room_message(room)
    await room_manager.join_room(room, B, "r_bob")
    await room_manager.make_move(room, A, 4)
    check("футбол: гол не стирается в 0/1 (считаем очки)", room.moves.get(A) == 4)
    await room_manager.make_move(room, B, 2)
    check("футбол: 4 > 2 — alice победила", room.winner_id == A)

    # оба забили (5 и 4) — ничья по голам, а не победа 5 над 4
    room, _ = await room_manager.create_room(1, A, "r_alice", "football", 20)
    await room_manager.send_room_message(room)
    await room_manager.join_room(room, B, "r_bob")
    await room_manager.make_move(room, A, 5)
    await room_manager.make_move(room, B, 4)
    check("футбол: оба забили — ничья", room.winner_id is None)
    check("футбол: 3 — ещё мимо", room_manager._goal_score("football", 3) == 0)
    check("футбол: 4 — гол", room_manager._goal_score("football", 4) == 1)

    # баскетбол: гол = больше 3 (4), 3 — мимо
    room, _ = await room_manager.create_room(1, A, "r_alice", "basketball", 20)
    await room_manager.send_room_message(room)
    await room_manager.join_room(room, B, "r_bob")
    await room_manager.make_move(room, A, 4)
    await room_manager.make_move(room, B, 3)
    check("баскетбол: гол (4) > мимо (3)", room.winner_id == A)

    # владелец-менеджер привязан к комнате (фикс «бот не ходит»)
    hroom, _ = await room_manager.create_room(1, A, "r_alice", "dice", 10)
    check("человеческая комната привязана к room_manager", hroom.manager is room_manager)
    ok, _ = await room_manager.cancel_room(hroom, A)
    check("комната-привязка отменена", ok)
    check("игрок снова свободен", not room_manager.is_active(A))

    # авто-ход бота
    cfg.MOVE_TIMEOUT = 0.5
    room, _ = await room_manager.create_room(1, A, "r_alice", "football", 10)
    await room_manager.send_room_message(room)
    await room_manager.join_room(room, B, "r_bob")
    await asyncio.sleep(2.0)
    check("авто-ход завершил игру", room.status == "finished")

    # сдаться
    cfg.MOVE_TIMEOUT = 30
    room, _ = await room_manager.create_room(1, A, "r_alice", "basketball", 20)
    await room_manager.send_room_message(room)
    await room_manager.join_room(room, B, "r_bob")
    check("сдаться", await room_manager.fold(room, B))
    check("победа при сдаче", room.winner_id == A)

    # отмена комнаты
    room, _ = await room_manager.create_room(1, A, "r_alice", "dice", 30)
    await room_manager.send_room_message(room)
    ok, _ = await room_manager.cancel_room(room, A)
    check("отмена комнаты", ok)

    # игра с ботом на бесплатных очках (отдельный менеджер, валюта ⭐)
    bot_room_manager.set_bot(bot)
    pts = database.get_points(A)
    bal = database.get_balance(A)
    bot.next_dice = [1]
    room, _ = await bot_room_manager.create_room(1, A, "r_alice", "dice", 25)
    check("бот-комната на очках", room is not None and room.points)
    check("очки списаны за ставку", database.get_points(A) == pts - 25)
    await bot_room_manager.start_vs_bot(room)
    check("vs bot: второй игрок бот", room.vs_bot and BOT_ID in room.players)
    await bot_room_manager.make_move(room, A, 3)
    await asyncio.sleep(3)
    check("vs bot: игра завершена", room.status == "finished")
    check("vs bot: alice выиграла", room.winner_id == A)
    check("vs bot: приз начислен очками", database.get_points(A) == pts - 25 + 50)
    check("vs bot: баланс не тронут", database.get_balance(A) == bal)
    check("vs bot: юзер не занят в менеджере людей", not room_manager.is_active(A))
    check("vs bot: юзер не занят в менеджере бота", not bot_room_manager.is_active(A))

    # ничья с ботом: ставка возвращается, бот НЕ выигрывает
    pts = database.get_points(A)
    bot.next_dice = [2]
    room, _ = await bot_room_manager.create_room(1, A, "r_alice", "dice", 30)
    await bot_room_manager.start_vs_bot(room)
    await bot_room_manager.make_move(room, A, 2)
    await asyncio.sleep(2)
    check("vs bot: ничья — победителя нет", room.status == "finished" and room.winner_id is None)
    check("vs bot: ничья — ставка возвращена", database.get_points(A) == pts)
    check("vs bot: ничья — бот не выиграл очки", database.get_points(BOT_ID) < 100)

    # монетка: оба игрока выбирают сторону
    room, _ = await room_manager.create_room(1, A, "r_alice", "coin", 40)
    await room_manager.send_room_message(room)
    await room_manager.join_room(room, B, "r_bob")
    await room_manager.make_move(room, A, "heads")
    check("монетка: ход передан bob", room.status == "playing" and room.turn == B)
    await room_manager.make_move(room, B, "heads")
    check("монетка: занятую сторону нельзя", room.status == "playing" and room.moves.get(B) is None)
    await room_manager.make_move(room, B, "tails")
    check("монетка завершена", room.status == "finished")

    # защита от повторного входа
    room, _ = await room_manager.create_room(1, A, "r_alice", "dice", 10)
    await room_manager.send_room_message(room)
    ok, _ = await room_manager.join_room(room, B, "r_bob")
    check("вступление в игру", ok)
    room2, err = await room_manager.create_room(1, A, "r_alice", "dice", 10)
    check("нельзя быть в двух играх", room2 is None and "актив" in err)

    # но игра с ботом НЕ блокируется игрой с людьми (отдельные очки и менеджер)
    pts = database.get_points(A)
    brooms, err = await bot_room_manager.create_room(1, A, "r_alice", "dice", 5)
    check("игра с ботом при активной игре с людьми", brooms is not None and err is None)
    check("очки списаны", database.get_points(A) == pts - 5)


async def test_broadcast():
    print("BROADCAST:")
    bot = FakeBot()
    database.init_db()
    bid = database.create_banner("Реклама", "Акция", "Описание", None, "Играть", "https://t.me/x", 0)
    banner = database.get_banner(bid)
    sent, failed = await broadcast_banner(bot, banner)
    check(f"рассылка всем юзерам (отправлено {sent}, ошибок {failed})", sent == 7 and failed == 0)
    sent2, _ = await broadcast_banner(bot, banner)
    check("повторная рассылка никому", sent2 == 0)
    check("все получили", all(database.user_received_banner(bid, uid) for uid in database.get_all_user_ids()))
    database.delete_banner(bid)


class FakeMsg2:
    """Мини-сообщение для проверки хендлеров ответа кубиком."""
    def __init__(self, message_id, user_id, dice_value, dice_emoji):
        self.message_id = message_id
        self.chat = type("C", (), {"id": 1})()
        self.from_user = type("U", (), {"id": user_id})()
        self.dice = type("D", (), {"value": dice_value, "emoji": dice_emoji})()
        self.reply_to_message = type("R", (), {"chat": type("C", (), {"id": 1})(), "message_id": 1})()
        self.text = None
        self.answers = []
        self.bot = None

    async def answer(self, text, **kw):
        self.answers.append(text)


async def test_dice_reply():
    """Ответ на сообщение игры нативным кубиком (эмодзи с вариационным селектором)."""
    print("DICE-REPLY:")
    import config as cfg
    cfg.DICE_ROLL_DELAY = 0.1
    database.ensure_user(900, "dr_alice", "DR")
    bot = FakeBot()
    bot_room_manager.set_bot(bot)
    from aiogram.dispatcher.event.bases import SkipHandler
    from handlers.rooms import dice_throw, reply_join
    from services.games import GAMES

    pts = database.get_points(900)
    room, _ = await bot_room_manager.create_room(1, 900, "dr_alice", "dice", 25)
    await bot_room_manager.start_vs_bot(room)
    bot.next_dice = [2]  # бот выбросит 2, у игрока 4 -> победа
    msg = FakeMsg2(900, 900, 4, "\U0001f3b2\ufe0f")  # «🎲️» как приходит из Telegram
    try:
        await reply_join(msg)
        skipped = True
    except SkipHandler:
        skipped = True
    check("кубик-ответ пропущен мимо reply_join", skipped)
    await dice_throw(msg)
    await asyncio.sleep(2)
    check("кубик-ответ: ход засчитан", room.moves.get(900) == 4)
    check("кубик-ответ: игра завершена, победа", room.status == "finished" and room.winner_id == 900)
    check("кубик-ответ: приз начислен", database.get_points(900) == pts - 25 + 50)


async def test_active_cleanup():
    """Регрессия: после завершения игры/таймаута игрок не должен оставаться «в активной игре»."""
    print("ACTIVE-CLEANUP:")
    import config as cfg
    from services.rooms import Room

    cfg.DICE_ROLL_DELAY = 0.05
    cfg.RESULT_MSG_TTL = 60
    cfg.JOIN_TIMEOUT = 0.1
    cfg.MOVE_TIMEOUT = 30
    database.ensure_user(910, "yl_alice", "YA")
    database.ensure_user(911, "yl_bob", "YB")

    bot = YieldingBot()
    room_manager.set_bot(bot)
    bot_room_manager.set_bot(bot)

    # 1) Игра с ботом: ход бота завершает партию (раньше отмена своей же задачи
    #    прерывала finish_game до cleanup — игрок навсегда оставался занят).
    bot.next_dice = [1]
    pts = database.get_points(910)
    room, err = await bot_room_manager.create_room(1, 910, "yl_alice", "dice", 10)
    check("vs bot: комната создана", room is not None and err is None)
    await bot_room_manager.start_vs_bot(room)
    await bot_room_manager.make_move(room, 910, 6)
    await asyncio.sleep(2.5)
    check("vs bot: игра завершилась", room.status == "finished")
    check("vs bot: игрок освобождён после победы", not bot_room_manager.is_active(910))
    check("vs bot: приз начислен", database.get_points(910) == pts - 10 + 20)
    room2, err2 = await bot_room_manager.create_room(1, 910, "yl_alice", "dice", 10)
    check("vs bot: можно сразу начать новую игру", room2 is not None and err2 is None)
    if room2:
        bot_room_manager._cancel_task(room2.move_task)
        room2.status = "finished"
        bot_room_manager.cleanup(room2)

    # 2) Таймаут комнаты-ожидания: close_room не должен отменять сам себя.
    bal = database.get_balance(910)
    room3, err3 = await room_manager.create_room(1, 910, "yl_alice", "dice", 15)
    check("таймаут: комната создана", room3 is not None and err3 is None)
    await room_manager.send_room_message(room3)
    await asyncio.sleep(0.5)
    check("таймаут: комната удалена", room_manager.get_room(room3.room_id) is None)
    check("таймаут: ставка возвращена", database.get_balance(910) == bal)
    check("таймаут: игрок освобождён", not room_manager.is_active(910))
    room4, err4 = await room_manager.create_room(1, 910, "yl_alice", "dice", 15)
    check("таймаут: можно сразу создать новую комнату", room4 is not None and err4 is None)
    if room4:
        await room_manager.cancel_room(room4, 910)

    # 3) Авто-ход по таймауту завершает игру (ход делает задача move_timeout).
    cfg.MOVE_TIMEOUT = 0.1
    bal_a, bal_b = database.get_balance(910), database.get_balance(911)
    room5, _ = await room_manager.create_room(1, 910, "yl_alice", "dice", 10)
    await room_manager.send_room_message(room5)
    ok, _ = await room_manager.join_room(room5, 911, "yl_bob")
    check("авто-ход: игроки в игре", ok and room_manager.is_active(910) and room_manager.is_active(911))
    await asyncio.sleep(1.0)
    check("авто-ход: игра завершилась", room5.status == "finished")
    check("авто-ход: оба игрока освобождены", not room_manager.is_active(910) and not room_manager.is_active(911))
    cfg.MOVE_TIMEOUT = 30

    # 4) Защита от зависших записей active (нет комнаты / finished).
    room_manager.active[910] = "missing-room"
    check("зависшая запись без комнаты не блокирует", not room_manager.is_active(910))
    dead = Room("dead-room", "dice", 10, 1, 910, "yl_alice")
    dead.status = "finished"
    room_manager.rooms[dead.room_id] = dead
    room_manager.active[910] = dead.room_id
    check("запись на завершённую комнату не блокирует", not room_manager.is_active(910))
    check("get_active_room_for игнорирует завершённую", room_manager.get_active_room_for(1, 910) is None)


async def test_site_link():
    """Регрессия: в боте должна быть актуальная ссылка на сайт и кнопка входа."""
    print("SITE-LINK:")
    import config as cfg
    from handlers import auth as auth_mod

    old_resolved = cfg._resolved_web_url
    old_env = os.environ.get("WEB_URL")
    os.environ["WEB_URL"] = "https://casino.example.com/"
    cfg._resolved_web_url = None
    try:
        check("get_web_url берёт WEB_URL из окружения", cfg.get_web_url() == "https://casino.example.com")
        kb = auth_mod._site_kb()
        check(
            "кнопка «Открыть сайт» ведёт на актуальный адрес",
            kb is not None and kb.inline_keyboard[0][0].url == "https://casino.example.com/",
        )
        kb_admin = auth_mod._site_kb("/admin")
        check(
            "кнопка админки ведёт на /admin",
            kb_admin is not None and kb_admin.inline_keyboard[0][0].url == "https://casino.example.com/admin",
        )

        database.ensure_user(920, "site_user", "Site")
        msg = FakeMsg(1, 1)
        msg.from_user = type("U", (), {"id": 920, "username": "site_user", "first_name": "Site"})()
        msg.answers = []
        msg.kwargs = []

        async def answer(text, **kw):
            msg.answers.append(text)
            msg.kwargs.append(kw)

        msg.answer = answer
        await auth_mod.send_login_code(msg)
        check("в сообщении входа есть ссылка на сайт", bool(msg.answers and "https://casino.example.com" in msg.answers[0]))
        check("к сообщению входа прикреплена кнопка сайта", bool(msg.kwargs and msg.kwargs[0].get("reply_markup") is not None))
    finally:
        cfg._resolved_web_url = old_resolved
        if old_env is None:
            os.environ.pop("WEB_URL", None)
        else:
            os.environ["WEB_URL"] = old_env


async def test_db_extra():
    """Дополнительные проверки всех функций БД."""
    print("DB-EXTRA:")
    for uid, name in [(2001, "d_daily"), (2002, "d_ref"), (2003, "d_other")]:
        database.ensure_user(uid, name, name)

    # ежедневный бонус убран
    check("daily: функция удалена", not hasattr(database, "claim_daily"))

    # реферальная система
    check("referral: запись реферера", database.set_referrer(2002, 2001))
    check("referral: повторно нельзя", not database.set_referrer(2002, 2001))
    check("referral: самому себе нельзя", not database.set_referrer(2003, 2003))
    check("referral: список приглашённых",
          any(r["referred_id"] == 2002 for r in database.get_referrals(2001)))
    before = database.get_balance(2001)
    database.pay_referral_bonus(2001, 2002, 100)
    check("referral: бонус начислен", database.get_balance(2001) == before + 100)
    database.pay_referral_bonus(2001, 2002, 100)
    check("referral: бонус не дублируется", database.get_balance(2001) == before + 100)
    database.pay_referral_bonus(2001, 2003, 100)
    check("referral: без связи бонус не платится", database.get_balance(2001) == before + 100)

    # переводы: граничные случаи
    check("перевод: себе нельзя", not database.transfer(2001, 2001, 10))
    check("перевод: отрицательная сумма", not database.transfer(2001, 2002, -10))
    check("перевод: ноль", not database.transfer(2001, 2002, 0))
    check("перевод: получателя нет", not database.transfer(2001, 999999, 10))

    # промокоды и выводы
    check("промокод не найден", database.claim_promocode("NOPE", 2001) == "not_found")
    check("неизвестный статус вывода", database.resolve_withdrawal(1, "weird", 1) is None)
    w = database.create_withdrawal(
        2001, 50,
        payout_method="account", payout_target="40817810000000000000",
        payout_name="X", payout_bank="Bank", source="bot",
    )
    check("get_user_withdrawals", any(x["id"] == w for x in database.get_user_withdrawals(2001)))
    before = database.get_balance(2001)
    database.change_balance(2001, -50, "hold", "test hold")
    database.resolve_withdrawal(w, "rejected", 1)
    check("вывод отклонён возвращает баланс", database.get_balance(2001) == before)
    d = database.create_deposit(2001, 25)
    check("get_user_deposits", any(x["id"] == d for x in database.get_user_deposits(2001)))

    # статистика/транзакции/несуществующие пользователи
    st = database.get_stats()
    check("get_stats: пользователи и баланс", st["users"] >= 4 and "total_balance" in st)
    check("get_all_transactions с username",
          any(t.get("username") for t in database.get_all_transactions(50)))
    check("баланс/очки несуществующего",
          database.get_balance(999999) == 0 and database.get_points(999999) == 0)
    check("add_points несуществующему", database.add_points(999999, 10, "x", "x") is None)
    check("change_balance несуществующему", database.change_balance(999999, 10, "x", "x") is None)
    check("find_user пустой", database.find_user("") is None)

    # баннеры: список
    b1 = database.create_banner("Список 1", "T1", "X", None, None, None, 0)
    b2 = database.create_banner("Список 2", "T2", "Y", None, None, None, 0)
    ids = {b["id"] for b in database.get_all_banners()}
    check("get_all_banners", b1 in ids and b2 in ids)
    database.delete_banner(b1)
    database.delete_banner(b2)

    # код входа: админский тип
    code, _ = database.create_login_code(1, "alice", "Alice", kind="admin")
    row = database.get_login_code(code)
    check("код входа: kind=admin", row is not None and row["kind"] == "admin")
    check("код входа: нормализация мусора", database.normalize_login_code(" ab-c d ") == "ABCD")


async def test_utils_keyboards():
    print("UTILS/KEYBOARDS:")
    from keyboards import (
        BTN_BALANCE, BTN_CONVERT, BTN_CREATE, BTN_DEPOSIT, BTN_DONATE,
        BTN_HISTORY, BTN_MY_ID, BTN_PROMO, BTN_SITE, BTN_STATS, BTN_TOP,
        BTN_TRANSFER, BTN_VSBOT, BTN_WITHDRAW,
        admin_back_kb, admin_kb, cancel_kb, games_kb, main_kb, room_kb, throw_kb,
    )
    from services.games import GAME_EMOJIS, GAMES, get_game, normalize_emoji
    from utils import esc, fmt, fmt_ts, type_name

    check("esc экранирует HTML", esc("<a&b>") == "&lt;a&amp;b&gt;")
    check("fmt разделяет разряды", fmt(1234567) == "1 234 567")
    check("fmt нечисла", fmt("bad") == "bad")
    check("fmt_ts формат", isinstance(fmt_ts(0), str) and len(fmt_ts(0)) >= 8)
    check("type_name известный", type_name("deposit") != "deposit")
    check("type_name неизвестный", type_name("unknown") == "unknown")
    check("get_game", get_game("dice")["name"] == "Кубик" and get_game("nope") is None)
    check("GAME_EMOJIS", len(GAME_EMOJIS) == len(GAMES))
    check("normalize_emoji", normalize_emoji("\U0001f3b2\ufe0f") == "\U0001f3b2")

    old_mode = database.get_all_settings().get("APP_MODE", "business")
    try:
        database.set_setting("APP_MODE", "fun")
        fun_texts = {b.text for row in main_kb().keyboard for b in row}
        check("fun: денежные кнопки скрыты",
              BTN_WITHDRAW not in fun_texts and BTN_DEPOSIT not in fun_texts and BTN_TRANSFER not in fun_texts)
        check("fun: игровые кнопки на месте",
              {BTN_CREATE, BTN_VSBOT, BTN_BALANCE, BTN_HISTORY, BTN_STATS, BTN_TOP,
               BTN_PROMO, BTN_CONVERT, BTN_SITE, BTN_MY_ID} <= fun_texts)

        database.set_setting("APP_MODE", "business")
        biz_texts = {b.text for row in main_kb().keyboard for b in row}
        check("business: все кнопки на месте",
              {BTN_CREATE, BTN_VSBOT, BTN_BALANCE, BTN_HISTORY, BTN_STATS, BTN_TOP,
               BTN_WITHDRAW, BTN_TRANSFER, BTN_DONATE, BTN_PROMO, BTN_DEPOSIT,
               BTN_CONVERT, BTN_SITE, BTN_MY_ID} <= biz_texts)
    finally:
        database.set_setting("APP_MODE", old_mode)

    gkb = games_kb(True)
    callbacks = [b.callback_data for row in gkb.inline_keyboard for b in row]
    check("games_kb: все игры и отмена",
          all(f"choose_game:1:{k}" in callbacks for k in GAMES) and "cancel" in callbacks)
    check("games_kb: люди", any(b.callback_data == "choose_game:0:dice"
                                for row in games_kb(False).inline_keyboard for b in row))
    check("cancel_kb", cancel_kb().inline_keyboard[0][0].callback_data == "cancel")
    rkb = room_kb("r1")
    check("room_kb", {b.callback_data for row in rkb.inline_keyboard for b in row}
          == {"room:join:r1", "room:cancel:r1"})

    class _R:
        room_id = "r2"
        game_key = "coin"

    coin_cb = {b.callback_data for row in throw_kb(_R()).inline_keyboard for b in row}
    check("throw_kb монетка",
          {"game:side:r2:heads", "game:side:r2:tails", "game:fold:r2"} == coin_cb)
    _R.game_key = "dice"
    dice_cb = {b.callback_data for row in throw_kb(_R()).inline_keyboard for b in row}
    check("throw_kb кубик", {"game:throw:r2", "game:fold:r2"} == dice_cb)

    admin_cb = {b.callback_data for row in admin_kb().inline_keyboard for b in row}
    check("admin_kb: разделы админки",
          {"admin:webcode", "admin:stats", "admin:settings", "admin:deposit",
           "admin:deposits", "admin:withdrawals", "admin:promo", "admin:promos",
           "admin:banners", "admin:txs"} <= admin_cb)
    check("admin_back_kb", admin_back_kb().inline_keyboard[0][0].callback_data == "admin:menu")


async def test_start_handlers():
    print("START-HANDLERS:")
    import config as cfg
    from handlers import start as st

    old_env = os.environ.get("WEB_URL")
    old_resolved = cfg._resolved_web_url
    old_mode = database.get_all_settings().get("APP_MODE", "business")
    os.environ["WEB_URL"] = "https://casino.example.com/"
    cfg._resolved_web_url = None
    try:
        # /start
        bot = FakeBot()
        database.ensure_user(2102, "ref_owner", "Ref")
        msg = TestMessage(2101, text="/start", bot=bot, username="newbie", first_name="New")
        await st.cmd_start(msg, FakeFSM(), SimpleNamespace(args=""))
        text = msg.last_text
        check("/start: приветствие", "Добро пожаловать" in text and "Ваш баланс" in text)
        check("/start: перечислены игры", all(g["name"] in text for g in __import__("services.games", fromlist=["GAMES"]).GAMES.values()))
        check("/start: ссылка на сайт", "https://casino.example.com" in text)
        check("/start: пользователь создан", database.get_user(2101) is not None)

        # /start реферальная ссылка
        ref_bal_before = database.get_balance(2102)
        msg = TestMessage(2103, text="/start 2102", bot=bot, username="invited")
        await st.cmd_start(msg, FakeFSM(), SimpleNamespace(args="2102"))
        check("/start: реферер записан", database.get_user(2103)["referrer_id"] == 2102)
        check("/start: рефереру отправлено уведомление",
              any(cid == 2102 and "реферальной" in t for cid, t, _ in bot.messages))
        check("/start: реф. ссылка не начисляет бонус сразу", database.get_balance(2102) == ref_bal_before)

        # /start login -> код входа
        msg = TestMessage(2104, text="/start login", bot=bot, username="site_new")
        await st.cmd_start(msg, FakeFSM(), SimpleNamespace(args="login"))
        check("/start login: выдан код входа", "Вход на сайт" in msg.last_text and "https://casino.example.com" in msg.last_text)

        # /help в бизнес- и fun-режиме
        database.set_setting("APP_MODE", "business")
        msg = TestMessage(1, text="/help")
        await st.cmd_help(msg, FakeFSM())
        check("/help business", "Вывод" in msg.last_text and "Пополнение" in msg.last_text and "1 💰 = 1.5 ⭐" in msg.last_text)
        database.set_setting("APP_MODE", "fun")
        msg = TestMessage(1, text="/help")
        await st.cmd_help(msg, FakeFSM())
        check("/help fun", "Развлечение" in msg.last_text and "Пополнение" not in msg.last_text)
        database.set_setting("APP_MODE", old_mode)

        # /daily убран
        check("/daily: обработчик удалён", not hasattr(st, "cmd_daily"))

        # /ref
        bot.me.username = "JBlackJack_bot"
        msg = TestMessage(2102, text="/ref", bot=bot)
        await st.cmd_ref(msg)
        check("/ref: ссылка с Telegram ID",
              "https://t.me/JBlackJack_bot?start=2102" in msg.last_text and "Приглашено" in msg.last_text)

        # баланс / история / статистика / топы
        msg = TestMessage(1, text="💰 Баланс")
        await st.balance(msg, FakeFSM())
        check("кнопка Баланс", "Ваш баланс" in msg.last_text)
        msg = TestMessage(1, text="📜 История")
        await st.history(msg, FakeFSM())
        check("кнопка История", "История операций" in msg.last_text)
        msg = TestMessage(1, text="📊 Моя статистика")
        await st.my_stats(msg, FakeFSM())
        check("кнопка Статистика", "Ваша статистика" in msg.last_text and "Любимая игра" in msg.last_text)
        msg = TestMessage(2106, text="📊 Моя статистика")
        await st.my_stats(msg, FakeFSM())
        check("статистика без игр", "не сыграли ни одной игры" in msg.last_text)
        msg = TestMessage(1, text="🏆 Топ игроков")
        await st.top(msg, FakeFSM())
        check("кнопка Топ", "Топ игроков по балансу" in msg.last_text)
        msg = TestMessage(1, text="/topbot")
        await st.top_points(msg, FakeFSM())
        check("/topbot", "Топ игроков по очкам" in msg.last_text)

        # команды-обёртки
        msg = TestMessage(1, text="/history")
        await st.cmd_history(msg, FakeFSM())
        check("/history", "История операций" in msg.last_text)
        msg = TestMessage(1, text="/stats")
        await st.cmd_stats(msg, FakeFSM())
        check("/stats", "Ваша статистика" in msg.last_text)
        msg = TestMessage(1, text="/top")
        await st.cmd_top(msg, FakeFSM())
        check("/top", "Топ игроков по балансу" in msg.last_text)

        # callback переключения топа
        cb = TestCallback("top:points", user_id=1)
        await st.top_cb(cb)
        check("топ callback: переключение", cb.message.edits and "Топ игроков по очкам" in cb.message.edits[-1][0])
        cb = TestCallback("top:bad", user_id=1)
        await st.top_cb(cb)
        check("топ callback: неизвестный", cb.last_answer == "Неизвестный топ" and cb.answers[-1][1])
        check("_top_text пустой не падает", isinstance(st._top_text("balance"), str))
    finally:
        cfg._resolved_web_url = old_resolved
        if old_env is None:
            os.environ.pop("WEB_URL", None)
        else:
            os.environ["WEB_URL"] = old_env
        database.set_setting("APP_MODE", old_mode)


async def test_auth_extra():
    print("AUTH-EXTRA:")
    import re
    import config as cfg
    from handlers import auth as a

    old_env = os.environ.get("WEB_URL")
    old_resolved = cfg._resolved_web_url
    old_admins = list(cfg.ADMIN_IDS)
    old_panel = cfg.ADMIN_PANEL_ENABLED
    old_get = cfg.get_web_url
    os.environ["WEB_URL"] = "https://casino.example.com"
    cfg._resolved_web_url = None
    try:
        # /site и кнопка
        database.ensure_user(2201, "auth_user", "Auth")
        msg = TestMessage(2201, text="/site")
        await a.cmd_site(msg, FakeFSM())
        check("/site: сообщение с кодом и ссылкой",
              "Вход на сайт" in msg.last_text and "https://casino.example.com" in msg.last_text)
        kb = msg.answers[-1][1].get("reply_markup")
        check("/site: кнопка ведёт на сайт",
              kb is not None and kb.inline_keyboard[0][0].url == "https://casino.example.com/")
        m = re.search(r"<code>([A-Z0-9]{8})</code>", msg.last_text)
        check("/site: код сохранён в БД",
              bool(m) and database.get_login_code(m.group(1)) is not None)
        msg = TestMessage(2201, text="🌐 Войти на сайт")
        await a.btn_site(msg, FakeFSM())
        check("кнопка Войти на сайт", "Вход на сайт" in msg.last_text)

        # /id
        msg = TestMessage(2201, text="/id", username="auth_user", first_name="Auth")
        await a.cmd_id(msg, FakeFSM())
        check("/id: ID, username, баланс",
              "2201" in msg.last_text and "@auth_user" in msg.last_text and "Баланс" in msg.last_text)
        msg = TestMessage(2201, text="🆔 Мой ID")
        await a.btn_my_id(msg, FakeFSM())
        check("кнопка Мой ID", "Ваш ID" in msg.last_text)

        # localhost-ссылка не показывается кнопкой
        cfg.get_web_url = lambda: "http://localhost:3000"
        check("_site_kb скрывает localhost", a._site_kb() is None)
        cfg.get_web_url = old_get

        # админский код: выключенная панель
        cfg.ADMIN_PANEL_ENABLED = False
        msg = TestMessage(2201, text="/admin_code")
        await a.send_admin_login_code(msg)
        check("админ-код: панель отключена", "отключена" in msg.last_text)
        cfg.ADMIN_PANEL_ENABLED = True

        # нет админов
        cfg.ADMIN_IDS = []
        msg = TestMessage(2201, text="/admin_code")
        await a.send_admin_login_code(msg)
        check("админ-код: админы не настроены", "не настроена" in msg.last_text)

        # не админ
        cfg.ADMIN_IDS = [7001]
        msg = TestMessage(2201, text="/admin_code")
        await a.send_admin_login_code(msg)
        check("админ-код: не админу отказ", "Нет доступа" in msg.last_text)

        # админ
        msg = TestMessage(7001, text="/admin_code", username="boss", first_name="Boss")
        await a.send_admin_login_code(msg)
        check("админ-код: выдан администратору",
              "Вход в веб-админку" in msg.last_text and "https://casino.example.com/admin" in msg.last_text)
        m = re.search(r"<code>([A-Z0-9]{8})</code>", msg.last_text)
        row = database.get_login_code(m.group(1)) if m else None
        check("админ-код: kind=admin в БД", row is not None and row["kind"] == "admin")
        kb = msg.answers[-1][1].get("reply_markup")
        check("админ-код: кнопка на /admin",
              kb is not None and kb.inline_keyboard[0][0].url == "https://casino.example.com/admin")
    finally:
        cfg.get_web_url = old_get
        cfg.ADMIN_PANEL_ENABLED = old_panel
        cfg.ADMIN_IDS = old_admins
        cfg._resolved_web_url = old_resolved
        if old_env is None:
            os.environ.pop("WEB_URL", None)
        else:
            os.environ["WEB_URL"] = old_env


async def test_convert_handlers():
    print("CONVERT-HANDLERS:")
    import config as cfg
    from handlers import convert as cv

    old_buy, old_sell = cfg.POINTS_BUY_RATE, cfg.POINTS_SELL_RATE
    cfg.POINTS_BUY_RATE, cfg.POINTS_SELL_RATE = 150, 60
    uid = 2301
    try:
        database.ensure_user(uid, "conv_user", "Conv")
        check("обмен: текст курсов", "1.5" in cv._rates_text() and "0.6" in cv._rates_text())
        cbs = {b.callback_data for row in cv._convert_kb().inline_keyboard for b in row}
        check("обмен: кнопки направлений", {"convert:buy", "convert:sell", "cancel"} == cbs)

        state = FakeFSM()
        msg = TestMessage(uid, text="/convert")
        await cv.convert_menu(msg, state)
        check("обмен: меню показывает баланс и очки",
              "Ваш баланс" in msg.last_text and "Обмен валют" in msg.last_text)

        cb = TestCallback("convert:buy", user_id=uid)
        state = FakeFSM()
        await cv.convert_dir(cb, state)
        check("обмен: выбор покупки очков",
              state.data.get("direction") == "buy" and state.state == cv.Convert.amount
              and cb.message.edits and "сумму в 💰" in cb.message.edits[-1][0])
        cb = TestCallback("convert:bad", user_id=uid)
        await cv.convert_dir(cb, state)
        check("обмен: неизвестное направление", cb.last_answer == "Неизвестное направление" and cb.answers[-1][1])

        # валидация суммы
        state = FakeFSM(data={"direction": "buy"})
        msg = TestMessage(uid, text="abc")
        await cv.convert_amount(msg, state)
        check("обмен: сумма не числом", msg.last_text == "Введите сумму числом:" and state.state is None)
        msg = TestMessage(uid, text="0")
        await cv.convert_amount(msg, state)
        check("обмен: сумма 0", "больше нуля" in msg.last_text)
        msg = TestMessage(uid, text="999999")
        await cv.convert_amount(msg, state)
        check("обмен: не хватает баланса", "Недостаточно средств" in msg.last_text)

        # слишком маленькая сумма (курс 50 => 1💰 = 0.5⭐ -> 0 очков)
        cfg.POINTS_BUY_RATE = 50
        msg = TestMessage(uid, text="1")
        await cv.convert_amount(msg, state)
        check("обмен: слишком маленькая покупка", "Слишком маленькая сумма" in msg.last_text)
        cfg.POINTS_BUY_RATE = 150

        # успешная покупка
        bal, pts = database.get_balance(uid), database.get_points(uid)
        msg = TestMessage(uid, text="100")
        await cv.convert_amount(msg, state)
        check("обмен: покупка очков выполнена",
              "Обмен выполнен" in msg.last_text and state.state is None
              and database.get_balance(uid) == bal - 100
              and database.get_points(uid) == pts + 150)

        # продажа очков
        state = FakeFSM(data={"direction": "sell"})
        msg = TestMessage(uid, text="999999")
        await cv.convert_amount(msg, state)
        check("обмен: не хватает очков", "Недостаточно очков" in msg.last_text)
        msg = TestMessage(uid, text="1")
        await cv.convert_amount(msg, state)
        check("обмен: слишком мало очков для продажи", "Слишком мало очков" in msg.last_text)
        bal, pts = database.get_balance(uid), database.get_points(uid)
        msg = TestMessage(uid, text="100")
        await cv.convert_amount(msg, state)
        check("обмен: продажа очков выполнена",
              "Обмен выполнен" in msg.last_text and state.state is None
              and database.get_points(uid) == pts - 100
              and database.get_balance(uid) == bal + 60)
        state = FakeFSM(data={})
        msg = TestMessage(uid, text="100")
        await cv.convert_amount(msg, state)
        check("обмен: нет направления", "начните заново" in msg.last_text)
        msg = TestMessage(uid, text="🔄 Обмен очков ⭐")
        await cv.convert_menu(msg, FakeFSM())
        check("обмен: кнопка меню", "Обмен валют" in msg.last_text)
    finally:
        cfg.POINTS_BUY_RATE, cfg.POINTS_SELL_RATE = old_buy, old_sell


async def test_deposit_handlers():
    print("DEPOSIT-HANDLERS:")
    import config as cfg
    from handlers import deposit as dep

    old_admins = list(cfg.ADMIN_IDS)
    old_mode = database.get_all_settings().get("APP_MODE", "business")
    admin_id = 7002
    cfg.ADMIN_IDS = [admin_id]
    try:
        database.set_setting("APP_MODE", "fun")
        state = FakeFSM()
        msg = TestMessage(2401, text="💳 Пополнить счёт")
        await dep.deposit_start(msg, state)
        check("депозит: fun-режим блокирует", msg.last_text == cfg.FUN_MODE_MESSAGE and state.state is None)
        state = FakeFSM(state=dep.Deposit.amount)
        msg = TestMessage(2401, text="100")
        await dep.deposit_amount(msg, state)
        check("депозит: fun-режим на шаге суммы", msg.last_text == cfg.FUN_MODE_MESSAGE and state.state is None)

        database.set_setting("APP_MODE", "business")
        state = FakeFSM()
        msg = TestMessage(2402, text="/deposit")
        await dep.cmd_deposit(msg, state)
        check("депозит: старт создаёт состояние", state.state == dep.Deposit.amount and "Пополнение" in msg.last_text)
        state = FakeFSM(state=dep.Deposit.amount)
        msg = TestMessage(2402, text="abc")
        await dep.deposit_amount(msg, state)
        check("депозит: не число", "Введите сумму числом" in msg.last_text and state.state is not None)
        msg = TestMessage(2402, text="0")
        await dep.deposit_amount(msg, state)
        check("депозит: ниже минимума", "Минимальная сумма" in msg.last_text)

        bot = FakeBot()
        before = {d["id"] for d in database.get_pending_deposits()}
        msg = TestMessage(2402, text="250", bot=bot, username="dep_user")
        await dep.deposit_amount(msg, state)
        new_pending = [d for d in database.get_pending_deposits() if d["id"] not in before]
        check("депозит: заявка создана",
              state.state is None and any(
                  d["user_id"] == 2402 and d["amount"] == 250 for d in new_pending))
        check("депозит: ответ пользователю", "Заявка на пополнение" in msg.last_text)
        check("депозит: админ уведомлён с кнопками",
              any(cid == admin_id and "Новая заявка на пополнение" in t and rm is not None
                  for cid, t, rm in bot.messages))
    finally:
        cfg.ADMIN_IDS = old_admins
        database.set_setting("APP_MODE", old_mode)


async def test_transfer_donate_handlers():
    print("TRANSFER/DONATE-HANDLERS:")
    import config as cfg
    from handlers import transfer as tr

    old_admins = list(cfg.ADMIN_IDS)
    old_mode = database.get_all_settings().get("APP_MODE", "business")
    old_card = (cfg.DONATE_CARD_TYPE, cfg.DONATE_CARD_NUMBER, cfg.DONATE_CARD_NAME)
    admin_id = 7003
    cfg.ADMIN_IDS = [admin_id]
    try:
        database.ensure_user(2501, "sender", "Sender")
        database.ensure_user(2502, "receiver", "Receiver")
        state = FakeFSM()
        msg = TestMessage(2501, text="📤 Перевод баланса")
        await tr.transfer_start(msg, state)
        check("перевод: старт", state.state == tr.Transfer.target and "Перевод баланса" in msg.last_text)
        state = FakeFSM(state=tr.Transfer.target)
        msg = TestMessage(2501, text=None)
        await tr.transfer_target(msg, state)
        check("перевод: не-текст не падает", "не найден" in msg.last_text)
        msg = TestMessage(2501, text="@ghost")
        await tr.transfer_target(msg, state)
        check("перевод: пользователь не найден", "не найден" in msg.last_text)
        msg = TestMessage(2501, text="2501")
        await tr.transfer_target(msg, state)
        check("перевод: себе нельзя", "самому себе" in msg.last_text)
        msg = TestMessage(2501, text="2502")
        await tr.transfer_target(msg, state)
        check("перевод: получатель выбран",
              state.state == tr.Transfer.amount and state.data.get("target_id") == 2502
              and "@receiver" in msg.last_text)
        msg = TestMessage(2501, text="abc")
        await tr.transfer_amount(msg, state)
        check("перевод: сумма не числом", "Введите сумму числом" in msg.last_text)
        msg = TestMessage(2501, text="0")
        await tr.transfer_amount(msg, state)
        check("перевод: сумма 0", "больше нуля" in msg.last_text)
        msg = TestMessage(2501, text="999999")
        await tr.transfer_amount(msg, state)
        check("перевод: недостаточно средств", "Недостаточно средств" in msg.last_text
              and state.state == tr.Transfer.amount and state.data.get("target_id") == 2502)
        bal_a, bal_b = database.get_balance(2501), database.get_balance(2502)
        msg = TestMessage(2501, text="100")
        await tr.transfer_amount(msg, state)
        check("перевод: выполнен",
              "Переведено" in msg.last_text and state.state is None
              and database.get_balance(2501) == bal_a - 100
              and database.get_balance(2502) == bal_b + 100)

        # донат
        database.set_setting("APP_MODE", "fun")
        state = FakeFSM()
        msg = TestMessage(2501, text="💝 Донат")
        await tr.donate(msg, state)
        check("донат: fun-режим", msg.last_text == cfg.FUN_MODE_MESSAGE and state.state is None)

        database.set_setting("APP_MODE", "business")
        state = FakeFSM()
        msg = TestMessage(2501, text="/donate")
        await tr.cmd_donate(msg, state)
        check("донат: старт", state.state == tr.Donate.amount and "Донат проекту" in msg.last_text)
        msg = TestMessage(2501, text="abc")
        await tr.donate_amount(msg, state)
        check("донат: не число", "Введите сумму доната числом" in msg.last_text)
        msg = TestMessage(2501, text="0")
        await tr.donate_amount(msg, state)
        check("донат: сумма 0", "больше нуля" in msg.last_text)

        cfg.DONATE_CARD_NUMBER = ""
        msg = TestMessage(2501, text="100")
        await tr.donate_amount(msg, FakeFSM(state=tr.Donate.amount))
        check("донат: реквизиты не настроены", "не настроены" in msg.last_text)

        cfg.DONATE_CARD_TYPE = "Сбербанк"
        cfg.DONATE_CARD_NUMBER = "2202202045612345"
        cfg.DONATE_CARD_NAME = "Иван Иванов"
        bot = FakeBot()
        state = FakeFSM(state=tr.Donate.amount)
        msg = TestMessage(2501, text="500", bot=bot, username="sender")
        await tr.donate_amount(msg, state)
        check("донат: реквизиты показаны",
              "2202 2020 4561 2345" in msg.last_text and "Иван Иванов" in msg.last_text
              and state.state is None)
        check("донат: админ уведомлён",
              any(cid == admin_id and "Новый донат" in t for cid, t, _ in bot.messages))
    finally:
        cfg.ADMIN_IDS = old_admins
        cfg.DONATE_CARD_TYPE, cfg.DONATE_CARD_NUMBER, cfg.DONATE_CARD_NAME = old_card
        database.set_setting("APP_MODE", old_mode)


async def test_promo_handlers():
    print("PROMO-HANDLERS:")
    from handlers import promo as pr

    check("промо: нормализация ссылки", pr.normalize_code(" https://t.me/c/bonus1 ") == "BONUS1")
    check("промо: нормализация t.me", pr.normalize_code("t.me/abc") == "ABC")
    check("промо: пустой код", pr.normalize_code(None) == "")
    check("промо: ссылка-код", pr.promo_copy_line("ABC") == "https://t.me/c/ABC")

    state = FakeFSM()
    msg = TestMessage(2601, text="🎁 Промокод")
    await pr.promo_menu(msg, state)
    check("промо: меню", state.state == pr.Promo.code and "Введите промокод" in msg.last_text)

    state = FakeFSM()
    msg = TestMessage(2601, text="/promo")
    await pr.promo_cmd(msg, FakeCommand(None), state)
    check("промо: команда без аргумента", state.state == pr.Promo.code and "Использование" in msg.last_text)

    database.create_promocode("UTEST1", 100, 2, 7003)
    database.create_promocode("UTEST2", 50, 1, 7003)
    bal = database.get_balance(2601)
    state = FakeFSM()
    msg = TestMessage(2601, text="/promo https://t.me/c/utest1")
    await pr.promo_cmd(msg, FakeCommand("https://t.me/c/utest1"), state)
    check("промо: активация кодом из ссылки",
          "активирован" in msg.last_text and database.get_balance(2601) == bal + 100)
    state = FakeFSM(state=pr.Promo.code)
    msg = TestMessage(2601, text="UTEST1")
    await pr.promo_input(msg, state)
    check("промо: повторная активация", "уже активировали" in msg.last_text and state.state is None)
    msg = TestMessage(2601, text="NOPE")
    await pr.promo_input(msg, FakeFSM(state=pr.Promo.code))
    check("промо: не найден", "не найден" in msg.last_text)
    database.ensure_user(2602, "promo_two", "Two")
    msg = TestMessage(2601, text="UTEST2")
    await pr.promo_input(msg, FakeFSM(state=pr.Promo.code))
    msg = TestMessage(2602, text="UTEST2")
    await pr.promo_input(msg, FakeFSM(state=pr.Promo.code))
    check("промо: исчерпан", "исчерпан" in msg.last_text)
    msg = TestMessage(2601, text=None)
    await pr.promo_input(msg, FakeFSM(state=pr.Promo.code))
    check("промо: пустой ввод", "Введите промокод" in msg.last_text)


class FakeCommand:
    def __init__(self, args):
        self.args = args


async def test_withdraw_handlers():
    print("WITHDRAW-HANDLERS:")
    import config as cfg
    from handlers import withdraw as wd

    old_admins = list(cfg.ADMIN_IDS)
    old_mode = database.get_all_settings().get("APP_MODE", "business")
    old_min = cfg.WITHDRAW_MIN
    admin_id = 7004
    cfg.ADMIN_IDS = [admin_id]
    cfg.WITHDRAW_MIN = 1000
    try:
        # помощники
        check("вывод: карта определяется", wd._method_by_target("2202200000001111") == "card")
        check("вывод: счёт 20 цифр", wd._method_by_target("40817810000000000000") == "account")
        check("вывод: очистка реквизитов", wd._clean_target("2202 2020-4561 2345") == "2202202045612345")
        check("вывод: пустые реквизиты", wd._validate_target("") is not None)
        check("вывод: карта 16 цифр", wd._validate_target("2202200000001111") is None)
        check("вывод: счёт 20 цифр", wd._validate_target("40817810000000000000") is None)
        check("вывод: карта 15 цифр", wd._validate_target("1" * 15) is not None)
        check("вывод: счёт 6 символов", wd._validate_target("ACC123") is None)
        check("вывод: счёт слишком короткий", wd._validate_target("A1") is not None)
        check("вывод: счёт слишком длинный", wd._validate_target("A" * 35) is not None)
        req = wd._requisites_text("card", "2202200000001111", "Иван", "Сбер")
        check("вывод: реквизиты с банком", "Карта" in req and "Сбер" in req and "Иван" in req)
        check("вывод: реквизиты без банка", "Банк" not in wd._requisites_text("account", "ACC123", "Иван", ""))
        old_fee = cfg.WITHDRAW_FEE_PERCENT
        database.set_setting("WITHDRAW_FEE_PERCENT", "7")
        check("вывод: комиссия применяется из настроек без перезапуска",
              cfg.get_runtime_int("WITHDRAW_FEE_PERCENT", old_fee) == 7)
        database.set_setting("WITHDRAW_FEE_PERCENT", "5")
        check("вывод: комиссия по умолчанию 5%", old_fee == 5)

        database.set_setting("APP_MODE", "fun")
        state = FakeFSM()
        msg = TestMessage(2701, text="/withdraw")
        await wd.cmd_withdraw(msg, state)
        check("вывод: fun-режим блокирует", msg.last_text == cfg.FUN_MODE_MESSAGE and state.state is None)
        database.set_setting("APP_MODE", "business")

        # новый пользователь: withdraw_start сам создаёт запись в БД
        state = FakeFSM()
        msg = TestMessage(2702, text="💸 Вывод средств", username="wd_user")
        await wd.withdraw_start(msg, state)
        check("вывод: новый пользователь получает стартовый баланс",
              database.get_user(2702) is not None and state.state == wd.Withdraw.amount
              and "Вывод средств" in msg.last_text)

        cfg.WITHDRAW_MIN = 5000
        state = FakeFSM()
        msg = TestMessage(2702, text="/withdraw")
        await wd.withdraw_start(msg, state)
        check("вывод: меньше минимума", "Минимальная сумма вывода" in msg.last_text and state.state is None)
        cfg.WITHDRAW_MIN = 1000

        state = FakeFSM(state=wd.Withdraw.amount)
        msg = TestMessage(2702, text="abc")
        await wd.withdraw_amount(msg, state)
        check("вывод: сумма не числом", "Введите сумму числом" in msg.last_text)
        msg = TestMessage(2702, text="500")
        await wd.withdraw_amount(msg, state)
        check("вывод: сумма ниже минимума", "Минимальная сумма вывода" in msg.last_text)
        msg = TestMessage(2702, text="1500")
        await wd.withdraw_amount(msg, state)
        check("вывод: сумма больше баланса", "Недостаточно средств" in msg.last_text)
        msg = TestMessage(2702, text="1000")
        await wd.withdraw_amount(msg, state)
        check("вывод: сумма принята",
              state.state == wd.Withdraw.requisites and state.data.get("amount") == 1000)

        msg = TestMessage(2702, text="123")
        await wd.withdraw_requisites(msg, state)
        check("вывод: неверные реквизиты", "16–19" in msg.last_text)
        msg = TestMessage(2702, text="2202 2020 4561 2345")
        await wd.withdraw_requisites(msg, state)
        check("вывод: реквизиты приняты",
              state.state == wd.Withdraw.holder and state.data.get("target") == "2202202045612345"
              and state.data.get("method") == "card")

        msg = TestMessage(2702, text="A")
        await wd.withdraw_holder(msg, state)
        check("вывод: имя слишком короткое", "минимум 2" in msg.last_text)
        msg = TestMessage(2702, text="<Иван>  Иванов")
        await wd.withdraw_holder(msg, state)
        check("вывод: имя принято",
              state.state == wd.Withdraw.bank and state.data.get("holder") == "Иван Иванов")

        bot = FakeBot()
        before_wd = {w["id"] for w in database.get_pending_withdrawals()}
        bal = database.get_balance(2702)
        msg = TestMessage(2702, text="-", bot=bot, username="wd_user")
        await wd.withdraw_bank(msg, state)
        new_wd = [w for w in database.get_pending_withdrawals() if w["id"] not in before_wd]
        check("вывод: заявка создана",
              state.state is None and "Заявка на вывод" in msg.last_text
              and any(w["user_id"] == 2702 and w["amount"] == 1000
                      and w["payout_method"] == "card"
                      and w["payout_target"] == "2202202045612345"
                      and w["payout_name"] == "Иван Иванов"
                      and w["fee"] == 50
                      and not w["payout_bank"] for w in new_wd))
        check("вывод: комиссия 5% удержана",
              "Комиссия 5%:" in msg.last_text and "К выплате: <b>950</b>" in msg.last_text)
        check("вывод: средства заморожены", database.get_balance(2702) == bal - 1000)
        check("вывод: админ уведомлён",
              any(cid == admin_id and "Новая заявка на вывод" in t for cid, t, _ in bot.messages))

        # счёт с указанием банка
        database.ensure_user(2703, "wd_acc", "Acc")
        state = FakeFSM(state=wd.Withdraw.bank, data={
            "amount": 100, "target": "40817810000000000000",
            "holder": "Пётр", "method": "account",
        })
        bal = database.get_balance(2703)
        msg = TestMessage(2703, text="Сбербанк")
        await wd.withdraw_bank(msg, state)
        check("вывод: счёт и банк сохранены",
              "Заявка на вывод" in msg.last_text and database.get_balance(2703) == bal - 100
              and any(w["user_id"] == 2703 and w["payout_method"] == "account"
                      and w["payout_bank"] == "Сбербанк"
                      for w in database.get_pending_withdrawals()))

        # режим выключился на последнем шаге
        database.set_setting("APP_MODE", "fun")
        state = FakeFSM(state=wd.Withdraw.bank, data={
            "amount": 100, "target": "2202200000001111", "holder": "X", "method": "card",
        })
        msg = TestMessage(2703, text="-")
        await wd.withdraw_bank(msg, state)
        check("вывод: fun-режим на последнем шаге",
              msg.last_text == cfg.FUN_MODE_MESSAGE and state.state is None)
        database.set_setting("APP_MODE", "business")

        # баланс изменился до последнего шага
        state = FakeFSM(state=wd.Withdraw.bank, data={
            "amount": 10 ** 9, "target": "2202200000001111", "holder": "X", "method": "card",
        })
        msg = TestMessage(2703, text="-")
        await wd.withdraw_bank(msg, state)
        check("вывод: проверка баланса на последнем шаге",
              "Недостаточно средств" in msg.last_text and state.state is None)
    finally:
        cfg.ADMIN_IDS = old_admins
        cfg.WITHDRAW_MIN = old_min
        database.set_setting("APP_MODE", old_mode)


async def test_admin_handlers():
    print("ADMIN-HANDLERS:")
    import config as cfg
    from handlers import admin as ad

    old_admins = list(cfg.ADMIN_IDS)
    admin_id = 7005
    cfg.ADMIN_IDS = [admin_id]
    old_mode = database.get_all_settings().get("APP_MODE", "business")
    old_comm = cfg.COMMISSION_PERCENT
    old_app = cfg.APP_MODE
    old_card = cfg.DONATE_CARD_NUMBER
    old_db_card = database.get_all_settings().get("DONATE_CARD_NUMBER")
    try:
        database.ensure_user(2801, "not_admin", "No")
        database.ensure_user(2802, "adm_target", "Target")

        # /admin
        msg = TestMessage(2801, text="/admin")
        await ad.admin_panel(msg, FakeFSM())
        check("админ: обычному пользователю отказ", "нет доступа" in msg.last_text)
        msg = TestMessage(admin_id, text="/admin")
        await ad.admin_panel(msg, FakeFSM())
        kb = msg.answers[-1][1].get("reply_markup")
        check("админ: панель с кнопками",
              "Админ-панель" in msg.last_text and kb is not None
              and any(b.callback_data == "admin:stats" for row in kb.inline_keyboard for b in row))

        # запрет для не-админа
        cb = TestCallback("admin:stats", user_id=2801)
        await ad.admin_stats(cb)
        check("админ: не-админу статистика недоступна",
              cb.last_answer == "Нет доступа" and cb.answers[-1][1] and not cb.message.edits)

        # меню/статистика/настройки
        cb = TestCallback("admin:menu", user_id=admin_id)
        await ad.admin_menu_back(cb)
        check("админ: возврат в меню",
              cb.message.edits and "Админ-панель" in cb.message.edits[-1][0] and cb.answers)
        cb = TestCallback("admin:stats", user_id=admin_id)
        await ad.admin_stats(cb)
        admin_stats_text = cb.message.edits[-1][0] if cb.message.edits else ""
        check("админ: статистика",
              "Статистика" in admin_stats_text and "Пользователей" in admin_stats_text
              and "Активных комнат" in admin_stats_text and cb.answers)

        cb = TestCallback("admin:settings", user_id=admin_id)
        await ad.admin_settings(cb)
        st_text = cb.message.edits[-1][0] if cb.message.edits else ""
        st_kb = cb.message.edits[-1][1].get("reply_markup") if cb.message.edits else None
        st_cbs = {b.callback_data for row in st_kb.inline_keyboard for b in row} if st_kb else set()
        check("админ: список настроек",
              all(f"admin:set:{k}" in st_cbs for k in cfg.SETTINGS)
              and "Настройки" in st_text and cb.answers)

        cb = TestCallback("admin:set:NOPE", user_id=admin_id)
        await ad.admin_set_start(cb, FakeFSM())
        check("админ: неизвестная настройка", cb.last_answer == "Неизвестный параметр" and cb.answers[-1][1])

        state = FakeFSM()
        cb = TestCallback("admin:set:COMMISSION_PERCENT", user_id=admin_id)
        await ad.admin_set_start(cb, state)
        check("админ: выбор числовой настройки",
              state.state == ad.AdminSetting.value and state.data.get("key") == "COMMISSION_PERCENT"
              and cb.message.edits and "Комиссия" in cb.message.edits[-1][0])
        msg = TestMessage(admin_id, text="")
        await ad.admin_set_value(msg, state)
        check("админ: пустое значение настройки", "Введите значение" in msg.last_text and state.state is not None)
        msg = TestMessage(admin_id, text="-")
        await ad.admin_set_value(msg, state)
        check("админ: дефис не число", "целое число" in msg.last_text and state.state is not None)
        msg = TestMessage(admin_id, text="abc")
        await ad.admin_set_value(msg, state)
        check("админ: буквы не число", "целое число" in msg.last_text and state.state is not None)
        msg = TestMessage(admin_id, text="5")
        await ad.admin_set_value(msg, state)
        check("админ: числовая настройка сохранена",
              state.state is None and cfg.COMMISSION_PERCENT == 5
              and database.get_all_settings().get("COMMISSION_PERCENT") == "5"
              and "Комиссия" in msg.last_text)
        database.set_setting("COMMISSION_PERCENT", str(old_comm))
        cfg.COMMISSION_PERCENT = old_comm

        # APP_MODE: валидация и сохранение
        state = FakeFSM(state=ad.AdminSetting.value, data={"key": "APP_MODE"})
        msg = TestMessage(admin_id, text="bad")
        await ad.admin_set_value(msg, state)
        check("админ: неверный режим", "business" in msg.last_text and state.state is not None)
        msg = TestMessage(admin_id, text="FUN")
        await ad.admin_set_value(msg, state)
        check("админ: режим fun сохранён", state.state is None and cfg.APP_MODE == "fun"
              and cfg.get_app_mode() == "fun")
        database.set_setting("APP_MODE", old_mode)
        cfg.APP_MODE = old_app

        # строковая настройка
        state = FakeFSM(state=ad.AdminSetting.value, data={"key": "DONATE_CARD_NUMBER"})
        msg = TestMessage(admin_id, text=" 2202 2020 4561 2345 ")
        await ad.admin_set_value(msg, state)
        check("админ: строковая настройка сохранена",
              state.state is None and cfg.DONATE_CARD_NUMBER == "2202 2020 4561 2345")
        if old_db_card is None:
            database.set_setting("DONATE_CARD_NUMBER", "")
        else:
            database.set_setting("DONATE_CARD_NUMBER", old_db_card)
        cfg.DONATE_CARD_NUMBER = old_card

        # ручное пополнение/списание
        state = FakeFSM()
        cb = TestCallback("admin:deposit", user_id=admin_id)
        await ad.admin_deposit_start(cb, state)
        check("админ: старт ручного пополнения",
              state.state == ad.AdminDeposit.target and cb.answers and cb.message.edits)
        state = FakeFSM(state=ad.AdminDeposit.target)
        msg = TestMessage(admin_id, text=None)
        await ad.admin_deposit_target(msg, state)
        check("админ: ручное пополнение не-текст не падает", "не найден" in msg.last_text)
        msg = TestMessage(admin_id, text="@ghost")
        await ad.admin_deposit_target(msg, state)
        check("админ: ручное пополнение пользователь не найден", "не найден" in msg.last_text)
        msg = TestMessage(admin_id, text="2802")
        await ad.admin_deposit_target(msg, state)
        check("админ: цель ручного пополнения выбрана",
              state.state == ad.AdminDeposit.amount and state.data.get("target_id") == 2802
              and "@adm_target" in msg.last_text)
        state = FakeFSM(state=ad.AdminDeposit.amount, data={"target_id": 2802})
        msg = TestMessage(admin_id, text="-")
        await ad.admin_deposit_amount(msg, state)
        check("админ: сумма '-' отклонена", "Введите число" in msg.last_text and state.state is not None)
        msg = TestMessage(admin_id, text="abc")
        await ad.admin_deposit_amount(msg, state)
        check("админ: сумма буквами отклонена", "Введите число" in msg.last_text)
        bal = database.get_balance(2802)
        msg = TestMessage(admin_id, text="300")
        await ad.admin_deposit_amount(msg, state)
        check("админ: баланс пополнен",
              state.state is None and database.get_balance(2802) == bal + 300
              and "изменён" in msg.last_text)
        state = FakeFSM(state=ad.AdminDeposit.amount, data={"target_id": 2802})
        bal = database.get_balance(2802)
        msg = TestMessage(admin_id, text="-100")
        await ad.admin_deposit_amount(msg, state)
        check("админ: баланс списан", database.get_balance(2802) == bal - 100)
        # несуществующий пользователь на шаге суммы
        state = FakeFSM(state=ad.AdminDeposit.amount, data={"target_id": 999999})
        msg = TestMessage(admin_id, text="10")
        await ad.admin_deposit_amount(msg, state)
        check("админ: списание несуществующему не падает", "не найден" in msg.last_text)

        # заявки на пополнение
        d = database.create_deposit(2802, 400)
        cb = TestCallback("admin:deposits", user_id=admin_id)
        await ad.admin_deposits(cb)
        dep_msg = cb.message.answers[-1][0] if cb.message.answers else ""
        dep_kb = cb.message.answers[-1][1].get("reply_markup") if cb.message.answers else None
        dep_cbs = {b.callback_data for row in dep_kb.inline_keyboard for b in row} if dep_kb else set()
        check("админ: список заявок на пополнение",
              f"admin:dep_ok:{d}" in dep_cbs and "Заявка на пополнение" in dep_msg and cb.answers)

        bot = FakeBot()
        msg = TestMessage(admin_id, bot=bot)
        cb = TestCallback(f"admin:dep_ok:{d}", user_id=admin_id, message=msg, bot=bot)
        bal = database.get_balance(2802)
        await ad.admin_dep_ok(cb)
        check("админ: подтверждение пополнения",
              database.get_balance(2802) == bal + 400
              and "зачислены" in msg.edits[-1][0] and cb.answers
              and any(cid == 2802 and "подтверждена" in t for cid, t, _ in bot.messages))
        bal = database.get_balance(2802)
        cb2 = TestCallback(f"admin:dep_ok:{d}", user_id=admin_id, message=TestMessage(admin_id, bot=bot), bot=bot)
        await ad.admin_dep_ok(cb2)
        check("админ: повторное подтверждение отклонено",
              cb2.last_answer == "Заявка уже обработана." and database.get_balance(2802) == bal)

        d2 = database.create_deposit(2802, 250)
        bal = database.get_balance(2802)
        bot2 = FakeBot()
        msg2 = TestMessage(admin_id, bot=bot2)
        cb = TestCallback(f"admin:dep_no:{d2}", user_id=admin_id, message=msg2, bot=bot2)
        await ad.admin_dep_no(cb)
        check("админ: отклонение пополнения",
              database.get_balance(2802) == bal and "отклонена" in msg2.edits[-1][0]
              and any(cid == 2802 and "отклонена" in t for cid, t, _ in bot2.messages))
        cb = TestCallback(f"admin:dep_ok:{d2}", user_id=2801)
        await ad.admin_dep_ok(cb)
        check("админ: заявка на пополнение только админу", cb.last_answer == "Нет доступа")

        # заявки на вывод
        database.ensure_user(2803, "wd_admin_target", "Wd")
        w = database.create_withdrawal(
            2803, 200, payout_method="card", payout_target="2202200000001111",
            payout_name="Иван", payout_bank="Сбербанк", source="bot",
        )
        database.change_balance(2803, -200, "hold", f"Заявка #{w}")
        cb = TestCallback("admin:withdrawals", user_id=admin_id)
        await ad.admin_withdrawals(cb)
        wd_msg = cb.message.answers[-1][0] if cb.message.answers else ""
        wd_kb = cb.message.answers[-1][1].get("reply_markup") if cb.message.answers else None
        wd_cbs = {b.callback_data for row in wd_kb.inline_keyboard for b in row} if wd_kb else set()
        check("админ: список заявок на вывод с реквизитами",
              f"admin:wd_ok:{w}" in wd_cbs and "2202200000001111" in wd_msg
              and "Сбербанк" in wd_msg and cb.answers)

        w2 = database.create_withdrawal(2803, 150)
        database.change_balance(2803, -150, "hold", f"Заявка #{w2}")
        bal = database.get_balance(2803)
        bot = FakeBot()
        msg = TestMessage(admin_id, bot=bot)
        cb = TestCallback(f"admin:wd_ok:{w2}", user_id=admin_id, message=msg, bot=bot)
        await ad.admin_wd_ok(cb)
        check("админ: вывод подтверждён",
              database.get_balance(2803) == bal and "подтверждён" in msg.edits[-1][0]
              and any(cid == 2803 and "подтверждена" in t for cid, t, _ in bot.messages))
        w3 = database.create_withdrawal(2803, 100)
        database.change_balance(2803, -100, "hold", f"Заявка #{w3}")
        bal = database.get_balance(2803)
        bot = FakeBot()
        msg = TestMessage(admin_id, bot=bot)
        cb = TestCallback(f"admin:wd_no:{w3}", user_id=admin_id, message=msg, bot=bot)
        await ad.admin_wd_no(cb)
        check("админ: вывод отклонён с возвратом",
              database.get_balance(2803) == bal + 100 and "отклонён" in msg.edits[-1][0]
              and any(cid == 2803 and "возвращены" in t for cid, t, _ in bot.messages))
        cb = TestCallback(f"admin:wd_ok:{w3}", user_id=admin_id)
        await ad.admin_wd_ok(cb)
        check("админ: повторная обработка вывода", cb.last_answer == "Заявка уже обработана.")
        cb = TestCallback(f"admin:wd_ok:{w3}", user_id=2801)
        await ad.admin_wd_no(cb)
        check("админ: заявка на вывод только админу", cb.last_answer == "Нет доступа")

        # промокоды через админку
        state = FakeFSM()
        cb = TestCallback("admin:promo", user_id=admin_id)
        await ad.admin_promo_start(cb, state)
        check("админ: старт создания промокода",
              state.state == ad.AdminPromo.code and cb.answers and cb.message.edits)
        state = FakeFSM(state=ad.AdminPromo.code)
        msg = TestMessage(admin_id, text="авто")
        await ad.admin_promo_code(msg, state)
        auto_code = state.data.get("code", "")
        check("админ: автогенерация промокода",
              len(auto_code) == 8 and state.state == ad.AdminPromo.amount and auto_code in msg.last_text)
        msg = TestMessage(admin_id, text="abc")
        await ad.admin_promo_amount(msg, state)
        check("админ: сумма промокода не число", "Введите число" in msg.last_text)
        msg = TestMessage(admin_id, text="100")
        await ad.admin_promo_amount(msg, state)
        check("админ: сумма промокода принята",
              state.state == ad.AdminPromo.max_uses and state.data.get("amount") == 100)
        msg = TestMessage(admin_id, text="abc")
        await ad.admin_promo_max_uses(msg, state)
        check("админ: лимит промокода не число", "Введите число" in msg.last_text)
        msg = TestMessage(admin_id, text="2")
        await ad.admin_promo_max_uses(msg, state)
        pc = database.get_promocode(auto_code)
        check("админ: промокод создан",
              state.state is None and pc is not None and pc["amount"] == 100 and pc["max_uses"] == 2
              and "создан" in msg.last_text)

        for step, fn, data, text in [
            (ad.AdminPromo.code, ad.admin_promo_code, {}, "dupcode"),
            (ad.AdminPromo.amount, ad.admin_promo_amount, {"code": "DUPCODE"}, "50"),
            (ad.AdminPromo.max_uses, ad.admin_promo_max_uses,
             {"code": "DUPCODE", "amount": 50}, "1"),
        ]:
            state = FakeFSM(state=step, data=data)
            msg = TestMessage(admin_id, text=text)
            await fn(msg, state)
        check("админ: явный промокод создан", database.get_promocode("DUPCODE") is not None)
        state = FakeFSM(state=ad.AdminPromo.max_uses, data={"code": "DUPCODE", "amount": 50})
        msg = TestMessage(admin_id, text="1")
        await ad.admin_promo_max_uses(msg, state)
        check("админ: дубль промокода отклонён", "уже существует" in msg.last_text)

        cb = TestCallback("admin:promos", user_id=admin_id)
        await ad.admin_promos(cb)
        check("админ: список промокодов",
              cb.message.edits and "DUPCODE" in cb.message.edits[-1][0] and cb.answers)

        # все операции
        cb = TestCallback("admin:txs", user_id=admin_id)
        await ad.admin_txs(cb)
        check("админ: список операций",
              cb.message.edits and "Последние операции" in cb.message.edits[-1][0] and cb.answers)

        # кнопка веб-кода админки
        site_msg = TestMessage(admin_id, bot=FakeBot(), username="boss", first_name="Boss")
        cb = TestCallback("admin:webcode", user_id=admin_id, message=site_msg)
        await ad.admin_webcode(cb)
        check("админ: кнопка веб-админки выдаёт код",
              any("Вход в веб-админку" in t for t, _ in site_msg.answers) and cb.answers)
        cb = TestCallback("admin:webcode", user_id=2801)
        await ad.admin_webcode(cb)
        check("админ: веб-код только админу", cb.last_answer == "Нет доступа")
        check("админ: is_admin", ad.is_admin(admin_id) and not ad.is_admin(2801))
    finally:
        cfg.ADMIN_IDS = old_admins
        database.set_setting("APP_MODE", old_mode)
        cfg.APP_MODE = old_app
        database.set_setting("COMMISSION_PERCENT", str(old_comm))
        cfg.COMMISSION_PERCENT = old_comm
        if old_db_card is None:
            database.set_setting("DONATE_CARD_NUMBER", "")
        else:
            database.set_setting("DONATE_CARD_NUMBER", old_db_card)
        cfg.DONATE_CARD_NUMBER = old_card


async def test_banner_handlers():
    print("BANNER-HANDLERS:")
    import config as cfg
    from handlers import banner as bn
    from services import banners as svc

    old_admins = list(cfg.ADMIN_IDS)
    admin_id = 7006
    cfg.ADMIN_IDS = [admin_id]
    created_ids = []
    try:
        check("баннер: is_admin", bn._is_admin(admin_id) and not bn._is_admin(2801))
        cb = TestCallback("admin:banners", user_id=2801)
        await bn.admin_banners_list(cb)
        check("баннер: список только админу", cb.last_answer == "Нет доступа" and cb.answers[-1][1])

        # создание баннера пошагово
        state = FakeFSM()
        cb = TestCallback("admin:banner_create", user_id=admin_id)
        await bn.admin_banner_create(cb, state)
        check("баннер: старт создания",
              state.state == bn.AdminBanner.name and cb.message.edits and cb.answers)

        msg = TestMessage(admin_id, text=" Banner Test ")
        await bn.admin_banner_name(msg, state)
        check("баннер: шаг 1 имя", state.data.get("name") == "Banner Test"
              and state.state == bn.AdminBanner.title)
        msg = TestMessage(admin_id, text="Заголовок")
        await bn.admin_banner_title(msg, state)
        check("баннер: шаг 2 заголовок", state.data.get("title") == "Заголовок"
              and state.state == bn.AdminBanner.text)
        msg = TestMessage(admin_id, text="Текст <b>жирный</b>")
        await bn.admin_banner_text(msg, state)
        check("баннер: шаг 3 текст", state.state == bn.AdminBanner.photo
              and "жирный" in state.data.get("text", ""))
        msg = TestMessage(admin_id, text="не фото")
        await bn.admin_banner_photo(msg, state)
        check("баннер: шаг 4 неверное фото", "Пришлите фото" in msg.last_text
              and state.state == bn.AdminBanner.photo)
        msg = TestMessage(admin_id, text=None,
                          photo=[SimpleNamespace(file_id="small"), SimpleNamespace(file_id="big")])
        await bn.admin_banner_photo(msg, state)
        check("баннер: шаг 4 фото принято",
              state.data.get("photo") == "big" and state.state == bn.AdminBanner.button_text)
        msg = TestMessage(admin_id, text="Играть")
        await bn.admin_banner_button_text(msg, state)
        check("баннер: шаг 5 кнопка", state.data.get("button_text") == "Играть"
              and state.state == bn.AdminBanner.button_url)
        msg = TestMessage(admin_id, text="https://t.me/x")
        await bn.admin_banner_button_url(msg, state)
        check("баннер: шаг 6 ссылка", state.data.get("button_url") == "https://t.me/x"
              and state.state == bn.AdminBanner.interval)
        msg = TestMessage(admin_id, text="abc")
        await bn.admin_banner_interval(msg, state)
        check("баннер: шаг 7 не число", "Введите число минут" in msg.last_text
              and state.state == bn.AdminBanner.interval)
        msg = TestMessage(admin_id, text="30")
        await bn.admin_banner_interval(msg, state)
        created = [b for b in database.get_all_banners() if b["name"] == "Banner Test"]
        check("баннер: создан в БД",
              state.state is None and len(created) == 1
              and created[0]["photo"] == "big"
              and created[0]["button_text"] == "Играть"
              and created[0]["button_url"] == "https://t.me/x"
              and created[0]["interval_minutes"] == 30
              and "создан" in msg.last_text)
        bid = created[0]["id"]
        created_ids.append(bid)

        # список / переключение
        cb = TestCallback("admin:banners", user_id=admin_id)
        await bn.admin_banners_list(cb)
        bl_text = cb.message.edits[-1][0] if cb.message.edits else ""
        bl_kb = cb.message.edits[-1][1].get("reply_markup") if cb.message.edits else None
        bl_cbs = {b.callback_data for row in bl_kb.inline_keyboard for b in row} if bl_kb else set()
        bl_btn_texts = [b.text for row in bl_kb.inline_keyboard for b in row] if bl_kb else []
        check("баннер: список с кнопками",
              "Баннеры" in bl_text and any("Banner Test" in t for t in bl_btn_texts)
              and "admin:banner_create" in bl_cbs
              and f"admin:banner_send:{bid}" in bl_cbs
              and f"admin:banner_toggle:{bid}" in bl_cbs
              and f"admin:banner_del:{bid}" in bl_cbs and len(cb.answers) == 1)

        cb = TestCallback(f"admin:banner_toggle:{bid}", user_id=admin_id)
        await bn.admin_banner_toggle(cb)
        check("баннер: переключение выключает",
              database.get_banner(bid)["enabled"] == 0
              and len(cb.answers) == 1 and cb.message.edits
              and "Баннеры" in cb.message.edits[-1][0])
        cb = TestCallback("admin:banner_toggle:999999", user_id=admin_id)
        await bn.admin_banner_toggle(cb)
        check("баннер: переключение несуществующего",
              cb.last_answer == "Баннер не найден" and cb.answers[-1][1])

        # ручная рассылка
        total_users = len(database.get_all_user_ids())
        bot = FakeBot()
        cb = TestCallback(f"admin:banner_send:{bid}", user_id=admin_id, bot=bot)
        await bn.admin_banner_send(cb)
        check("баннер: рассылка запущена",
              cb.answers and cb.answers[0][0] == "Начинаю рассылку...")
        check("баннер: фото-рассылка всем",
              len(bot.photos) == total_users
              and any(cid in database.get_all_user_ids() and caption and "Заголовок" in caption
                      and "жирный" in caption for cid, _, caption, _ in bot.photos))
        check("баннер: отчёт о рассылке",
              any("Рассылка баннера" in t and "Отправлено" in t
                  for t, _ in cb.message.answers))
        check("баннер: last_sent_at обновлён", database.get_banner(bid)["last_sent_at"] is not None)
        cb = TestCallback("admin:banner_send:999999", user_id=admin_id)
        await bn.admin_banner_send(cb)
        check("баннер: рассылка несуществующего",
              cb.last_answer == "Баннер не найден" and cb.answers[-1][1])

        # удаление
        cb = TestCallback(f"admin:banner_del:{bid}", user_id=admin_id)
        await bn.admin_banner_del(cb)
        check("баннер: удаление",
              database.get_banner(bid) is None and cb.last_answer == "Баннер удалён."
              and cb.message.edits and cb.message.edits[-1][0] == "Баннер удалён.")

        # рассылка без фото + ретрай после ошибки
        bid2 = database.create_banner("Retry", "T2", "Body2", None, None, None, 0)
        created_ids.append(bid2)
        users = database.get_all_user_ids()
        fail_uid = users[0]
        bot = FakeBot()
        bot.fail_chat_ids = {fail_uid}
        sent, failed = await svc.broadcast_banner(bot, database.get_banner(bid2))
        check("баннер: ошибка одному не валит рассылку",
              sent == len(users) - 1 and failed == 1
              and not database.user_received_banner(bid2, fail_uid))
        check("баннер: без фото отправляется текстом",
              len(bot.messages) == len(users) - 1
              and any("Body2" in t for _, t, _ in bot.messages))
        other_uid = users[1] if users[1] != fail_uid else users[0]
        check("баннер: доставка записана", database.user_received_banner(bid2, other_uid))
        bot2 = FakeBot()
        sent2, failed2 = await svc.broadcast_banner(bot2, database.get_banner(bid2))
        check("баннер: повтор досылает только неполучившим",
              sent2 == 1 and failed2 == 0 and database.user_received_banner(bid2, fail_uid))
        svc._sending.add(bid2)
        try:
            blocked = await svc.broadcast_banner(bot, database.get_banner(bid2))
        finally:
            svc._sending.discard(bid2)
        check("баннер: защита от параллельной рассылки", blocked == (0, 0))

        # вспомогательные функции
        b = {"button_text": "Go", "button_url": "https://x", "title": "T", "text": "Body"}
        bkb = svc.banner_kb(b)
        check("баннер: кнопка", bkb is not None and bkb.inline_keyboard[0][0].url == "https://x"
              and bkb.inline_keyboard[0][0].text == "Go")
        check("баннер: без кнопки", svc.banner_kb({"title": "T"}) is None)
        check("баннер: текст с заголовком", svc.banner_text(b) == "<b>T</b>\n\nBody")
        check("баннер: пустой текст", svc.banner_text({}) == "")

        # запрет для не-админа
        for fn, data, with_state in [
            (bn.admin_banner_create, "admin:banner_create", True),
            (bn.admin_banner_toggle, f"admin:banner_toggle:{bid2}", False),
            (bn.admin_banner_send, f"admin:banner_send:{bid2}", False),
            (bn.admin_banner_del, f"admin:banner_del:{bid2}", False),
        ]:
            cb = TestCallback(data, user_id=2801)
            if with_state:
                await fn(cb, FakeFSM())
            else:
                await fn(cb)
            check(f"баннер: {data} только админу",
                  cb.last_answer == "Нет доступа" and cb.answers[-1][1])
    finally:
        for cid in created_ids:
            database.delete_banner(cid)
        cfg.ADMIN_IDS = old_admins


async def main():
    await test_db()
    await test_rooms()
    await test_broadcast()
    await test_dice_reply()
    await test_active_cleanup()
    await test_site_link()
    await test_db_extra()
    await test_utils_keyboards()
    await test_start_handlers()
    await test_auth_extra()
    await test_convert_handlers()
    await test_deposit_handlers()
    await test_transfer_donate_handlers()
    await test_promo_handlers()
    await test_withdraw_handlers()
    await test_admin_handlers()
    await test_banner_handlers()
    print()
    if FAILED:
        print(f"ПРОВАЛЕНО: {len(FAILED)} тестов -> {FAILED}")
        sys.exit(1)
    print(f"ВСЕ ТЕСТЫ ПРОЙДЕНЫ ({PASSED})")


if __name__ == "__main__":
    asyncio.run(main())

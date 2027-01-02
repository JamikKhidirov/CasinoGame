"""Менеджер комнат и игровой цикл.

Жизненный цикл комнаты:
  1) Создатель ставит ставку, появляется карточка комнаты (JOIN_TIMEOUT сек на вступление).
  2) Второй игрок вступает (кнопкой, ответом или по ссылке на сайт) -> игра начинается.
  3) Игроки ходят по очереди. Если игрок не ходит MOVE_TIMEOUT сек — бот делает ход за него.
  4) Результат: у кого больше — тот забирает банк (ставка*2 минус комиссия).
  5) Если за JOIN_TIMEOUT никто не вступил — комната закрывается, ставка возвращается.

Сообщения в чате всегда аккуратные:
  * во время игры есть одно редактируемое сообщение-карточка (статус, ходы, счёт);
  * анимация кубика удаляется сразу после раскрытия результата;
  * временные сообщения и броски игроков подчищаются;
  * после финала карточка превращается в красивый итог с кнопкой «Играть ещё»
    и удаляется через RESULT_MSG_TTL секунд.

Специальный режим «игра с ботом» (vs_bot) — второй игрок это бот (BOT_ID),
после хода человека бот ходит сам через короткую паузу. Такие игры ведутся
отдельным менеджером (bot_room_manager) и на отдельной бесплатной валюте ⭐,
поэтому они не блокируют обычные игры между людьми.
"""

import asyncio
import logging
import random
import uuid

import config
from database import (
    add_balance,
    add_points,
    deduct,
    deduct_points,
    get_user,
    pay_referral_bonus,
    record_game,
)
from keyboards import empty_kb, result_kb, room_kb, throw_kb
from services.games import GAMES
from utils import esc, fmt, site_url

logger = logging.getLogger(__name__)

BOT_ID = -1  # фиктивный id бота как игрока


class Room:
    def __init__(self, room_id: str, game_key: str, bet: int, chat_id: int,
                 creator_id: int, creator_name: str, currency: str = "balance"):
        self.room_id = room_id
        self.game_key = game_key
        self.bet = bet
        self.currency = currency  # "balance" (💰) или "points" (⭐)
        self.chat_id = chat_id
        self.creator_id = creator_id
        self.creator_name = creator_name
        self.message_id: int | None = None      # сообщение-комната (ожидание)
        self.started_msg_id: int | None = None  # сообщение-игра (редактируется всю партию)
        self.bot_msgs: list[int] = []           # сообщения бота (для аккуратной очистки)
        self.extra_msgs: list[int] = []         # сообщения игроков (кубик/эмодзи) — пробуем удалить
        self.players: list[int] = [creator_id]
        self.names: dict[int, str] = {creator_id: creator_name}
        self.status = "waiting"                 # waiting -> playing -> finished
        self.moves: dict[int, object] = {}
        self.auto_flags: dict[int, bool] = {}   # кто ходил авто-ходом (для пометки 🤖)
        self.turn: int | None = None
        self.winner_id: int | None = None
        self.vs_bot = False
        self.join_task: asyncio.Task | None = None
        self.move_task: asyncio.Task | None = None
        self.manager: "RoomManager | None" = None  # менеджер-владелец (для правильных таймаутов)

    # ---------- валюта комнаты ----------

    @property
    def points(self) -> bool:
        return self.currency == "points"

    def bet_str(self) -> str:
        return fmt(self.bet)

    def _pay(self, user_id: int, amount: int, desc: str, win: bool = True) -> None:
        tx = "points_win" if self.points else "win"
        if self.points:
            add_points(user_id, amount, tx, desc)
        else:
            add_balance(user_id, amount, tx, desc)

    def _refund(self, user_id: int, amount: int, desc: str) -> None:
        if self.points:
            add_points(user_id, amount, "refund", desc)
        else:
            add_balance(user_id, amount, "refund", desc)


class RoomManager:
    def __init__(self, currency: str = "balance"):
        self.bot = None
        self.currency = currency
        self.rooms: dict[str, Room] = {}
        self.active: dict[int, str] = {}  # user_id -> room_id

    # ---------- инфраструктура ----------

    def set_bot(self, bot) -> None:
        self.bot = bot

    def get_room(self, room_id: str) -> Room | None:
        return self.rooms.get(room_id)

    def get_room_by_msg(self, chat_id: int, message_id: int) -> Room | None:
        for r in self.rooms.values():
            if r.chat_id == chat_id and r.message_id == message_id:
                return r
        return None

    def get_active_room_for(self, chat_id: int, user_id: int) -> Room | None:
        rid = self.active.get(user_id)
        if not rid:
            return None
        room = self.rooms.get(rid)
        if not room or room.status == "finished":
            self.active.pop(user_id, None)
            return None
        if room.chat_id == chat_id:
            return room
        return None

    def is_active(self, user_id: int) -> bool:
        rid = self.active.get(user_id)
        if not rid:
            return False
        room = self.rooms.get(rid)
        if not room or room.status == "finished":
            self.active.pop(user_id, None)
            return False
        return True

    @staticmethod
    def _cancel_task(task: asyncio.Task | None) -> None:
        """Отменяет задачу, кроме текущей.

        Если отменить задачу, внутри которой сейчас выполняется завершение игры
        (например, ход бота или таймаут комнаты), CancelledError прервёт
        finish_game/close_room до cleanup() — и игрок навсегда останется
        «в активной игре». Поэтому текущую задачу не трогаем.
        """
        if task and task is not asyncio.current_task():
            task.cancel()

    def cleanup(self, room: Room) -> None:
        self.rooms.pop(room.room_id, None)
        for uid in room.players:
            if self.active.get(uid) == room.room_id:
                self.active.pop(uid, None)

    def _schedule_result_delete(self, chat_id: int, message_ids: list[int] | None,
                                delay: float | None = None) -> None:
        """Удаляет итоговое сообщение после паузы, не блокируя игроков."""
        if not message_ids:
            return
        ttl = getattr(config, "RESULT_MSG_TTL", 15) if delay is None else delay
        try:
            ttl = float(ttl)
        except (TypeError, ValueError):
            ttl = 15.0
        ttl = max(0.0, ttl)

        async def _task():
            try:
                await asyncio.sleep(ttl)
                for mid in message_ids:
                    await self.safe_delete(chat_id, mid)
            except asyncio.CancelledError:
                pass

        try:
            asyncio.create_task(_task())
        except RuntimeError:
            # Нет запущенного event loop (например, в синхронном тесте) —
            # сообщение просто останется, это безопаснее ошибки.
            pass

    def _track(self, room: Room, message_id: int | None) -> None:
        if message_id:
            room.bot_msgs.append(message_id)

    # ---------- создание комнаты ----------

    async def create_room(self, chat_id: int, user_id: int, username: str,
                          game_key: str, bet: int) -> tuple[Room | None, str | None]:
        if game_key not in GAMES:
            return None, "Неизвестная игра."
        if bet <= 0:
            return None, "Ставка должна быть больше нуля."
        if self.is_active(user_id):
            return None, "Вы уже участвуете в активной игре!"
        if self.currency == "points":
            if deduct_points(user_id, bet, "Ставка очками (создание комнаты)") is None:
                return None, "Недостаточно очков ⭐ на счету."
        else:
            if deduct(user_id, bet, "Ставка (создание комнаты)") is None:
                return None, "Недостаточно средств на балансе."
        room = Room(
            room_id=uuid.uuid4().hex[:10],
            game_key=game_key,
            bet=bet,
            chat_id=chat_id,
            creator_id=user_id,
            creator_name=username,
            currency=self.currency,
        )
        room.manager = self
        self.rooms[room.room_id] = room
        self.active[user_id] = room.room_id
        return room, None

    async def send_room_message(self, room: Room) -> None:
        g = GAMES[room.game_key]
        cur = "⭐" if room.points else "💰"
        text = (
            f"🎮 <b>Комната создана</b>\n"
            f"<blockquote>"
            f"{g['emoji']} <b>{g['name']}</b>\n"
            f"💵 Ставка: <b>{room.bet_str()}</b> {cur}\n"
            f"👤 Создатель: <b>@{esc(room.creator_name)}</b>\n"
            f"🆔 Код: <code>{room.room_id}</code>"
            f"</blockquote>\n\n"
            f"⏳ Ждём соперника: <b>{config.JOIN_TIMEOUT} сек.</b>\n"
            f"<i>Нажмите «🎮 Присоединиться» или ответьте на это сообщение, "
            f"чтобы вступить в игру. Можно присоединиться и на сайте — по кнопке ниже.</i>"
        )
        invite_url = site_url(f"/join/{room.room_id}") or None
        msg = await self.bot.send_message(
            room.chat_id, text, reply_markup=room_kb(room.room_id, invite_url)
        )
        room.message_id = msg.message_id
        room.join_task = asyncio.create_task(self.join_timeout(room))

    async def join_timeout(self, room: Room) -> None:
        try:
            await asyncio.sleep(config.JOIN_TIMEOUT)
            current = self.rooms.get(room.room_id)
            if current and current.status == "waiting":
                await self.close_room(current, "Никто не присоединился — комната закрыта, ставка возвращена.")
        except asyncio.CancelledError:
            pass

    async def start_vs_bot(self, room: Room) -> None:
        room.players.append(BOT_ID)
        room.names[BOT_ID] = "🤖 Бот"
        room.vs_bot = True
        room.status = "playing"
        room.turn = room.players[0]
        await self.start_game(room)

    # ---------- вступление в игру ----------

    async def join_room(self, room: Room, user_id: int, username: str) -> tuple[bool, str | None]:
        if room.status != "waiting":
            return False, "Комната уже закрыта или игра началась."
        if user_id == room.creator_id:
            return False, "Это ваша комната. Присоединиться к своей игре нельзя."
        if self.is_active(user_id):
            return False, "Вы уже участвуете в активной игре."
        if room.points:
            if deduct_points(user_id, room.bet, "Ставка очками (вход в комнату)") is None:
                return False, "Недостаточно очков ⭐ на счету."
        else:
            if deduct(user_id, room.bet, "Ставка (вход в комнату)") is None:
                return False, "Недостаточно средств на балансе."
        room.players.append(user_id)
        room.names[user_id] = username
        self.active[user_id] = room.room_id
        self._cancel_task(room.join_task)
        room.join_task = None
        room.status = "playing"
        room.turn = room.players[0]
        try:
            await self.start_game(room)
        except Exception:
            room.players.remove(user_id)
            del room.names[user_id]
            self.active.pop(user_id, None)
            room.status = "waiting"
            room.turn = None
            if room.points:
                add_points(user_id, room.bet, "refund", f"Ошибка входа в комнату {room.room_id}")
            else:
                add_balance(user_id, room.bet, "refund", f"Ошибка входа в комнату {room.room_id}")
            raise
        # реферальный бонус за первую ставку приглашённого
        try:
            user_row = get_user(user_id)
            if user_row and user_row.get("referrer_id"):
                pay_referral_bonus(user_row["referrer_id"], user_id, room.bet)
        except Exception:
            pass
        return True, None

    # ---------- игровой цикл ----------

    async def start_game(self, room: Room) -> None:
        room.moves = {}
        room.auto_flags = {}
        room.winner_id = None
        text = self.game_status_text(room)
        kb = throw_kb(room)
        # Карточку комнаты превращаем в карточку игры на месте — без лишнего
        # удаления и нового сообщения. Если отредактировать не вышло, просто
        # отправляем новую карточку, а старую убираем.
        old_mid = room.message_id
        room.message_id = None
        if old_mid:
            try:
                await self.bot.edit_message_text(text, room.chat_id, old_mid, reply_markup=kb)
                room.started_msg_id = old_mid
                self._track(room, old_mid)
            except Exception:
                await self.safe_delete(room.chat_id, old_mid)
        if not room.started_msg_id:
            msg = await self.bot.send_message(room.chat_id, text, reply_markup=kb)
            room.started_msg_id = msg.message_id
            self._track(room, msg.message_id)
        await self.schedule_move(room)

    def _move_label(self, game_key: str, value) -> str:
        goal = self._goal_label(game_key, value)
        if goal:
            return f"{goal} ({value})"
        if game_key == "dart":
            return f"🎯 {value} очк."
        if game_key == "bowling":
            return f"🎳 {value} кегл."
        return f"<b>{value}</b>"

    def game_status_text(self, room: Room, note: str | None = None) -> str:
        g = GAMES[room.game_key]
        p1, p2 = room.players
        cur = "⭐" if room.points else "💰"
        commission_percent = max(0, min(100, config.get_runtime_int("COMMISSION_PERCENT", config.COMMISSION_PERCENT)))
        commission = ""
        if commission_percent > 0:
            commission = f"\n🏦 Комиссия казино: <b>{commission_percent}%</b>"
        head = (
            f"{g['emoji']} <b>{g['name']}</b>\n"
            f"<blockquote>"
            f"💵 Ставка: <b>{room.bet_str()}</b> {cur}\n"
            f"👥 <b>{self._name(room, p1)}</b>  против  <b>{self._name(room, p2)}</b>"
            f"{commission}"
            f"</blockquote>"
        )
        if room.status == "playing":
            if room.game_key == "coin":
                lines = ["\n🪙 <b>Выбор сторон</b>"]
                for uid in room.players:
                    picked = room.moves.get(uid)
                    if picked:
                        auto = " 🤖" if room.auto_flags.get(uid) else ""
                        lines.append(f"✅ {self._name(room, uid)} — <b>{self._side_name(picked)}</b>{auto}")
                    else:
                        lines.append(f"⏳ {self._name(room, uid)} — ждём выбор")
                head += "\n".join(lines)
                head += (
                    f"\n\n🕹 <b>Ходит {self._name(room, room.turn)}</b>\n"
                    f"<i>Выберите сторону кнопками ниже. На ход {config.MOVE_TIMEOUT} сек.</i>"
                )
            else:
                lines = [f"\n{g['emoji']} <b>Ходы игроков</b>"]
                for uid in room.players:
                    if uid in room.moves:
                        val = room.moves[uid]
                        auto = " 🤖" if room.auto_flags.get(uid) else ""
                        lines.append(
                            f"✅ {self._name(room, uid)} — {self._move_label(room.game_key, val)}{auto}"
                        )
                    else:
                        lines.append(f"⏳ {self._name(room, uid)} — ждём бросок")
                head += "\n".join(lines)
                head += (
                    f"\n\n🕹 <b>Ходит {self._name(room, room.turn)}</b>\n"
                    f"<i>Отправьте {g['emoji']} или нажмите «Бросить». "
                    f"На ход {config.MOVE_TIMEOUT} сек, иначе бот бросит за вас.</i>"
                )
            if note:
                head += f"\n\n⚠️ <i>{esc(note)}</i>"
        else:
            if room.winner_id is not None:
                head += f"\n\n🏆 Победитель: <b>{self._name(room, room.winner_id)}</b>"
            else:
                head += "\n\n🤝 Ничья — ставки возвращены."
        return head

    @staticmethod
    def _name(room: Room, uid: int) -> str:
        if uid == BOT_ID:
            return "🤖 Бот"
        return f"@{esc(room.names.get(uid, str(uid)))}"

    async def schedule_move(self, room: Room) -> None:
        self._cancel_task(room.move_task)
        room.move_task = asyncio.create_task(self.move_timeout(room))

    async def move_timeout(self, room: Room) -> None:
        try:
            await asyncio.sleep(config.MOVE_TIMEOUT)
            current = self.rooms.get(room.room_id)
            if current and current.status == "playing" and current.turn is not None:
                await self.update_game_message(
                    current,
                    self.game_status_text(
                        current,
                        note=f"{self._name(current, current.turn)} не ходит — бот делает ход за него.",
                    ),
                )
                await self.auto_move(current)
        except asyncio.CancelledError:
            pass

    async def bot_move_delay(self, room: Room) -> None:
        try:
            await asyncio.sleep(1.5)
            current = self.rooms.get(room.room_id)
            if current and current.status == "playing" and current.turn == BOT_ID:
                await self.auto_move(current)
        except asyncio.CancelledError:
            pass

    async def send_roll_and_move(self, room: Room, user_id: int, auto: bool = False) -> None:
        """Имитация броска: бот кидает кубик (анимация), ждёт, пока он «докрутится»,
        удаляет анимационное сообщение и раскрывает результат в карточке игры."""
        if room.status != "playing" or room.turn != user_id:
            return
        g = GAMES[room.game_key]
        sent = await self.bot.send_dice(room.chat_id, emoji=g["emoji"])
        value = sent.dice.value
        await asyncio.sleep(config.DICE_ROLL_DELAY)
        # Кубик своё отыграл — убираем его из чата, результат остаётся в карточке.
        await self.safe_delete(room.chat_id, sent.message_id)
        if room.status != "playing" or room.turn != user_id:
            return
        await self.make_move(room, user_id, value, auto=auto)

    async def auto_move(self, room: Room) -> None:
        if room.status != "playing":
            return
        user_id = room.turn
        if room.game_key == "coin":
            await self.make_move(room, user_id, random.choice(["heads", "tails"]), auto=True)
        else:
            await self.send_roll_and_move(room, user_id, auto=True)

    async def make_move(self, room: Room, user_id: int, value, auto: bool = False) -> None:
        if room.status != "playing" or room.turn != user_id:
            return

        if room.game_key == "coin":
            side = "heads" if value == "heads" else "tails"
            other = self._opponent(room, user_id)
            other_side = room.moves.get(other)
            # сторона уже занята соперником
            if other_side is not None and other_side == side:
                if auto:
                    side = "tails" if other_side == "heads" else "heads"  # бот берёт свободную
                else:
                    await self.update_game_message(
                        room,
                        self.game_status_text(
                            room,
                            note=f"Сторона «{self._side_name(side)}» уже занята — выберите другую.",
                        ),
                    )
                    return
            room.moves[user_id] = side
            if auto:
                room.auto_flags[user_id] = True
            # оба выбрали -> бросок монеты
            if other in room.moves:
                await self.finish_game(room)
                return
            room.turn = other
            self._cancel_task(room.move_task)
            if other == BOT_ID:
                room.move_task = asyncio.create_task(self.bot_move_delay(room))
            else:
                room.move_task = asyncio.create_task(self.move_timeout(room))
            await self.update_game_message(room, self.game_status_text(room))
            return

        if room.game_key == "dart":
            value -= 1  # дротики: очки = выпавшее на кубике − 1
        room.moves[user_id] = value
        if auto:
            room.auto_flags[user_id] = True

        other = self._opponent(room, user_id)
        if other in room.moves:
            await self.finish_game(room)
            return

        room.turn = other
        self._cancel_task(room.move_task)
        if other == BOT_ID:
            room.move_task = asyncio.create_task(self.bot_move_delay(room))
        else:
            room.move_task = asyncio.create_task(self.move_timeout(room))
        await self.update_game_message(room, self.game_status_text(room))

    @staticmethod
    def _opponent(room: Room, user_id: int) -> int:
        return room.players[1] if room.players[0] == user_id else room.players[0]

    @staticmethod
    def _side_name(side: str) -> str:
        return "Орёл 🦅" if side == "heads" else "Решка 🪙"

    @staticmethod
    def _goal_label(game_key: str, value: int) -> str | None:
        """Футбол/баскетбол: больше 3 (4 или 5) — гол, 3 и меньше — мимо."""
        if game_key in ("football", "basketball"):
            return "Гол ⚽" if value > 3 else "Мимо ❌"
        return None

    @staticmethod
    def _goal_score(game_key: str, value: int) -> int:
        """Для футбола и баскетбола сравниваем именно голы (0/1), а не очки."""
        if game_key in ("football", "basketball"):
            return 1 if value > 3 else 0
        return value

    @staticmethod
    def _record_stats(room: Room, results: dict[int, tuple[str, int]]) -> None:
        """results: user_id -> (win|lose|tie, net_amount). Статистику бота не пишем."""
        opponent = "bot" if room.vs_bot else "player"
        for uid, (result, amount) in results.items():
            if uid == BOT_ID:
                continue
            record_game(uid, room.game_key, room.bet, result, amount, opponent)

    # ---------- завершение ----------

    def _turn_line(self, room: Room, uid: int) -> str:
        if room.game_key == "coin":
            return self._side_name(room.moves.get(uid, "tails"))
        if room.game_key in ("football", "basketball"):
            value = room.moves.get(uid)
            label = self._goal_label(room.game_key, value) if value is not None else ""
            return f"{label} ({value})"
        return str(room.moves.get(uid))

    async def finish_game(self, room: Room) -> None:
        if room.status != "playing":
            return
        room.status = "finished"
        self._cancel_task(room.move_task)
        room.move_task = None
        g = GAMES[room.game_key]
        pot = room.bet * 2
        commission_percent = max(0, min(100, config.get_runtime_int("COMMISSION_PERCENT", config.COMMISSION_PERCENT)))
        commission = int(pot * commission_percent / 100)
        prize = pot - commission
        cur = "⭐" if room.points else "💰"
        header = (
            f"{g['emoji']} <b>{g['name']} — игра завершена</b>\n"
            f"<blockquote>"
            f"💵 Ставка: <b>{room.bet_str()}</b> {cur}\n"
            f"👥 <b>{self._name(room, room.players[0])}</b>  против  "
            f"<b>{self._name(room, room.players[1])}</b>"
            f"</blockquote>"
        )

        if room.game_key == "coin":
            await asyncio.sleep(config.DICE_ROLL_DELAY)  # имитация подбрасывания монетки
            flip = random.choice(["heads", "tails"])
            flip_name = "Орёл 🦅" if flip == "heads" else "Решка 🪙"
            matched = [p for p in room.players if room.moves.get(p) == flip]
            rows = []
            for p in room.players:
                pick = self._side_name(room.moves.get(p, "tails"))
                ok = "✅" if room.moves.get(p) == flip else "❌"
                rows.append(f"{ok} {self._name(room, p)} — <b>{pick}</b>")
            text = (
                f"🪙 <b>Монетка</b>\n"
                f"<blockquote>💵 Ставка: <b>{room.bet_str()}</b> {cur}\n"
                f"👥 <b>{self._name(room, room.players[0])}</b>  против  "
                f"<b>{self._name(room, room.players[1])}</b></blockquote>\n\n"
                f"🎯 Выпало: <b>{flip_name}</b>\n"
                f"<blockquote>" + "\n".join(rows) + "</blockquote>\n\n"
            )
            if len(matched) == 1:
                w = matched[0]
                l = self._opponent(room, w)
                room.winner_id = w
                room._pay(w, prize, f"Победа в комнате {room.room_id}")
                self._record_stats(room, {w: ("win", prize - room.bet), l: ("lose", -room.bet)})
                text += (
                    f"🏆 <b>Победитель: {self._name(room, w)}</b>\n"
                    f"<blockquote>💰 Выигрыш: <b>+{self._prize_str(room, prize)}</b> "
                    f"(чистый <b>+{self._prize_str(room, prize - room.bet)}</b>)</blockquote>"
                )
            else:
                for p in room.players:
                    room._refund(p, room.bet, f"Ничья в комнате {room.room_id}")
                self._record_stats(room, {p: ("tie", 0) for p in room.players})
                room.winner_id = None
                tie_text = (
                    "🤝 <b>Ничья!</b> Ваша ставка возвращена — бот не выиграл."
                    if room.vs_bot
                    else "🤝 <b>Ничья</b> — ставки возвращены."
                )
                text += tie_text
        else:
            p1, p2 = room.players
            v1, v2 = room.moves[p1], room.moves[p2]
            c1 = self._goal_score(room.game_key, v1)
            c2 = self._goal_score(room.game_key, v2)
            line1 = f"{self._name(room, p1)} — <b>{self._turn_line(room, p1)}</b>"
            line2 = f"{self._name(room, p2)} — <b>{self._turn_line(room, p2)}</b>"
            text = (
                f"{header}\n\n"
                f"📊 <b>Результаты</b>\n"
                f"<blockquote>{line1}\n{line2}</blockquote>\n\n"
            )
            if c1 == c2:
                for p in room.players:
                    room._refund(p, room.bet, f"Ничья в комнате {room.room_id}")
                self._record_stats(room, {p: ("tie", 0) for p in room.players})
                room.winner_id = None  # ничья — победителя нет (в т.ч. против бота)
                if room.vs_bot:
                    text += "🤝 <b>Ничья!</b> Ваша ставка возвращена — бот не выиграл."
                else:
                    text += "🤝 <b>Ничья</b> — ставки возвращены."
            else:
                w = p1 if c1 > c2 else p2
                l = p2 if w == p1 else p1
                room.winner_id = w
                room._pay(w, prize, f"Победа в комнате {room.room_id}")
                self._record_stats(room, {w: ("win", prize - room.bet), l: ("lose", -room.bet)})
                text += (
                    f"🏆 <b>Победитель: {self._name(room, w)}</b>\n"
                    f"<blockquote>💰 Выигрыш: <b>+{self._prize_str(room, prize)}</b> "
                    f"(чистый <b>+{self._prize_str(room, prize - room.bet)}</b>)</blockquote>"
                )

        await self._finish_with_message(room, text)

    async def _finish_with_message(self, room: Room, text: str) -> None:
        """Показывает итог в карточке игры, убирает временные сообщения и чистит комнату."""
        await self.update_game_message(room, text, result_kb(room))
        result_id = room.started_msg_id
        chat_id = room.chat_id
        temp_ids = [mid for mid in room.bot_msgs if mid != result_id] + list(room.extra_msgs)
        room.extra_msgs = []
        room.bot_msgs = [result_id] if result_id else []
        self.cleanup(room)
        for mid in temp_ids:
            await self.safe_delete(chat_id, mid)
        if result_id:
            self._schedule_result_delete(chat_id, [result_id])

    def _prize_str(self, room: Room, prize: int) -> str:
        return f"⭐ {fmt(prize)}" if room.points else fmt(prize)

    async def fold(self, room: Room, user_id: int) -> bool:
        if room.status != "playing" or user_id not in room.players or user_id == BOT_ID:
            return False
        room.status = "finished"
        self._cancel_task(room.move_task)
        room.move_task = None
        winner = self._opponent(room, user_id)
        room.winner_id = winner
        pot = room.bet * 2
        commission_percent = max(0, min(100, config.get_runtime_int("COMMISSION_PERCENT", config.COMMISSION_PERCENT)))
        commission = int(pot * commission_percent / 100)
        prize = pot - commission
        room._pay(winner, prize, f"Победа (соперник сдался) в комнате {room.room_id}")
        self._record_stats(room, {winner: ("win", prize - room.bet), user_id: ("lose", -room.bet)})
        g = GAMES[room.game_key]
        cur = "⭐" if room.points else "💰"
        text = (
            f"🏳️ <b>{g['emoji']} {g['name']} — игра завершена</b>\n"
            f"<blockquote>💵 Ставка: <b>{room.bet_str()}</b> {cur}\n"
            f"👥 <b>{self._name(room, room.players[0])}</b>  против  "
            f"<b>{self._name(room, room.players[1])}</b></blockquote>\n\n"
            f"🏳️ <b>{self._name(room, user_id)}</b> сдался!\n"
            f"🏆 <b>Победитель: {self._name(room, winner)}</b>\n"
            f"<blockquote>💰 Выигрыш: <b>+{self._prize_str(room, prize)}</b> "
            f"(чистый <b>+{self._prize_str(room, prize - room.bet)}</b>)</blockquote>"
        )
        await self._finish_with_message(room, text)
        return True

    async def cancel_room(self, room: Room, user_id: int) -> tuple[bool, str | None]:
        if room.status != "waiting":
            return False, "Игра уже началась — отменить нельзя."
        if user_id != room.creator_id:
            return False, "Отменить комнату может только её создатель."
        room.status = "finished"
        self._cancel_task(room.join_task)
        room.join_task = None
        room._refund(room.creator_id, room.bet, f"Комната отменена ({room.room_id})")
        await self._close_notice(
            room,
            "🚫 <b>Комната отменена создателем</b>\n"
            "<blockquote>Ставка возвращена на баланс.</blockquote>",
        )
        return True, None

    async def close_room(self, room: Room, reason: str) -> None:
        """Закрытие комнаты в ожидании (не началась) — ставка возвращается."""
        if room.status == "finished":
            return
        room.status = "finished"
        self._cancel_task(room.join_task)
        room.join_task = None
        self._cancel_task(room.move_task)
        room.move_task = None
        if len(room.players) == 1:
            room._refund(room.creator_id, room.bet, f"Комната закрыта ({room.room_id})")
        await self._close_notice(room, f"🚫 <b>{esc(reason)}</b>")

    async def _close_notice(self, room: Room, text: str) -> None:
        """Аккуратно превращает карточку комнаты в короткое уведомление и чистит её."""
        mid = room.message_id
        room.message_id = None
        chat_id = room.chat_id
        changed = False
        if mid:
            try:
                await self.bot.edit_message_text(text, chat_id, mid, reply_markup=empty_kb())
                changed = True
            except Exception:
                await self.safe_delete(chat_id, mid)
        if not changed:
            try:
                sent = await self.bot.send_message(chat_id, text, reply_markup=empty_kb())
                mid = sent.message_id
            except Exception:
                mid = None
        self.cleanup(room)
        if mid:
            self._schedule_result_delete(chat_id, [mid])

    # ---------- вспомогательное ----------

    async def update_game_message(self, room: Room, text: str, kb=None) -> bool:
        """Обновляет карточку игры на месте; если не получилось — отправляет новую."""
        if kb is None:
            kb = throw_kb(room) if room.status == "playing" else empty_kb()
        if room.started_msg_id:
            try:
                await self.bot.edit_message_text(text, room.chat_id, room.started_msg_id, reply_markup=kb)
                return True
            except Exception as e:
                if "not modified" in str(e).lower():
                    return True
                logger.warning("update_game_message edit failed: %s", e)
        try:
            msg = await self.bot.send_message(room.chat_id, text, reply_markup=kb)
            room.started_msg_id = msg.message_id
            self._track(room, msg.message_id)
            return True
        except Exception as e:
            logger.warning("update_game_message failed: %s", e)
            return False

    async def delete_room_message(self, room: Room) -> None:
        if not room.message_id:
            return
        mid = room.message_id
        room.message_id = None
        try:
            await self.bot.delete_message(room.chat_id, mid)
        except Exception:
            try:
                await self.bot.edit_message_text(
                    "⏳ <b>Игра начинается…</b>", room.chat_id, mid, reply_markup=empty_kb()
                )
            except Exception:
                pass

    async def safe_delete(self, chat_id: int, message_id: int | None) -> None:
        if not message_id:
            return
        try:
            await self.bot.delete_message(chat_id, message_id)
        except Exception:
            pass


room_manager = RoomManager()
bot_room_manager = RoomManager(currency="points")


def find_room(room_id: str) -> Room | None:
    """Ищет комнату в обоих менеджерах (люди и бот)."""
    return room_manager.get_room(room_id) or bot_room_manager.get_room(room_id)


def find_active_room(chat_id: int, user_id: int) -> Room | None:
    """Активная игра игрока в этом чате (сначала среди людей, потом с ботом)."""
    return (
        room_manager.get_active_room_for(chat_id, user_id)
        or bot_room_manager.get_active_room_for(chat_id, user_id)
    )

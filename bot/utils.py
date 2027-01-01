import html
import time

TYPE_NAMES = {
    "deposit": "💵 Пополнение",
    "withdraw": "💸 Снятие",
    "bet": "🎲 Ставка",
    "win": "🏆 Выигрыш",
    "refund": "↩️ Возврат",
    "promo": "🎁 Промокод",
    "hold": "💳 Вывод (заморозка)",
    "transfer": "📤 Перевод",
    "donation": "💝 Донат",
    "convert": "🔄 Обмен",
    "points": "⭐ Очки",
    "points_bet": "🎲 Ставка (⭐)",
    "points_win": "🏆 Выигрыш (⭐)",
}


def esc(value) -> str:
    """Экранирование для HTML-разметки Telegram."""
    return html.escape(str(value))


def fmt(value) -> str:
    """Форматирование чисел с пробелами-разделителями: 1 000 000."""
    try:
        return f"{int(value):,}".replace(",", " ")
    except (TypeError, ValueError):
        return str(value)


def fmt_ts(ts: int) -> str:
    return time.strftime("%d.%m %H:%M", time.localtime(ts))


def site_url(path: str = "") -> str:
    """Публичный адрес сайта для кнопок-ссылок.

    Возвращает пустую строку для локальных адресов (localhost/127.0.0.1) —
    такие ссылки не откроются у игрока в Telegram.
    """
    try:
        import config
        base = (config.get_web_url() or "").strip().rstrip("/")
    except Exception:
        return ""
    if not base.startswith(("http://", "https://")):
        return ""
    host = base.split("//", 1)[-1].split("/", 1)[0].split(":", 1)[0].lower()
    if host in {"localhost", "127.0.0.1", "0.0.0.0", "::1"}:
        return ""
    if not path:
        return base
    if not path.startswith("/"):
        path = "/" + path
    return f"{base}{path}"


def type_name(t: str) -> str:
    return TYPE_NAMES.get(t, t)

import os
import socket
import urllib.request

from dotenv import load_dotenv

load_dotenv()


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _int_list(name: str) -> list[int]:
    return [int(x) for x in os.getenv(name, "").split(",") if x.strip().lstrip("-").isdigit()]


# ==== Основное ====
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = _int_list("ADMIN_IDS")

# ==== Веб-сайт ====
# Адрес сайта, который бот показывает игрокам (кнопка «Войти на сайт»).
WEB_URL = os.getenv("WEB_URL", "http://localhost:3000").strip().rstrip("/") or "http://localhost:3000"


def _is_local_host(host: str) -> bool:
    return host.strip().lower() in {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


def _detect_lan_ip() -> str:
    """Локальный IP машины (для запуска без Docker / в домашней сети)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(1)
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    return ""


def _url_reachable(base_url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{base_url}/health", timeout=1.5) as response:
            return response.status == 200
    except Exception:
        return False


_resolved_web_url: str | None = None


def get_web_url() -> str:
    """Актуальный адрес сайта для ссылок и кнопок в боте.

    Приоритет:
    1. WEB_URL из .env, если это не localhost/127.0.0.1;
    2. DOMAIN из .env (production за Caddy — https://DOMAIN);
    3. автоопределение: сначала проверяем LAN-IP, доступный с этого же
       сервера/контейнера, иначе — localhost.
    """
    global _resolved_web_url
    if _resolved_web_url:
        return _resolved_web_url

    raw = (os.getenv("WEB_URL") or "").strip().rstrip("/")
    if raw.startswith(("http://", "https://")):
        host = raw.split("//", 1)[-1].split("/", 1)[0].split(":", 1)[0]
        if not _is_local_host(host):
            _resolved_web_url = raw
            return _resolved_web_url

    domain = (os.getenv("DOMAIN") or "").strip().rstrip("/")
    if domain:
        if not domain.startswith(("http://", "https://")):
            domain = f"https://{domain}"
        _resolved_web_url = domain.rstrip("/")
        return _resolved_web_url

    port = _int("PORT", 3000)
    lan_ip = _detect_lan_ip()
    if lan_ip:
        candidate = f"http://{lan_ip}:{port}"
        if _url_reachable(candidate):
            _resolved_web_url = candidate
            return candidate

    _resolved_web_url = (raw or f"http://localhost:{port}").rstrip("/")
    return _resolved_web_url
# Глобальный выключатель веб-админки (0 — вход в /admin запрещён).
ADMIN_PANEL_ENABLED = os.getenv("ADMIN_PANEL_ENABLED", "1").strip().lower() not in {
    "0", "false", "no", "off"
}

# ==== Экономика ====
START_BALANCE = _int("START_BALANCE", 1000)        # стартовый баланс новичка
MIN_BET = _int("MIN_BET", 1)                        # минимальная ставка
MAX_BET = _int("MAX_BET", 1000000)                  # максимальная ставка
COMMISSION_PERCENT = _int("COMMISSION_PERCENT", 0)  # комиссия казино в %
WITHDRAW_MIN = _int("WITHDRAW_MIN", 1000)           # минимальная сумма вывода
WITHDRAW_FEE_PERCENT = max(0, min(100, _int("WITHDRAW_FEE_PERCENT", 5)))  # комиссия за вывод, % (по умолчанию 5%)
WITHDRAW_NOTE = os.getenv(
    "WITHDRAW_NOTE",
    "Выплата на карту или банковский счёт после проверки администратором",
)

# ==== Режим работы ====
# business — донаты, пополнения и выводы включены;
# fun — только игра ради веселья, все денежные операции отключены.
APP_MODE = os.getenv("APP_MODE", "business").strip().lower()
if APP_MODE not in ("business", "fun"):
    APP_MODE = "business"

# ==== Донат по реквизитам карты (настраивается админом) ====
DONATE_CARD_TYPE = os.getenv("DONATE_CARD_TYPE", "Сбербанк").strip()   # тип карты / банк
DONATE_CARD_NUMBER = os.getenv("DONATE_CARD_NUMBER", "").strip()       # номер карты
DONATE_CARD_NAME = os.getenv("DONATE_CARD_NAME", "").strip()           # ФИО получателя

# ==== Очки бота (⭐) — бесплатная валюта для игры с ботом ====
START_POINTS = _int("START_POINTS", 2000)   # стартовые очки новичка (игра с ботом бесплатна)
POINTS_MIN_BET = _int("POINTS_MIN_BET", 10)
POINTS_MAX_BET = _int("POINTS_MAX_BET", 100000)
POINTS_BUY_RATE = _int("POINTS_BUY_RATE", 150)  # 100 💰 -> 150 ⭐ (курс 1 💰 = 1.5 ⭐, выгодно)
POINTS_SELL_RATE = _int("POINTS_SELL_RATE", 60)  # 100 ⭐ -> 60 💰 (курс 1 ⭐ = 0.6 💰)

# ==== Тайминги ====
JOIN_TIMEOUT = _int("JOIN_TIMEOUT", 15)   # сколько секунд комната ждёт соперника
MOVE_TIMEOUT = _int("MOVE_TIMEOUT", 30)   # сколько секунд бот ждёт ход игрока
DICE_ROLL_DELAY = _int("DICE_ROLL_DELAY", 3)  # имитация «вращения кубика» перед раскрытием результата, сек
RESULT_MSG_TTL = _int("RESULT_MSG_TTL", 15)  # через сколько сек удалять сообщение с результатом
BANNER_CHECK_INTERVAL = _int("BANNER_CHECK_INTERVAL", 30)  # сек между проверками авторассылки

# ==== БД ====
# В Docker путь задан через DB_PATH=/app/data/casino.db.
# Локально по умолчанию — data/casino.db в корне проекта.
_DEFAULT_DB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "casino.db"
)
DB_PATH = os.getenv("DB_PATH", _DEFAULT_DB)

# ==== Настройки, которые админ может менять прямо из панели (/admin → Настройки) ====
# key -> (название, значение по умолчанию из .env)
SETTINGS = {
    "APP_MODE": ("Режим: business / fun", APP_MODE),
    "COMMISSION_PERCENT": ("Комиссия казино, %", COMMISSION_PERCENT),
    "MIN_BET": ("Мин. ставка 💰", MIN_BET),
    "MAX_BET": ("Макс. ставка 💰", MAX_BET),
    "POINTS_MIN_BET": ("Мин. ставка ⭐", POINTS_MIN_BET),
    "POINTS_MAX_BET": ("Макс. ставка ⭐", POINTS_MAX_BET),
    "POINTS_BUY_RATE": ("Курс 💰→⭐: 100 💰 = N ⭐", POINTS_BUY_RATE),
    "POINTS_SELL_RATE": ("Курс ⭐→💰: 100 ⭐ = N 💰", POINTS_SELL_RATE),
    "WITHDRAW_MIN": ("Мин. вывод 💰", WITHDRAW_MIN),
    "WITHDRAW_FEE_PERCENT": ("Комиссия за вывод, %", WITHDRAW_FEE_PERCENT),
    "JOIN_TIMEOUT": ("Ожидание соперника, сек", JOIN_TIMEOUT),
    "MOVE_TIMEOUT": ("Ожидание хода, сек", MOVE_TIMEOUT),
    "DICE_ROLL_DELAY": ("Имитация броска, сек", DICE_ROLL_DELAY),
    "RESULT_MSG_TTL": ("Удаление результата, сек", RESULT_MSG_TTL),
    "START_BALANCE": ("Стартовый баланс 💰", START_BALANCE),
    "START_POINTS": ("Стартовые очки ⭐", START_POINTS),
    "DONATE_CARD_TYPE": ("Донат: тип карты/банк 🏦", DONATE_CARD_TYPE),
    "DONATE_CARD_NUMBER": ("Донат: номер карты 💳", DONATE_CARD_NUMBER),
    "DONATE_CARD_NAME": ("Донат: получатель (ФИО) 👤", DONATE_CARD_NAME),
}


def load_runtime_settings() -> None:
    """Применяет настройки из БД поверх значений из .env (вызывается после init_db).
    Числовые настройки приводятся к int, строковые (донат-реквизиты) остаются строками."""
    from database import get_all_settings
    for key, value in get_all_settings().items():
        if key in SETTINGS:
            default = SETTINGS[key][1]
            if isinstance(default, str):
                globals()[key] = value
            else:
                try:
                    globals()[key] = int(value)
                except (TypeError, ValueError):
                    pass


def get_runtime_int(key: str, default: int | None = None) -> int:
    """Читает числовую настройку из БД (чтобы изменения из веб-админки
    сразу применялись в боте без перезапуска)."""
    fallback = getattr(config_module(), key, 0) if default is None else default
    try:
        from database import get_all_settings
        raw = get_all_settings().get(key)
        if raw is not None:
            return int(raw)
    except Exception:
        pass
    try:
        return int(fallback)
    except (TypeError, ValueError):
        return 0


def config_module():
    import sys
    return sys.modules[__name__]


def get_app_mode() -> str:
    """Текущий режим сайта. Читаем БД каждый раз: админ может переключить
    «Бизнес/Развлечение» в веб-панели без перезапуска бота."""
    try:
        from database import get_all_settings
        raw = str(get_all_settings().get("APP_MODE", APP_MODE)).strip().lower()
    except Exception:
        raw = APP_MODE
    return raw if raw in ("business", "fun") else "business"


def payments_enabled() -> bool:
    return get_app_mode() == "business"


FUN_MODE_MESSAGE = (
    "🎲 Сейчас режим «Развлечение»: играем ради веселья, "
    "пополнения и выводы отключены."
)


def check() -> list[str]:
    errors = []
    if not BOT_TOKEN:
        errors.append("BOT_TOKEN не задан в файле .env")
    return errors

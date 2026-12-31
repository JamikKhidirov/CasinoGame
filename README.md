<a id="top"></a>
<div align="center">

<img src="assets/banner.svg" alt="Casino Game — анимированный баннер" width="100%"/>

<a href="https://github.com/JamikKhidirov/CasinoGame">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=24&duration=2600&pause=700&color=60A5FA&center=true&vCenter=true&multiline=true&width=900&height=120&lines=One+Docker+command+%E2%80%94+the+whole+stack;Telegram+Bot+%2B+Mini+App;Blackjack+%C2%B7+Durak+%C2%B7+Dice;2%E2%80%934+players+%C2%B7+real+time" alt="Анимация: возможности проекта"/>
</a>

<br/>

<img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white"/>
<img alt="Node.js 20" src="https://img.shields.io/badge/Node.js-20-339933?style=for-the-badge&logo=node.js&logoColor=white"/>
<img alt="aiogram 3" src="https://img.shields.io/badge/aiogram-3-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white"/>
<img alt="Socket.io" src="https://img.shields.io/badge/Socket.io-realtime-010101?style=for-the-badge&logo=socket.io&logoColor=white"/>

<br/>

<img alt="SQLite" src="https://img.shields.io/badge/SQLite-WAL-003B57?style=for-the-badge&logo=sqlite&logoColor=white"/>
<img alt="Docker" src="https://img.shields.io/badge/Docker-one%20command-2496ED?style=for-the-badge&logo=docker&logoColor=white"/>
<img alt="Tests" src="https://img.shields.io/badge/tests-177%20passed-10B981?style=for-the-badge&logo=checkmarx&logoColor=white"/>
<img alt="Mini App" src="https://img.shields.io/badge/Telegram-Mini%20App-26A5E4?style=for-the-badge&logo=telegram&logoColor=white"/>

<br/><br/>

**Блэкджек, дурак и кости для 2–4 игроков в реальном времени.**  
Telegram-бот, веб-сайт, касса с выводом на карту/счёт, админ-панель и Telegram
Mini App — в **одном Docker-контейнере**.  
Балансы, история игр и активные комнаты сохраняются в **SQLite**. Два режима:
«Бизнес» с пополнениями и «Развлечение» — только игра.

</div>

---

## 📚 Документация

<p align="center">
  <a href="README.md"><img alt="README" src="https://img.shields.io/badge/📖_README-обзор-3b82f6?style=for-the-badge"/></a>
  <a href="ARCHITECTURE.md"><img alt="Architecture" src="https://img.shields.io/badge/🏗_ARCHITECTURE-архитектура-8b5cf6?style=for-the-badge"/></a>
  <a href="DEPLOY.md"><img alt="Deploy" src="https://img.shields.io/badge/📦_DEPLOY-развёртывание-10b981?style=for-the-badge"/></a>
  <a href="API.md"><img alt="API" src="https://img.shields.io/badge/🔗_API-справочник-f59e0b?style=for-the-badge"/></a>
  <a href="BACKEND.md"><img alt="Backend" src="https://img.shields.io/badge/⚙️_BACKEND-онлайн--игра-0ea5e9?style=for-the-badge"/></a>
  <a href="BACKEND_TUTORIAL.md"><img alt="Tutorial" src="https://img.shields.io/badge/🎓_TUTORIAL-обучение-ec4899?style=for-the-badge"/></a>
</p>

| Документ | О чём |
|----------|-------|
| [🏗 ARCHITECTURE.md](ARCHITECTURE.md) | Компоненты, потоки данных, Mermaid-схемы, схема БД |
| [⚙️ BACKEND.md](BACKEND.md) | Как устроен онлайн-бэкенд: сокеты, комнаты, правила игр, выплаты, запуск бота и Docker |
| [🎓 BACKEND_TUTORIAL.md](BACKEND_TUTORIAL.md) | Пошаговый обучающий гайд: как собрать такой бэкенд самому, с анимациями |
| [📦 DEPLOY.md](DEPLOY.md) | Развёртывание, `.env`, тома, backup, HTTPS, troubleshooting |
| [🚀 deploy/VPS.md](deploy/VPS.md) | Пошаговый деплой на свой VPS: Docker, Caddy, домен, HTTPS, cron-backup |
| [🔗 API.md](API.md) | HTTP API, Socket.io события, модели данных, примеры |
| [📖 README.md](README.md) | Этот файл — быстрый старт и обзор |

Живые анимации бэкенда: [🎬 полный цикл комнаты](assets/backend-demo.html) ·
[🗺 схема потока](assets/backend-flow.svg).

---

## ✨ Возможности

| | Возможность | Детали |
|---|-------------|--------|
| 🎮 | **3 игры** | Блэкджек 21, дурак, кости — 2–4 игрока |
| ⚡ | **Реальное время** | Socket.io: ходы приходят мгновенно всем |
| 🤖 | **Telegram-бот** | aiogram 3, игры в чате, ежедневный бонус, рефералы |
| 🔑 | **Вход по коду** | Одноразовый код из бота, общий аккаунт и кошелёк с сайтом |
| 📱 | **Mini App** | Общий баланс и Telegram ID с ботом |
| 💳 | **Касса** | Пополнение и вывод на карту или банковский счёт |
| 🎛 | **2 режима** | «Бизнес» — деньги включены, «Развлечение» — только игра |
| 🛠 | **Админ-панель** | Веб + Telegram-админка, статистика, балансы, заявки, режим |
| 🧹 | **Чистые комнаты** | Пустые комнаты исчезают из списка и удаляются автоматически |
| 💾 | **SQLite** | WAL-режим, одна база для бота и веба |
| 🐳 | **Один контейнер** | Бот + веб + Socket.io + БД одной командой |
| 🎨 | **Glassmorphism** | Анимации, адаптив, тёмная тема |
| 🛡 | **Защита** | Rate limit, CSP, скрытые карты, непривилегированный пользователь |

---

## 🚀 Запуск одной командой

```bash
# 1. Клонировать репозиторий
git clone https://github.com/JamikKhidirov/CasinoGame.git
cd CasinoGame

# 2. Создать .env из шаблона
cp .env.example .env
```

Откройте `.env` и обязательно задайте:

```env
BOT_TOKEN=токен_от_@BotFather
ADMIN_IDS=ваш_telegram_id
ADMIN_PASSWORD=надёжный_пароль_для_админки
```

Затем:

```bash
# 3. Поднять ВЕСЬ стек: бот + веб + Socket.io + SQLite
docker compose up -d --build
```

> ⏳ Первая сборка занимает несколько минут: компилируется нативный модуль `sqlite3`.

Готово. В одном контейнере одновременно работают:

| Сервис | Адрес / описание |
|--------|------------------|
| 🤖 Telegram-бот | polling, команды и игры в чате |
| 🌐 Веб-сайт | http://localhost:3000 |
| 🎮 Игровая комната | http://localhost:3000/game |
| 🛠 Админ-панель | http://localhost:3000/admin |
| ❤️ Health check | http://localhost:3000/health |
| 💾 SQLite | том `casino_game_data` → `/app/data/casino.db` |

<details>
<summary>🛑 Остановка, логи и обновление</summary>

```bash
docker compose logs -f        # логи бота и веб-сервера
docker compose restart        # перезапуск
docker compose down           # остановить, данные сохраняются
docker compose down -v        # остановить и УДАЛИТЬ базу

git pull                      # обновление
docker compose up -d --build
```

</details>

<details>
<summary>🐳 Запуск контейнера без docker compose (docker build + docker run)</summary>

```bash
# собрать образ
docker build -t casino-game:latest .

# запустить контейнер (порт 3000 доступен на всех интерфейсах)
docker run -d \
  --name casino-game \
  --env-file .env \
  -p 0.0.0.0:3000:3000 \
  -v casino_game_data:/app/data \
  --restart unless-stopped \
  casino-game:latest

# проверить
docker ps --filter name=casino-game
docker logs -f casino-game
curl http://localhost:3000/health
```

Внутри контейнера сервер слушает `0.0.0.0:3000` (`HOST` и `PORT` уже заданы
в `Dockerfile`). Том `casino_game_data` хранит SQLite-базу между перезапусками.
Перезапуск: `docker restart casino-game`, остановка: `docker stop casino-game`.

Подробнее — [DEPLOY.md → 🐳 Запуск в Docker](DEPLOY.md#-запуск-в-docker).

</details>

<details>
<summary>☁️ Запуск в Amvera Cloud</summary>

В корне уже есть `amvera.yml` — Amvera собирает проект по `Dockerfile` (docker-compose там не поддерживается).

1. Подключите репозиторий в Amvera.
2. В панели задайте переменные: `BOT_TOKEN`, `ADMIN_IDS`, `ADMIN_PASSWORD`.
3. Порт — `3000`, постоянное хранилище уже примонтировано в `/app/data`.

Подробнее: [DEPLOY.md](DEPLOY.md#-деплой-в-amvera-cloud).

</details>

<details>
<summary>🌍 Запуск на своём VPS с HTTPS (Caddy)</summary>

Production-стек: приложение + Caddy с автоматическим сертификатом Let's Encrypt.
Порт `3000` наружу не публикуется, WebSocket и Socket.io проксируются автоматически.

```bash
git clone https://github.com/JamikKhidirov/CasinoGame.git
cd CasinoGame
sudo bash deploy/install.sh
```

Скрипт установит Docker, спросит `BOT_TOKEN`, `ADMIN_IDS`, пароль и домен,
создаст `.env`, соберёт образ и поднимет сайт.

Требования: Ubuntu 22.04/24.04, 1–2 ГБ RAM, публичный IPv4.
Домен не обязателен — можно взять бесплатный `203-0-113-10.sslip.io`.

📚 Полная инструкция: [deploy/VPS.md](deploy/VPS.md) — DNS, firewall, Telegram
Mini App, обновление, backup, логи и troubleshooting.

</details>

<details>
<summary>💻 Локальный запуск без Docker (разработка)</summary>

```bash
pip install -r configs/requirements.txt
cd casino && npm install && cd ..
```

Затем одним запуском из корня проекта — **бот сам поднимет сайт**:

```bash
python bot/main.py
```

Что произойдёт:

```text
🤖 Telegram-бот (polling)          → команды, игры в чате
🌐 Сайт      http://localhost:3000 → блэкджек, дурак, кости
🛠 Админка   http://localhost:3000/admin
💾 SQLite    data/casino.db        → общая база бота и сайта
```

Полезные флаги:

```bash
# только бот, сайт уже запущен отдельно
WEB_AUTOSTART=0 python bot/main.py

# только сайт
node casino/server.js
```

База по умолчанию создаётся в `data/casino.db`. Если `node` не в PATH,
бот попробует найти Node.js в стандартных папках установки.

> В комнате можно играть одному: создатель нажимает **«🤖 Добавить бота»**,
> затем **«▶ Начать игру»** — бот сам делает ходы.

</details>

---

## 🎮 Игры

| Игра | Игроки | Правила |
|------|--------|---------|
| 🃏 **Блэкджек 21** | 2–4 | Берите карты или остановитесь. Побеждает лучшая сумма ≤ 21. Перебор — проигрыш. |
| ♠️ **Дурак** | 2–4 | Козырь, атака и защита, подкидывание карт, «бито» и «взять». |
| 🎲 **Кости** | 2–4 | Каждый бросает кубик, у кого больше — тот забирает банк. |

<details>
<summary>🎯 Подробные правила и таймауты</summary>

**Блэкджек**
- Каждому раздаётся 2 карты из колоды 36 карт.
- Туз = 11 (или 1 при переборе), J/Q/K = 10.
- `hit` — взять карту, `stand` — остановиться.
- При 21 или переборе ход завершается автоматически.
- Побеждает лучшая сумма ≤ 21; равные лучшие суммы делят банк.

**Дурак**
- Колода 36 карт, козырь — нижняя карта.
- У каждого по 6 карт; атакующий кладёт карту, защищающийся бьёт старшей той же масти или козырем.
- Атакующий может подкидывать карты того же достоинства.
- «Бито» — карты в сброс, оба добирают до 6. «Взять» — защищающийся забирает карты.
- Проигрывает тот, у кого остались карты, когда колода закончилась.

**Кости**
- Каждый бросает кубик 1–6, побеждает наибольшее значение.
- При равенстве победители делят банк.

**Таймауты**
- `MOVE_TIMEOUT` секунд на ход (по умолчанию 30).
- Блэкджек — авто-`stand`; дурак — защищающийся берёт, атакующий завершает кон; кости — авто-бросок.
- Отключившийся игрок всё равно получает авто-ход.

</details>

- 💰 Ставки списываются при старте и выплачиваются из общего банка.
- 🔄 После игры создатель комнаты может нажать «Играть ещё».
- 🎁 В боте доступны `/daily` (ежедневный бонус) и `/ref` (рефералы).

---

## 🏗 Архитектура за 10 секунд

```mermaid
flowchart LR
    U["🌐 Browser /<br/>Telegram"]:::client
    N["🟢 Node.js 20<br/>Express + Socket.io"]:::node
    P["🐍 Python 3.12<br/>aiogram 3"]:::py
    W["🎨 web/<br/>index · game · admin"]:::web
    DB[("💾 SQLite<br/>casino.db · WAL")]:::db

    U -->|HTTP + WebSocket| N
    U -->|Bot API polling| P
    N --> W
    N <-->|users · transactions<br/>game_stats · web_rooms| DB
    P <-->|users · transactions<br/>game_stats| DB

    classDef client fill:#1e3a8a,stroke:#60a5fa,color:#fff
    classDef node fill:#064e3b,stroke:#10b981,color:#fff
    classDef py fill:#1e40af,stroke:#3b82f6,color:#fff
    classDef web fill:#4c1d95,stroke:#8b5cf6,color:#fff
    classDef db fill:#78350f,stroke:#f59e0b,color:#fff
```

Подробнее: [🏗 ARCHITECTURE.md](ARCHITECTURE.md).

---

## 📁 Структура проекта

<details open>
<summary>Развернуть дерево файлов</summary>

```text
CasinoGame/
├── bot/                    # 🤖 Telegram-бот (aiogram 3)
│   ├── main.py             # точка входа бота
│   ├── database.py         # SQLite: пользователи, транзакции, игры
│   ├── keyboards.py        # клавиатуры бота
│   ├── utils.py            # форматирование и экранирование
│   ├── handlers/           # команды, кнопки, FSM-сценарии, админка
│   └── services/           # комнаты, баннеры, справочник игр
│
├── casino/                 # 🎰 веб-казино
│   ├── server.js           # Express + Socket.io + SQLite
│   ├── package.json        # Node.js-зависимости
│   └── webapp/             # React-фронтенд (Vite)
│       ├── src/
│       │   ├── pages/      # HomePage, GamePage, DonatePage, AdminPage, …
│       │   ├── components/ # шапка, навигация, карты
│       │   ├── context/    # сессия игрока и режим работы
│       │   └── styles.css  # glassmorphism и адаптив
│       └── dist/           # сборка, её отдаёт Express
│
├── configs/                # ⚙️ конфигурация
│   ├── config.py           # настройки из .env + runtime из БД
│   └── requirements.txt    # Python-зависимости
│
├── data/                   # 💾 SQLite (casino.db, final_test.db)
├── tests/                  # 🧪 run_tests.py (117) + web_e2e.js (60)
├── assets/                 # 🎞 баннеры + анимации бэкенда
│   ├── backend-demo.html   # полный цикл комнаты
│   └── backend-flow.svg    # схема потока запроса
│
├── Dockerfile              # Python + Node.js в одном образе
├── docker-compose.yml      # один сервис = весь стек
├── start.sh                # единая точка входа: бот + сайт
├── amvera.yml              # конфигурация Amvera Cloud
├── .env.example            # шаблон переменных окружения
├── .gitignore / .dockerignore / .gitattributes
│
├── README.md
├── ARCHITECTURE.md
├── BACKEND.md
├── BACKEND_TUTORIAL.md
├── DEPLOY.md
└── API.md
```

</details>

---

## 💾 Где сохраняются данные

Бот и веб-сервер используют **одну и ту же SQLite-базу** по пути `DB_PATH` (в Docker — `/app/data/casino.db`).

| Таблица | Что хранит |
|---------|------------|
| `users` | пользователи, баланс 💰, очки ⭐, рефералы |
| `transactions` | все операции: ставки, выигрыши, возвраты, пополнения |
| `game_stats` | история игр и статистика |
| `web_rooms` | снимки активных веб-комнат (переживают перезапуск) |
| `promocodes`, `promo_uses` | промокоды |
| `deposits` | заявки на пополнение (`source`: сайт или бот) |
| `withdrawals` | заявки на вывод + реквизиты карты/счёта и получатель |
| `login_codes`, `web_sessions` | коды входа и сессии сайта/админки |
| `banners`, `banner_sends` | баннеры и рассылки |
| `settings` | настройки админа, включая режим `APP_MODE` |

Файл базы лежит в Docker-томе `casino_game_data`. Пересборка контейнера **не удаляет** данные. Backup и восстановление — в [DEPLOY.md](DEPLOY.md#-backup-и-восстановление).

> Пользователи Telegram Mini App используют свой настоящий Telegram ID и видят тот же баланс, что и в боте.  
> Гости сайта без Telegram получают отрицательный ID и отдельный стартовый баланс.

---

## 🔐 Админ-панель

Откройте `http://localhost:3000/admin`. Вход — по одноразовому коду из бота:

1. В Telegram отправьте `/admin`.
2. Нажмите «🌐 Войти в веб-админку (код)».
3. Введите код на сайте.

Доступ есть только у Telegram ID из `ADMIN_IDS`. Если панель отключена
(`ADMIN_PANEL_ENABLED=0`) или `ADMIN_IDS` пуст, сайт покажет «Админ-панель
недоступна» и не пустит дальше. Запасной пароль `ADMIN_PASSWORD` работает только
если он задан явно и включён `ADMIN_PASSWORD_LOGIN=1`.

| Возможность | Описание |
|-------------|----------|
| 📊 Статистика | пользователи, суммарный баланс, комнаты, игры, текущий режим |
| 🔴 Активные комнаты | список и принудительное закрытие с возвратом ставок |
| 💳 Заявки на пополнение | подтверждение с зачислением на баланс |
| 💸 Заявки на вывод | карта/счёт, имя получателя, банк; подтверждение или возврат |
| 👥 Баланс игрока | изменение по ID с записью в `transactions` |
| 🎛 Режим работы | переключатель «Бизнес / Развлечение» без перезапуска |
| ⚙️ Реквизиты | карта для пополнения, лимит и подсказка для вывода |
| 📢 Рассылка | сообщение всем онлайн-игрокам сайта |
| 🧾 Транзакции | последние 50 операций |

Telegram-админка бота (`/admin`) остаётся отдельной и работает через команды бота.

---

## 📱 Telegram Mini App

1. Задайте `BOT_TOKEN` в `.env`.
2. Поднимите стек: `docker compose up -d --build` (локально) или `sudo bash deploy/install.sh` (VPS с HTTPS).
3. Сайт должен быть доступен по **HTTPS** на публичном домене (Telegram требует HTTPS).
4. В `@BotFather`: `/setmenubutton` → укажите URL вашего сайта.
5. Пользователь открывает Mini App из бота — используется его Telegram-имя и ID.

Подробнее про HTTPS и reverse proxy: [DEPLOY.md](DEPLOY.md#-telegram-mini-app-и-https).
Пошаговый деплой на VPS с Caddy: [deploy/VPS.md](deploy/VPS.md).

---

## ⚙️ Переменные окружения

<details>
<summary>Показать основные переменные</summary>

| Переменная | По умолчанию | Описание |
|------------|--------------|----------|
| `BOT_TOKEN` | — | токен от @BotFather |
| `ADMIN_IDS` | — | Telegram ID админов через запятую |
| `ADMIN_PASSWORD` | — | запасной пароль веб-админки (только если задан явно) |
| `ADMIN_PANEL_ENABLED` | `1` | `0` — полностью закрыть `/admin` |
| `APP_MODE` | `business` | `business` — деньги включены; `fun` — только игра |
| `WEB_URL` | `http://localhost:3000` | публичный адрес сайта для кнопок бота |
| `DOMAIN` | — | домен для VPS-стека; Caddy выпустит HTTPS (`deploy/VPS.md`) |
| `PORT` | `3000` | порт веб-сервера |
| `DB_PATH` | `/app/data/casino.db` | путь к SQLite |
| `START_BALANCE` | `1000` | стартовый баланс 💰 |
| `START_POINTS` | `2000` | стартовые очки ⭐ |
| `MIN_BET` / `MAX_BET` | `1` / `1000000` | лимиты ставок |
| `COMMISSION_PERCENT` | `0` | комиссия казино, % |
| `WITHDRAW_MIN` | `1000` | минимальная сумма вывода |
| `WITHDRAW_NOTE` | «Выплата на карту или счёт…» | подсказка на странице вывода |
| `MOVE_TIMEOUT` | `30` | секунд до авто-хода |
| `CORS_ORIGIN` | `*` | CORS для Socket.io |

</details>

Полный список — в [DEPLOY.md](DEPLOY.md#-переменные-окружения).

---

## 🧪 Тесты

```bash
# Windows PowerShell
$env:PYTHONIOENCODING="utf-8"; python tests/run_tests.py

# Linux / macOS
python tests/run_tests.py
```

Ожидаемый результат:

```text
ВСЕ ТЕСТЫ ПРОЙДЕНЫ (117)
```

### E2E-тест веб-казино

Проверяет настоящий сервер через Socket.io: партии в кости, блэкджек и дурака
двумя игроками, соло-игру с ботом, вход по коду, кассу, вывод, режим и очистку
комнат (нужен `npm install` в `casino/`):

```bash
node tests/web_e2e.js
# или
cd casino && npm test
```

Ожидаемый результат:

```text
ПРОЙДЕНО: 60, ПРОВАЛЕНО: 0
ALL_WEB_E2E_OK
```

<details>
<summary>Что покрывают тесты</summary>

- база данных, пользователи, балансы и очки;
- депозиты, вывод на карту/счёт, переводы, промокоды;
- режим «Бизнес / Развлечение» и серверные запреты в `fun`;
- комнаты, ставки, ничьи, игра с ботом;
- очистка комнат: скрытие без онлайна и удаление после выхода;
- статистика, баннеры и рассылки;
- настройки, изменяемые админом.

</details>

---

## 🛠 Быстрый troubleshooting

| Проблема | Решение |
|----------|---------|
| Контейнер не стартует | `docker compose logs -f` — чаще всего не задан `BOT_TOKEN` |
| Порт 3000 занят | Измените `"3000:3000"` на `"8080:3000"` в `docker-compose.yml` |
| Не пускает в админку | Войдите по коду из бота (`/admin` → «Войти в веб-админку») или задайте `ADMIN_PASSWORD` |
| `/game` или `/admin` → 503 | Не собрался фронтенд: `cd casino/webapp && npm install && npm run build` |
| Данные пропали | Не используйте `docker compose down -v` — он удаляет том с базой |
| Mini App не открывается | Нужен HTTPS-домен, а не `localhost` |

Полный troubleshooting: [DEPLOY.md](DEPLOY.md#-troubleshooting).

---

<div align="center">

### 🔗 Полезные ссылки

[🏗 Архитектура](ARCHITECTURE.md) · [⚙️ Бэкенд](BACKEND.md) · [🎓 Обучение](BACKEND_TUTORIAL.md) · [📦 Развёртывание](DEPLOY.md) · [🔗 API](API.md)

<br/>

**Удачи в игре! 🎰🃏♠️🎲**

<a href="#top">⬆ Наверх</a>

</div>

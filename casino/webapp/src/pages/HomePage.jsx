import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { useApp } from "../context/AppContext.jsx";
import { api } from "../lib/api.js";
import {
  DURAK_MODES,
  GAMES,
  GAME_CATEGORIES,
  STATUS,
  fmt,
  guestIdentity,
  parseRoomCode,
  playerName,
  playersLabel,
  saveGuestName,
} from "../lib/format.js";
import { getSocket } from "../lib/socket.js";

const BET_PRESETS = [10, 50, 100, 500, 1000];
const GAME_ENTRIES = Object.entries(GAMES);

function RoomCard({ room, onJoin }) {
  const info = GAMES[room.gameType] || GAMES.blackjack;
  return (
    <button type="button" className="room-card room-card-v2" onClick={() => onJoin(room.id)}>
      <span className={`room-card-icon game-${room.gameType}`}>{info.icon}</span>
      <span className="room-card-body">
        <span className="room-head">
          <strong>{info.title}</strong>
          <span className={`badge ${room.status}`}>{STATUS[room.status] || room.status}</span>
        </span>
        <span className="room-meta">
          <span>💰 {fmt(room.bet)}</span>
          <span>
            👥 {room.players.length}/{room.maxPlayers}
          </span>
        </span>
        <span className="room-players">
          {room.players.map((player) => (
            <span key={player.id} className="player-tag">
              {player.isBot ? "🤖 " : ""}
              {player.name}
            </span>
          ))}
        </span>
      </span>
      <span className="room-join-cta">Войти →</span>
    </button>
  );
}

function AccountCard() {
  const { user, loginWithCode, logout, notify } = useApp();
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [bot, setBot] = useState(null);

  useEffect(() => {
    api.anon("/api/bot").then(setBot).catch(() => {});
  }, []);

  const submit = async (event) => {
    event.preventDefault();
    if (!code.trim() || busy) return;
    setBusy(true);
    try {
      await loginWithCode(code.trim());
      setCode("");
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusy(false);
    }
  };

  if (user) {
    return (
      <section className="card account-card account-card-v2" id="account">
        <div className="section-title">
          <h2>🔐 Ваш аккаунт</h2>
          <span className="badge approved">привязан</span>
        </div>
        <div className="account-grid">
          <div>
            <span className="muted small">Имя</span>
            <strong>{playerName(user)}</strong>
          </div>
          <div>
            <span className="muted small">ID в базе</span>
            <strong className="mono">{user.id}</strong>
          </div>
          <div>
            <span className="muted small">Кошелёк</span>
            <strong>💳 {fmt(user.balance)}</strong>
          </div>
          <div>
            <span className="muted small">Очки ⭐</span>
            <strong>{fmt(user.points)}</strong>
          </div>
        </div>
        <p className="muted small">
          Этот ID — ваш Telegram ID. Баланс общий с ботом: пополнение, вывод и ставки видны
          и на сайте, и в Telegram.
        </p>
        <button type="button" className="btn btn-ghost btn-small" onClick={logout}>
          Выйти из аккаунта
        </button>
      </section>
    );
  }

  return (
    <section className="card account-card account-card-v2" id="account">
      <div className="section-title">
        <h2>🔐 Вход по коду из Telegram</h2>
      </div>
      <ol className="steps">
        <li>
          Откройте бота{bot?.username ? <> — <a href={bot.url} target="_blank" rel="noreferrer">@{bot.username}</a></> : null} в Telegram.
        </li>
        <li>Нажмите «🌐 Войти на сайт» — бот пришлёт код и покажет ваш ID.</li>
        <li>Введите код ниже: сайт откроется под вашим аккаунтом и кошельком.</li>
      </ol>
      <form className="row-form" onSubmit={submit}>
        <input
          className="input code-input"
          value={code}
          onChange={(event) => setCode(event.target.value.toUpperCase())}
          placeholder="КОД ИЗ TELEGRAM"
          maxLength={12}
          autoComplete="one-time-code"
          inputMode="text"
        />
        <button type="submit" className="btn btn-primary" disabled={busy || !code.trim()}>
          {busy ? <span className="spinner" /> : "Войти"}
        </button>
      </form>
      <p className="muted small">
        Без входа можно играть как гость — но баланс будет гостевым и не сохранится в боте.
      </p>
    </section>
  );
}

export default function HomePage() {
  const { token, user, notify } = useApp();
  const navigate = useNavigate();
  const location = useLocation();
  const guest = useMemo(() => guestIdentity(), []);
  const [name, setName] = useState(user ? playerName(user) : guest.name);
  const [category, setCategory] = useState("all");
  const [selectedGame, setSelectedGame] = useState("blackjack");
  const [bet, setBet] = useState(100);
  const [maxPlayers, setMaxPlayers] = useState(2);
  const [durakMode, setDurakMode] = useState("classic");
  const [rooms, setRooms] = useState([]);
  const [roomsLoading, setRoomsLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [joinCode, setJoinCode] = useState("");
  const pendingRef = useRef(null);
  const connectTimerRef = useRef(null);

  const game = GAMES[selectedGame] || GAMES.blackjack;
  const maxAllowedPlayers = game.maxPlayers || 4;
  const visibleGames = useMemo(
    () => GAME_ENTRIES.filter(([, item]) => category === "all" || item.category === category),
    [category]
  );

  useEffect(() => {
    if (user) setName(playerName(user));
  }, [user]);

  useEffect(() => {
    setMaxPlayers((current) => {
      const value = Number(current) || 2;
      return Math.min(Math.max(2, value), maxAllowedPlayers);
    });
  }, [maxAllowedPlayers]);

  // Старые ссылки вида /?room=CODE тоже ведут в комнату.
  useEffect(() => {
    const roomParam = new URLSearchParams(location.search).get("room");
    if (!roomParam) return;
    const code = parseRoomCode(roomParam);
    if (code) navigate(`/join/${encodeURIComponent(code)}`, { replace: true });
  }, [location.search, navigate]);

  // Переход по ссылке «Войти» с другой страницы: /#account
  useEffect(() => {
    if (location.hash !== "#account") return;
    const node = document.getElementById("account");
    if (node) node.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [location.hash, user]);

  const loadRooms = useCallback(async () => {
    setRoomsLoading(true);
    try {
      const data = await api.anon("/api/rooms");
      setRooms(Array.isArray(data) ? data : []);
    } catch {
      /* сервер перезапускается */
    } finally {
      setRoomsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRooms();
    const timer = setInterval(loadRooms, 5000);
    return () => clearInterval(timer);
  }, [loadRooms]);

  useEffect(() => {
    const socket = getSocket();
    const onJoined = (data) => navigate(`/join/${encodeURIComponent(data.roomId)}`);
    const onError = (data) => {
      pendingRef.current = null;
      if (connectTimerRef.current) clearTimeout(connectTimerRef.current);
      setBusy(false);
      notify(data?.message || "Ошибка", "error");
    };
    const onConnectError = () => {
      pendingRef.current = null;
      if (connectTimerRef.current) clearTimeout(connectTimerRef.current);
      setBusy(false);
      notify("Нет соединения с сервером. Попробуйте ещё раз.", "error");
    };
    // Если соединение ещё устанавливалось — дожидаемся его и сразу отправляем
    // отложенное действие, без повторного нажатия кнопки пользователем.
    const onConnect = () => {
      const pending = pendingRef.current;
      if (!pending) return;
      pendingRef.current = null;
      if (connectTimerRef.current) clearTimeout(connectTimerRef.current);
      pending(socket);
    };
    socket.on("joined", onJoined);
    socket.on("error", onError);
    socket.on("connect_error", onConnectError);
    socket.on("connect", onConnect);
    return () => {
      socket.off("joined", onJoined);
      socket.off("error", onError);
      socket.off("connect_error", onConnectError);
      socket.off("connect", onConnect);
    };
  }, [navigate, notify]);

  useEffect(() => () => {
    if (connectTimerRef.current) clearTimeout(connectTimerRef.current);
    pendingRef.current = null;
  }, []);

  const displayName = () => {
    const value = (name || "").trim().slice(0, 24) || guest.name;
    saveGuestName(value);
    return value;
  };

  const runWhenConnected = (emit) => {
    if (busy) return;
    const socket = getSocket();
    if (socket.connected) {
      setBusy(true);
      emit(socket);
      return;
    }
    pendingRef.current = emit;
    setBusy(true);
    socket.connect();
    notify("Подключаемся к серверу…", "info");
    if (connectTimerRef.current) clearTimeout(connectTimerRef.current);
    connectTimerRef.current = setTimeout(() => {
      if (pendingRef.current) {
        pendingRef.current = null;
        setBusy(false);
        notify("Сервер не отвечает. Попробуйте ещё раз.", "error");
      }
    }, 8000);
  };

  const createRoom = () => {
    runWhenConnected((socket) => {
      socket.emit("join", {
        sessionToken: token || undefined,
        userId: guest.id,
        userName: displayName(),
        gameType: selectedGame,
        bet: Math.max(1, Number(bet) || 100),
        maxPlayers: Math.min(maxAllowedPlayers, Math.max(2, Number(maxPlayers) || 2)),
        durakMode: selectedGame === "durak" ? durakMode : undefined,
      });
    });
  };

  const joinRoom = (value = joinCode) => {
    const id = parseRoomCode(value);
    if (!id) {
      notify("Введите код комнаты или вставьте ссылку-приглашение", "error");
      return;
    }
    setJoinCode(id);
    runWhenConnected((socket) => {
      socket.emit("join", {
        sessionToken: token || undefined,
        userId: guest.id,
        userName: displayName(),
        roomId: id,
      });
    });
  };

  const onJoinInputPaste = (event) => {
    const text = event.clipboardData?.getData("text") || "";
    if (!/\/|room=/.test(text)) return;
    const id = parseRoomCode(text);
    if (!id) return;
    event.preventDefault();
    setJoinCode(id);
    notify(`Код комнаты распознан: ${id} ✨`, "success");
  };

  const openRooms = rooms.filter((room) => room.status !== "finished");

  return (
    <div className="stack home-stack">
      <section className="hero home-hero home-hero-v2">
        <div className="hero-copy">
          <span className="eyebrow">🎮 Онлайн-игры с друзьями на виртуальные монеты</span>
          <h1>
            Играй с друзьями
            <br />
            <span className="gradient-text">в реальном времени</span>
          </h1>
          <p className="muted hero-subtitle">
            {user
              ? `Вы вошли как ${playerName(user)} · 💳 ${fmt(user.balance)}`
              : "Войдите по коду из Telegram, чтобы играть со своим балансом"}
          </p>
          <div className="hero-chips">
            <span className="hero-chip">🎯 {GAME_ENTRIES.length} игр</span>
            <span className="hero-chip">👥 2–6 игроков</span>
            <span className="hero-chip">⚡ Без установки</span>
            <span className="hero-chip">🤖 Игра с ботами</span>
          </div>
        </div>

        <form
          className="quick-join-card"
          onSubmit={(event) => {
            event.preventDefault();
            joinRoom();
          }}
        >
          <div className="quick-join-head">
            <span className="quick-join-icon">🔗</span>
            <div>
              <strong>Войти в комнату</strong>
              <span className="muted small">по коду или ссылке-приглашению</span>
            </div>
          </div>
          <div className="quick-join-row">
            <input
              className="input quick-join-input"
              value={joinCode}
              onChange={(event) => setJoinCode(event.target.value.toUpperCase())}
              onPaste={onJoinInputPaste}
              placeholder="Код или ссылка…"
              maxLength={120}
              aria-label="Код комнаты или ссылка-приглашение"
            />
            <button type="submit" className="btn btn-primary" disabled={busy}>
              {busy ? <span className="spinner" /> : "Войти →"}
            </button>
          </div>
          <p className="muted small quick-join-hint">
            Вставьте ссылку целиком или введите 6-символьный код — сразу окажетесь за столом.
          </p>
        </form>
      </section>

      <div className="home-layout">
        <div className="home-main">
          <section className="card game-picker-card">
            <div className="section-title">
              <h2>🎲 Новая игра</h2>
              <span className="muted small">Выберите игру и настройте стол</span>
            </div>

            <div className="category-row" role="tablist" aria-label="Категории игр">
              {GAME_CATEGORIES.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  role="tab"
                  aria-selected={category === item.key}
                  className={`category-chip${category === item.key ? " is-active" : ""}`}
                  onClick={() => setCategory(item.key)}
                >
                  <span>{item.icon}</span> {item.label}
                </button>
              ))}
            </div>

            <div className="game-buttons">
              {visibleGames.map(([key, item]) => (
                <button
                  key={key}
                  type="button"
                  className={`game-button game-${key}${selectedGame === key ? " is-selected" : ""}`}
                  disabled={busy}
                  onClick={() => setSelectedGame(key)}
                  aria-pressed={selectedGame === key}
                >
                  <span className="game-icon">{item.icon}</span>
                  <span className="game-button-text">
                    <strong>{item.title}</strong>
                    <span className="muted small">{item.desc}</span>
                  </span>
                  <span className="game-max-badge">👥 {item.maxPlayers <= 2 ? "2" : `2–${item.maxPlayers}`}</span>
                  {selectedGame === key ? <span className="game-check">✓</span> : null}
                </button>
              ))}
            </div>

            <div className="selected-game-box selected-game-box-v2">
              <div className="selected-game-head">
                <span className={`selected-game-icon game-${selectedGame}`}>{game.icon}</span>
                <div>
                  <strong>{game.title}</strong>
                  <p className="muted small">{game.rules}</p>
                </div>
              </div>
            </div>

            <div className="fields-grid">
              <label className="field">
                <span>Ваше имя</span>
                <input
                  className="input"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  maxLength={24}
                  placeholder="Игрок"
                />
              </label>
              <label className="field">
                <span>Ставка 💰</span>
                <input
                  className="input"
                  type="number"
                  min={1}
                  value={bet}
                  onChange={(event) => setBet(event.target.value)}
                />
              </label>
              <label className="field">
                <span>Игроков за столом</span>
                <select
                  className="input"
                  value={maxPlayers}
                  onChange={(event) => setMaxPlayers(Number(event.target.value))}
                >
                  {Array.from({ length: Math.max(1, maxAllowedPlayers - 1) }, (_, index) => index + 2).map(
                    (count) => (
                      <option key={count} value={count}>
                        {count} {count === 1 ? "игрок" : count < 5 ? "игрока" : "игроков"}
                      </option>
                    )
                  )}
                </select>
              </label>
              {selectedGame === "durak" ? (
                <label className="field">
                  <span>Режим дурака</span>
                  <select
                    className="input"
                    value={durakMode}
                    onChange={(event) => setDurakMode(event.target.value)}
                  >
                    {Object.entries(DURAK_MODES).map(([key, item]) => (
                      <option key={key} value={key}>
                        {item.label}
                      </option>
                    ))}
                  </select>
                </label>
              ) : null}
            </div>

            {selectedGame === "durak" ? (
              <p className="muted small">{DURAK_MODES[durakMode]?.desc}</p>
            ) : null}

            <div className="preset-row bet-presets">
              {BET_PRESETS.map((value) => (
                <button
                  key={value}
                  type="button"
                  className={`preset${Number(bet) === value ? " is-active" : ""}`}
                  onClick={() => setBet(value)}
                >
                  {fmt(value)}
                </button>
              ))}
            </div>

            <button
              type="button"
              className="btn btn-primary create-game-btn"
              disabled={busy}
              onClick={createRoom}
            >
              {busy ? <span className="spinner" /> : `${game.icon} Создать комнату · ${game.short}`}
            </button>
            <p className="muted small create-hint">
              {playersLabel(game)} · Внутри комнаты можно нажать «🤖 Добавить бота» и играть одному.
            </p>
          </section>

          <section className="card rooms-card">
            <div className="section-title">
              <h2>🔥 Активные комнаты</h2>
              <button type="button" className="btn btn-ghost btn-small" onClick={loadRooms} disabled={roomsLoading}>
                {roomsLoading ? <span className="spinner" /> : "Обновить"}
              </button>
            </div>
            {openRooms.length ? (
              <div className="rooms-grid">
                {openRooms.map((room) => (
                  <RoomCard key={room.id} room={room} onJoin={joinRoom} />
                ))}
              </div>
            ) : (
              <div className="empty-state">
                <span className="empty-icon">🃏</span>
                <p className="muted">Комнат пока нет — создайте свою и позовите друзей по ссылке.</p>
              </div>
            )}
          </section>
        </div>

        <aside className="home-side">
          <AccountCard />

          <section className="quick-links">
            <Link to="/stats" className="quick-link">
              📊 <span>Топы и статистика</span>
            </Link>
            <Link to="/donate" className="quick-link">
              💳 <span>Пополнить баланс</span>
            </Link>
          </section>

          <section className="card howto-card">
            <div className="section-title">
              <h2>🚀 Как начать</h2>
            </div>
            <ol className="howto-list">
              <li>
                <span className="howto-step">1</span>
                <span>Выберите игру и создайте комнату.</span>
              </li>
              <li>
                <span className="howto-step">2</span>
                <span>Отправьте другу ссылку-приглашение — он сразу окажется в лобби.</span>
              </li>
              <li>
                <span className="howto-step">3</span>
                <span>Нажмите «Начать игру» и делайте ходы по очереди.</span>
              </li>
            </ol>
          </section>
        </aside>
      </div>
    </div>
  );
}

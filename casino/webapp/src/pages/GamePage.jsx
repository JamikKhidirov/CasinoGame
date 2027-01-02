import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { useApp } from "../context/AppContext.jsx";
import {
  COIN_SIDES,
  DURAK_MODES,
  GAMES,
  OUTCOME,
  ROULETTE_COLORS,
  RPS_CHOICES,
  STATUS,
  fmt,
  gameValueIcon,
  gameValueLabel,
  guestIdentity,
  hasResult,
  isChoiceGame,
  isLuckGame,
  playerName,
  playersLabel,
} from "../lib/format.js";
import { getSocket } from "../lib/socket.js";

const DICE_FACES = { 1: "⚀", 2: "⚁", 3: "⚂", 4: "⚃", 5: "⚄", 6: "⚅" };
const DICE_PIPS = {
  1: [4],
  2: [0, 8],
  3: [0, 4, 8],
  4: [0, 2, 6, 8],
  5: [0, 2, 4, 6, 8],
  6: [0, 2, 3, 5, 6, 8],
};

function DiceCube({ value, idle = false }) {
  const pips = DICE_PIPS[value] || [];
  return (
    <div
      className={`dice-cube${idle ? " is-idle" : " anim-dice-roll"}`}
      aria-label={idle ? "Кубик" : `Кубик: ${value}`}
    >
      {Array.from({ length: 9 }, (_, index) => (
        <span key={index} className={`dice-pip-slot${pips.includes(index) ? " has-pip" : ""}`}>
          <span className="dice-pip" />
        </span>
      ))}
    </div>
  );
}

function DartShot({ value }) {
  const hit = Number(value) > 0;
  const offset = hit ? Math.max(7, 44 - Number(value) * 7.5) : 47;
  const angle = (-38 * Math.PI) / 180;
  const left = 50 + Math.cos(angle) * offset;
  const top = 50 + Math.sin(angle) * offset;
  return (
    <div className="sport-stage dart-stage">
      <div className="dartboard" aria-hidden="true">
        <span
          className={`dart-pin${hit ? " hit" : " miss"}`}
          style={{ left: `${left}%`, top: `${top}%` }}
        />
      </div>
      <span className="sport-caption">{hit ? `${value} очк.` : "Мимо"}</span>
    </div>
  );
}

function FootballShot({ value }) {
  const goal = Number(value) > 3;
  return (
    <div className={`sport-stage football-stage${goal ? " is-goal" : " is-miss"}`}>
      <div className="football-goal" aria-hidden="true">
        <span className="goal-net" />
      </div>
      <span className="football-ball" aria-hidden="true">⚽</span>
      <span className="sport-caption">{goal ? "ГОЛ! ⚽" : "Мимо"}</span>
    </div>
  );
}

function BasketballShot({ value }) {
  const goal = Number(value) > 3;
  return (
    <div className={`sport-stage basketball-stage${goal ? " is-goal" : " is-miss"}`}>
      <div className="basketball-hoop" aria-hidden="true">
        <span className="hoop-board" />
        <span className="hoop-rim" />
        <span className="hoop-net" />
      </div>
      <span className="basketball-ball" aria-hidden="true">🏀</span>
      <span className="sport-caption">{goal ? "Попадание! 🏀" : "Мимо"}</span>
    </div>
  );
}

function BowlingRoll({ value }) {
  const knocked = Math.max(0, Math.min(6, Number(value) || 0));
  return (
    <div className="sport-stage bowling-stage">
      <div className="bowling-lane" aria-hidden="true">
        <div className="bowling-pins">
          {Array.from({ length: 6 }, (_, index) => (
            <span
              key={index}
              className={`bowling-pin pin-${index + 1}${index < knocked ? " is-knocked" : ""}`}
              style={{ animationDelay: `${0.35 + index * 0.06}s` }}
            />
          ))}
        </div>
        <span className="bowling-ball">●</span>
      </div>
      <span className="sport-caption">{value} кегл.</span>
    </div>
  );
}

function WheelSpin({ value }) {
  const sector = Number(value) || 0;
  const end = 1440 - (sector * 30 + 15);
  return (
    <div className="sport-stage wheel-stage">
      <div className="wheel-wrap" aria-hidden="true">
        <span className="wheel-pointer" />
        <div className="wheel-disc" style={{ "--wheel-end": `${end}deg` }}>
          <span className="wheel-hub" />
        </div>
      </div>
      <span className="sport-caption">Сектор {sector}</span>
    </div>
  );
}

const ACTION_LABELS = {
  dice: "бросьте кубик",
  dart: "бросьте дротик",
  football: "ударьте по воротам",
  basketball: "бросьте мяч",
  bowling: "бросьте шар",
  slot: "крутите барабаны",
  wheel: "крутите колесо",
};

const ROLL_LABELS = {
  dice: "🎲 Бросить кубик",
  dart: "🎯 Бросить дротик",
  football: "⚽ Ударить по воротам",
  basketball: "🏀 Бросить мяч",
  bowling: "🎳 Бросить шар",
  slot: "🎰 Крутить барабаны",
  wheel: "🎡 Крутить колесо",
};

const CHOICE_OPTIONS = {
  coin: ["heads", "tails"],
  roulette: ["red", "black"],
  rps: ["rock", "paper", "scissors"],
};

const CHOICE_META = {
  heads: COIN_SIDES.heads,
  tails: COIN_SIDES.tails,
  red: ROULETTE_COLORS.red,
  black: ROULETTE_COLORS.black,
  rock: RPS_CHOICES.rock,
  paper: RPS_CHOICES.paper,
  scissors: RPS_CHOICES.scissors,
};

const CHOICE_PROMPTS = {
  coin: "Выберите сторону монетки:",
  roulette: "На какой цвет ставите?",
  rps: "Сделайте скрытый выбор:",
};

function Card({ card, hidden, className = "" }) {
  if (hidden || !card) {
    return <div className={`playing-card card-back ${className}`}>✦</div>;
  }
  const red = card.suit === "♥" || card.suit === "♦";
  return (
    <div className={`playing-card${red ? " red" : ""} ${className}`}>
      <span className="card-rank">{card.name}</span>
      <span className="card-suit">{card.suit}</span>
    </div>
  );
}

function cardBeats(card, target, trumpSuit) {
  if (!card || !target) return false;
  if (card.suit === target.suit) return card.value > target.value;
  return card.suit === trumpSuit && target.suit !== trumpSuit;
}

function nameOf(room, userId) {
  if (!userId) return "—";
  const player = room.players.find((item) => item.id === userId);
  return player ? player.name : "—";
}

function playerStatus(room, player) {
  if (room.gameType === "blackjack") {
    if (player.busted) return "Перебор";
    if (player.stood) return "Пас";
    if (room.currentTurn === player.id && room.status === "playing") return "Ходит";
    return "В игре";
  }
  if (room.gameType === "durak") {
    if (player.out) return "Вышел 🎉";
    if (room.attacker === player.id) return "Атакует";
    if (room.defender === player.id) return "Отбивается";
    return "Помогает";
  }
  if (room.gameType === "tictactoe" || room.gameType === "connect4") {
    if (room.currentTurn === player.id && room.status === "playing") return `Ходит ${player.mark || ""}`;
    return `Знак ${player.mark || "—"}`;
  }
  if (room.gameType === "coin") {
    if (hasResult(player)) return `Выбор: ${gameValueLabel("coin", player.dice)}`;
    return room.currentTurn === player.id && room.status === "playing" ? "Выбирает сторону" : "Ждёт выбора";
  }
  if (room.gameType === "roulette") {
    if (hasResult(player)) return `Ставка: ${gameValueLabel("roulette", player.dice)}`;
    return room.currentTurn === player.id && room.status === "playing" ? "Делает ставку" : "Ждёт ставки";
  }
  if (room.gameType === "rps") {
    if (hasResult(player)) return "Выбор сделан";
    return room.currentTurn === player.id && room.status === "playing" ? "Выбирает" : "Ждёт выбора";
  }
  if (isLuckGame(room.gameType)) {
    if (hasResult(player)) return `Результат: ${gameValueLabel(room.gameType, player.dice)}`;
    return room.currentTurn === player.id && room.status === "playing" ? "Делает ход" : "Ждёт хода";
  }
  return "";
}

function PlayersGrid({ room }) {
  return (
    <div className="players-grid">
      {room.players.map((player) => {
        const isMe = player.id === room.yourId;
        const isTurn = room.currentTurn === player.id && room.status === "playing";
        let hand = null;
        if (room.gameType === "blackjack") {
          const cards = [];
          for (const card of player.hand || []) cards.push(<Card key={card.id} card={card} />);
          const hiddenCount = Math.max(0, (player.handCount || 0) - (player.hand || []).length);
          for (let i = 0; i < hiddenCount; i += 1) cards.push(<Card key={`hidden-${i}`} hidden />);
          if (cards.length) hand = <div className="cards-row mini">{cards}</div>;
        }
        return (
          <div
            key={player.id}
            className={`player-card${isMe ? " is-me" : ""}${isTurn ? " is-turn" : ""}${player.connected === false ? " offline" : ""}`}
          >
            <div className="player-card-head">
              <span className="player-name">
                {isMe ? "🫵 " : ""}
                {player.name}
              </span>
              {room.gameType === "blackjack" && player.score !== null && player.score !== undefined ? (
                <span className="score-badge">{player.score}</span>
              ) : null}
            </div>
            <div className="muted small">{playerStatus(room, player)}</div>
            {hand}
            {!player.isBot && player.balance !== undefined ? (
              <div className="muted small">💳 {fmt(player.balance)}</div>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}

function LuckResult({ room, player, active }) {
  const gameType = room.gameType;
  const value = player.dice;
  const has = value !== null && value !== undefined;

  if (gameType === "coin") {
    if (!has) {
      return (
        <div className={`coin-placeholder${active ? " waiting active" : ""}`}>
          <span>🪙</span>
        </div>
      );
    }
    const side = COIN_SIDES[value] || { label: value, icon: "🪙" };
    return (
      <div key={`${value}`} className={`coin-result ${value}`}>
        <span className="coin-face anim-coin-flip">{side.icon}</span>
        <span className="luck-value">{side.label}</span>
      </div>
    );
  }

  if (gameType === "roulette") {
    if (!has) {
      return (
        <div className={`roulette-placeholder${active ? " waiting active" : ""}`}>
          <span>🎡</span>
        </div>
      );
    }
    const color = ROULETTE_COLORS[value] || { label: value, icon: "⚪" };
    return (
      <div key={`${value}`} className={`roulette-pick ${value}`}>
        <span className={`roulette-chip anim-roulette-chip ${value}`}>{color.icon}</span>
        <span className="luck-value">{color.label}</span>
      </div>
    );
  }

  if (gameType === "rps") {
    if (!has) {
      return (
        <div className={`rps-placeholder${active ? " waiting active" : ""}`}>
          <span>❔</span>
        </div>
      );
    }
    const pick = RPS_CHOICES[value] || { label: value, icon: "✊" };
    return (
      <div key={`${value}`} className="rps-pick">
        <span className="rps-emoji anim-rps">{pick.icon}</span>
        <span className="luck-value">{pick.label}</span>
      </div>
    );
  }

  if (gameType === "dice") {
    if (!has) {
      return (
        <div className={`luck-result dice-result waiting${active ? " active" : ""}`}>
          <DiceCube idle />
          <span className="luck-value muted">Бросок…</span>
        </div>
      );
    }
    return (
      <div key={String(value)} className="luck-result dice-result">
        <DiceCube value={value} />
        <span className="luck-value">{value}</span>
      </div>
    );
  }

  if (gameType === "dart") {
    if (!has) return <div className={`luck-emoji waiting${active ? " active" : ""}`}>🎯</div>;
    return (
      <div key={String(value)} className="luck-result">
        <DartShot value={value} />
      </div>
    );
  }

  if (gameType === "football") {
    if (!has) return <div className={`luck-emoji waiting${active ? " active" : ""}`}>⚽</div>;
    return (
      <div key={String(value)} className="luck-result">
        <FootballShot value={value} />
      </div>
    );
  }

  if (gameType === "basketball") {
    if (!has) return <div className={`luck-emoji waiting${active ? " active" : ""}`}>🏀</div>;
    return (
      <div key={String(value)} className="luck-result">
        <BasketballShot value={value} />
      </div>
    );
  }

  if (gameType === "bowling") {
    if (!has) return <div className={`luck-emoji waiting${active ? " active" : ""}`}>🎳</div>;
    return (
      <div key={String(value)} className="luck-result">
        <BowlingRoll value={value} />
      </div>
    );
  }

  if (gameType === "wheel") {
    if (!has) return <div className={`luck-emoji waiting${active ? " active" : ""}`}>🎡</div>;
    return (
      <div key={String(value)} className="luck-result">
        <WheelSpin value={value} />
      </div>
    );
  }

  const info = GAMES[gameType] || GAMES.dice;
  if (!has) {
    return (
      <div className={`luck-emoji waiting${active ? " active" : ""}`}>{info.icon}</div>
    );
  }
  return (
    <div key={String(value)} className="luck-result">
      <span className={`luck-emoji anim-${gameType}`}>{info.icon}</span>
      <span className="luck-value">{gameValueLabel(gameType, value)}</span>
    </div>
  );
}

function RouletteBanner({ room }) {
  if (room.gameType !== "roulette") return null;
  if (!room.roulette) {
    return (
      <div className="roulette-banner waiting">
        <span className="roulette-wheel">🎡</span>
        <span className="muted small">Колесо ждёт ставок игроков…</span>
      </div>
    );
  }
  const color = room.roulette.color;
  const meta = ROULETTE_COLORS[color] || { label: color, icon: "⚪" };
  return (
    <div className={`roulette-banner spin ${color}`}>
      <span className="roulette-ball anim-roulette-ball">{room.roulette.number}</span>
      <span className="roulette-banner-text">
        <strong>{meta.label}</strong>
        <span className="muted small">Выпало число {room.roulette.number}</span>
      </span>
    </div>
  );
}

function LuckStage({ room, me, isMyTurn, actionBusy, act }) {
  const info = GAMES[room.gameType] || GAMES.dice;
  const myResult = hasResult(me);
  const choice = isChoiceGame(room.gameType);
  const options = CHOICE_OPTIONS[room.gameType] || [];
  const prompt = CHOICE_PROMPTS[room.gameType] || "Сделайте выбор:";

  return (
    <section className="card center-card luck-card">
      <RouletteBanner room={room} />
      <div className={`luck-stage${room.players.length > 4 ? " many" : ""}`}>
        {room.players.map((player) => {
          const isMe = player.id === room.yourId;
          const active = room.currentTurn === player.id && room.status === "playing";
          return (
            <div
              key={player.id}
              className={`dice-lane luck-lane game-${room.gameType}${active ? " is-turn" : ""}${isMe ? " is-me" : ""}`}
            >
              <div className="luck-lane-head">
                <span className="player-name">
                  {isMe ? "🫵 " : ""}
                  {player.name}
                </span>
              </div>
              <LuckResult room={room} player={player} active={active} />
              <span className="muted small">{playerStatus(room, player)}</span>
              {!player.isBot && player.balance !== undefined ? (
                <span className="muted small">💳 {fmt(player.balance)}</span>
              ) : null}
            </div>
          );
        })}
      </div>

      {choice ? (
        <div className="luck-controls">
          {myResult ? (
            <p className="muted small">
              Ваш выбор: <strong>{gameValueLabel(room.gameType, me.dice)}</strong>.
              {" "}Ждём остальных игроков…
            </p>
          ) : isMyTurn ? (
            <>
              <p className="muted small">{prompt}</p>
              <div className={`actions-row choice-actions choice-${room.gameType}`}>
                {options.map((option) => {
                  const meta = CHOICE_META[option] || { label: option, icon: "•" };
                  return (
                    <button
                      key={option}
                      type="button"
                      className={`btn choice-btn choice-${option}`}
                      disabled={actionBusy}
                      onClick={() => act("pick", null, { side: option })}
                    >
                      <span className="choice-icon">{meta.icon}</span>
                      {meta.label}
                    </button>
                  );
                })}
              </div>
            </>
          ) : (
            <p className="muted small">Ход: {nameOf(room, room.currentTurn)}</p>
          )}
        </div>
      ) : isMyTurn && !myResult ? (
        <button
          type="button"
          className="btn btn-accent btn-roll"
          disabled={actionBusy}
          onClick={() => act("roll")}
        >
          {actionBusy ? <span className="spinner" /> : ROLL_LABELS[room.gameType] || `🎮 ${info.short}`}
        </button>
      ) : !myResult ? (
        <p className="muted small">Ходит: {nameOf(room, room.currentTurn)}</p>
      ) : (
        <p className="muted small">Ждём остальных игроков…</p>
      )}
    </section>
  );
}

function TicTacToeBoard({ room, me, isMyTurn, actionBusy, act }) {
  const board = room.board || Array(9).fill(null);
  const winning = new Set(room.winningLine || []);
  const xPlayer = room.players.find((p) => p.mark === "X");
  const oPlayer = room.players.find((p) => p.mark === "O");
  const hint = isMyTurn
    ? `Ваш ход — поставьте ${me?.mark === "O" ? "⭕" : "❌"}`
    : `Ход: ${nameOf(room, room.currentTurn)}`;

  return (
    <>
      <section className="card ttt-card">
        <div className="ttt-players">
          <div className={`ttt-player${xPlayer?.id === room.yourId ? " is-me" : ""}${room.currentTurn === xPlayer?.id ? " is-turn" : ""}`}>
            <span className="ttt-mark x">✕</span>
            <span>{xPlayer?.name || "Игрок X"}{xPlayer?.id === room.yourId ? " (вы)" : ""}</span>
          </div>
          <span className="muted small">против</span>
          <div className={`ttt-player${oPlayer?.id === room.yourId ? " is-me" : ""}${room.currentTurn === oPlayer?.id ? " is-turn" : ""}`}>
            <span className="ttt-mark o">◯</span>
            <span>{oPlayer?.name || "Игрок O"}{oPlayer?.id === room.yourId ? " (вы)" : ""}</span>
          </div>
        </div>

        <div className="ttt-board" role="grid" aria-label="Поле крестиков-ноликов">
          {board.map((cell, index) => {
            const isWin = winning.has(index);
            const playable = isMyTurn && !cell && !actionBusy;
            return (
              <button
                key={index}
                type="button"
                role="gridcell"
                className={`ttt-cell${cell ? ` ${cell.toLowerCase()}` : ""}${isWin ? " is-win" : ""}${playable ? " is-playable" : ""}`}
                disabled={!playable}
                onClick={() => act("move", null, { cell: index })}
                aria-label={`Клетка ${index + 1}${cell ? `: ${cell}` : ""}`}
              >
                {cell === "X" ? "✕" : cell === "O" ? "◯" : ""}
              </button>
            );
          })}
        </div>
        <p className="muted small ttt-hint">{hint}</p>
      </section>
    </>
  );
}

function Connect4Board({ room, me, isMyTurn, actionBusy, act }) {
  const board = room.connect4 || Array(42).fill(null);
  const winning = new Set(room.winningLine || []);
  const xPlayer = room.players.find((p) => p.mark === "X");
  const oPlayer = room.players.find((p) => p.mark === "O");
  const hint = isMyTurn
    ? `Ваш ход — бросьте фишку ${me?.mark === "O" ? "🟡" : "🔴"} в столбец`
    : `Ход: ${nameOf(room, room.currentTurn)}`;

  const canDrop = (col) => {
    if (!isMyTurn || actionBusy) return false;
    for (let row = 0; row < 6; row += 1) {
      if (!board[row * 7 + col]) return true;
    }
    return false;
  };

  return (
    <section className="card ttt-card c4-card">
      <div className="ttt-players">
        <div className={`ttt-player${xPlayer?.id === room.yourId ? " is-me" : ""}${room.currentTurn === xPlayer?.id ? " is-turn" : ""}`}>
          <span className="c4-chip-mark x">●</span>
          <span>{xPlayer?.name || "Игрок X"}{xPlayer?.id === room.yourId ? " (вы)" : ""}</span>
        </div>
        <span className="muted small">против</span>
        <div className={`ttt-player${oPlayer?.id === room.yourId ? " is-me" : ""}${room.currentTurn === oPlayer?.id ? " is-turn" : ""}`}>
          <span className="c4-chip-mark o">●</span>
          <span>{oPlayer?.name || "Игрок O"}{oPlayer?.id === room.yourId ? " (вы)" : ""}</span>
        </div>
      </div>

      <div className="c4-board" role="grid" aria-label="Поле четыре в ряд">
        {Array.from({ length: 7 }, (_, col) => (
          <button
            key={`drop-${col}`}
            type="button"
            className="c4-drop"
            disabled={!canDrop(col)}
            onClick={() => act("drop", null, { column: col })}
            aria-label={`Бросить фишку в столбец ${col + 1}`}
          >
            ▼
          </button>
        ))}
        {board.map((cell, index) => {
          const col = index % 7;
          const playable = cell === null && canDrop(col);
          return (
            <button
              key={index}
              type="button"
              role="gridcell"
              className={`c4-cell${cell === "X" ? " x" : cell === "O" ? " o" : ""}${winning.has(index) ? " is-win" : ""}${playable ? " is-playable" : ""}`}
              disabled={!playable}
              onClick={() => act("drop", null, { column: col })}
              aria-label={`Столбец ${col + 1}, строка ${Math.floor(index / 7) + 1}${cell ? `: ${cell}` : ""}`}
            >
              {cell ? <span className="c4-chip" /> : null}
            </button>
          );
        })}
      </div>
      <p className="muted small ttt-hint">{hint}</p>
    </section>
  );
}

function Confetti() {
  const pieces = useMemo(
    () => Array.from({ length: 36 }, (_, index) => ({
      left: `${Math.random() * 100}%`,
      delay: `${Math.random() * 0.7}s`,
      duration: `${1.5 + Math.random() * 1.4}s`,
      color: ["#ff4d2e", "#2947ff", "#c9f53f", "#ffc83d", "#ff8fc7"][index % 5],
      rotate: `${Math.random() * 360}deg`,
    })),
    []
  );
  return (
    <div className="confetti" aria-hidden="true">
      {pieces.map((piece, index) => (
        <span key={index} style={piece} />
      ))}
    </div>
  );
}

function resultDetail(room, player, result) {
  if (room.gameType === "blackjack") return `Очки: ${result.score ?? player.score ?? "—"}`;
  if (room.gameType === "durak") return `Карт осталось: ${result.cardsLeft ?? player.handCount ?? 0}`;
  if (room.gameType === "tictactoe" || room.gameType === "connect4") return `Знак: ${player.mark || "—"}`;
  if (room.gameType === "coin") {
    const pick = result.dice ?? player.dice;
    return `Выбор: ${gameValueLabel("coin", pick)} · Выпало: ${gameValueLabel("coin", room.coinFlip)}`;
  }
  if (room.gameType === "roulette") {
    const pick = result.dice ?? player.dice;
    const spin = room.roulette;
    return `Ставка: ${gameValueLabel("roulette", pick)} · Шарик: ${spin ? `${spin.number} ${ROULETTE_COLORS[spin.color]?.label || spin.color}` : "—"}`;
  }
  if (room.gameType === "rps") {
    const mine = result.dice ?? player.dice;
    const opponent = room.players.find((p) => p.id !== player.id);
    const theirs = opponent ? (room.results?.[opponent.id]?.dice ?? opponent.dice) : null;
    return `${gameValueLabel("rps", mine)} против ${gameValueLabel("rps", theirs)}`;
  }
  const value = result.dice ?? player.dice;
  return `Результат: ${gameValueLabel(room.gameType, value)}`;
}

function statusLine(room) {
  const isMyTurn = room.currentTurn === room.yourId && room.status === "playing";
  if (room.gameType === "blackjack") {
    return isMyTurn
      ? "Ваш ход: возьмите карту или остановитесь"
      : `Ход игрока: ${nameOf(room, room.currentTurn)}`;
  }
  if (room.gameType === "durak") {
    if (!isMyTurn) return `Ход: ${nameOf(room, room.currentTurn)}`;
    return room.attacker === room.yourId
      ? "Ваш ход — атакуйте, подкидывайте карты или скажите «Бито»"
      : room.defender === room.yourId
        ? "Ваш ход — отбивайтесь картой или возьмите карты"
        : "Подкиньте подходящую карту или ждите";
  }
  if (room.gameType === "tictactoe") {
    return isMyTurn ? "Ваш ход — выберите клетку" : `Ход: ${nameOf(room, room.currentTurn)}`;
  }
  if (room.gameType === "connect4") {
    return isMyTurn ? "Ваш ход — выберите столбец" : `Ход: ${nameOf(room, room.currentTurn)}`;
  }
  if (room.gameType === "coin") {
    return isMyTurn ? "Ваш ход: выберите орёл или решку" : `Выбирает: ${nameOf(room, room.currentTurn)}`;
  }
  if (room.gameType === "roulette") {
    return isMyTurn ? "Ваш ход: поставьте на красное или чёрное" : `Ставит: ${nameOf(room, room.currentTurn)}`;
  }
  if (room.gameType === "rps") {
    return isMyTurn ? "Ваш ход: сделайте скрытый выбор" : `Выбирает: ${nameOf(room, room.currentTurn)}`;
  }
  return isMyTurn
    ? `Ваш ход — ${ACTION_LABELS[room.gameType] || "сделайте ход"}`
    : `Ходит: ${nameOf(room, room.currentTurn)}`;
}

function resultTitle(room, won) {
  const winners = room.winner || [];
  const includesMe = winners.includes(room.yourId);
  if (room.gameType === "durak") {
    if (includesMe) return "Вы вышли из игры — победа!";
    const losers = room.players.filter((p) => !winners.includes(p.id));
    return losers.length
      ? `Дурак: ${losers.map((p) => p.name).join(", ")}`
      : "Игра завершена";
  }
  if (!winners.length) return "Ничья";
  if (won) return "Вы победили!";
  if (includesMe) return "Ничья — банк разделён";
  return `Победил: ${winners.map((id) => nameOf(room, id)).join(", ")}`;
}

function DurakBoard({ room, me, isMyTurn, actionBusy, act, notify }) {
  const isAttacker = room.attacker === room.yourId;
  const isDefender = room.defender === room.yourId;
  const isHelper = !isAttacker && !isDefender;
  const table = room.table || [];
  const undefended = table.some((pair) => !pair.defend);
  const undefendedPair = table.find((pair) => !pair.defend);
  const trump = room.trump ? `${room.trump.name}${room.trump.suit}` : "—";
  const trumpRed = room.trump && ["♥", "♦"].includes(room.trump.suit);

  const ranks = new Set();
  for (const pair of table) {
    if (pair.attack) ranks.add(pair.attack.name);
    if (pair.defend) ranks.add(pair.defend.name);
  }

  const sortOrder = { "6": 6, "7": 7, "8": 8, "9": 9, "10": 10, "J": 11, "Q": 12, "K": 13, "A": 14 };
  const hand = useMemo(() => {
    const cards = [...(me?.hand || [])];
    const suitOrder = ["♠", "♣", "♥", "♦"];
    return cards.sort((a, b) => {
      const aTrump = a.suit === room.trump?.suit ? 1 : 0;
      const bTrump = b.suit === room.trump?.suit ? 1 : 0;
      if (aTrump !== bTrump) return aTrump - bTrump;
      const suitDiff = suitOrder.indexOf(a.suit) - suitOrder.indexOf(b.suit);
      if (suitDiff !== 0) return suitDiff;
      return (sortOrder[a.name] || 0) - (sortOrder[b.name] || 0);
    });
  }, [me?.hand, room.trump?.suit]);

  const canHelperToss = isHelper
    && me
    && !me.out
    && table.length > 0
    && table.length < 6
    && ranks.size > 0;
  const helperHasToss = canHelperToss && hand.some((card) => ranks.has(card.name));

  const mode = room.durakMode || "classic";
  const canTransfer = mode === "transfer"
    && isDefender
    && isMyTurn
    && table.length > 0
    && table.length < 6
    && !table.some((pair) => pair.defend);
  const transferCard = (card) => canTransfer && ranks.has(card.name);

  const canPlay = (card) => {
    if (actionBusy) return false;
    if (isAttacker) {
      if (!isMyTurn) return false;
      if (table.length >= 6) return false;
      return ranks.size ? ranks.has(card.name) : true;
    }
    if (isDefender) {
      if (!isMyTurn) return false;
      if (transferCard(card)) return true;
      if (!undefendedPair) return false;
      return cardBeats(card, undefendedPair.attack, room.trump?.suit);
    }
    return canHelperToss && ranks.has(card.name);
  };

  const hint = isDefender
    ? (isMyTurn
      ? (canTransfer
        ? "Побейте карту, переведите кон картой того же достоинства или возьмите"
        : "Побейте карту подходящей картой или возьмите")
      : "Ждём защиту соперника")
    : isAttacker
      ? (isMyTurn
        ? (table.length
          ? "Подкиньте карту того же достоинства или нажмите «Бито»"
          : "Выберите карту для атаки")
        : "Ждём, пока защищающийся отобьётся")
      : (helperHasToss
        ? "Можно подкинуть карту того же достоинства"
        : "Вы наблюдаете за коном");

  const onCard = (cardId) => {
    if (isHelper) {
      if (!canHelperToss) {
        notify("Сейчас подкидывать нечего", "info");
        return;
      }
      act("toss", cardId);
      return;
    }
    if (isAttacker) act("attack", cardId);
    else if (isDefender) {
      const card = hand.find((item) => item.id === cardId);
      act(card && transferCard(card) ? "transfer" : "defend", cardId);
    }
  };

  return (
    <>
      <section className="card durak-table-card">
        <div className="table-meta">
          <span className="meta-chip">
            Режим: <strong>{DURAK_MODES[mode]?.label || "Подкидной"}</strong>
          </span>
          <span className="meta-chip">
            Козырь: <strong className={trumpRed ? "red" : ""}>{trump}</strong>
          </span>
          <span className="meta-chip">
            В колоде: <strong>{room.deckCount ?? 0}</strong>
          </span>
          <span className="meta-chip">
            Атакует: <strong>{nameOf(room, room.attacker)}</strong>
          </span>
          <span className="meta-chip">
            Отбивается: <strong>{nameOf(room, room.defender)}</strong>
          </span>
        </div>

        <div className="durak-board">
          <div className="durak-deck" title="Колода и козырная карта">
            <div className="deck-stack">
              {room.deckCount > 1 ? <Card hidden /> : null}
              {room.trump ? <Card card={room.trump} className="trump-card" /> : <Card hidden />}
            </div>
            <span className="muted small">Колода · {room.deckCount ?? 0}</span>
          </div>

          <div className="table-center">
            {table.length ? (
              table.map((pair, index) => (
                <div className="table-pair" key={`${pair.attack?.id || index}`}>
                  <Card card={pair.attack} />
                  {pair.defend ? (
                    <Card card={pair.defend} />
                  ) : (
                    <div className="playing-card card-slot">·</div>
                  )}
                </div>
              ))
            ) : (
              <span className="muted">
                {isAttacker && isMyTurn ? "Кон пуст — атакуйте!" : "Кон пуст"}
              </span>
            )}
          </div>
        </div>
      </section>

      <section className="card durak-players-card">
        <div className="durak-players">
          {room.players.map((player) => {
            const role = player.out
              ? "Вышел"
              : player.id === room.attacker
                ? "Атакует"
                : player.id === room.defender
                  ? "Отбивается"
                  : "Помогает";
            return (
              <div
                key={player.id}
                className={`durak-player${player.id === room.yourId ? " is-me" : ""}${player.out ? " is-out" : ""}${room.currentTurn === player.id ? " is-turn" : ""}`}
              >
                <div className="durak-player-head">
                  <span className="player-name">
                    {player.id === room.yourId ? "🫵 " : ""}
                    {player.name}
                  </span>
                  <span className={`role-badge role-${player.id === room.attacker ? "attack" : player.id === room.defender ? "defend" : player.out ? "out" : "help"}`}>
                    {role}
                  </span>
                </div>
                <div className="durak-player-cards">
                  <span className="mini-card-back">🂠</span>
                  <strong>{player.handCount ?? 0}</strong>
                  <span className="muted small">карт</span>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      <section className="card durak-hand-card">
        <div className="section-title">
          <h2>🃏 Ваши карты {hand.length ? <span className="muted small">({hand.length})</span> : null}</h2>
          <span className="muted small">{hint}</span>
        </div>
        <div className="cards-row hand-row">
          {hand.map((card) => {
            const playable = canPlay(card);
            return (
              <button
                key={card.id}
                type="button"
                className={`card-button${playable ? " is-playable" : ""}`}
                onClick={() => onCard(card.id)}
                disabled={!playable}
                aria-label={`${card.name}${card.suit}`}
              >
                <Card card={card} />
              </button>
            );
          })}
          {!hand.length ? <span className="muted small">Карт нет — вы вышли из игры 🎉</span> : null}
        </div>

        <div className="actions-row">
          {isMyTurn && isAttacker && table.length && !undefended ? (
            <button type="button" className="btn btn-primary" disabled={actionBusy} onClick={() => act("pass")}>
              ✅ Бито
            </button>
          ) : null}
          {isMyTurn && isDefender ? (
            <button type="button" className="btn btn-secondary" disabled={actionBusy} onClick={() => act("take")}>
              🫳 Взять карты
            </button>
          ) : null}
        </div>
      </section>
    </>
  );
}

export default function GamePage() {
  const { token, user, notify, refresh } = useApp();
  const navigate = useNavigate();
  const { code } = useParams();
  const [params] = useSearchParams();
  const roomIdParam = (code || params.get("room") || "").trim().toUpperCase();
  const guest = useMemo(() => guestIdentity(), []);
  const name = useMemo(
    () => params.get("name") || (user ? playerName(user) : guest.name),
    [params, user, guest.name]
  );

  const [room, setRoom] = useState(null);
  const [balance, setBalance] = useState(user?.balance ?? 0);
  const [fatal, setFatal] = useState("");
  const [actionBusy, setActionBusy] = useState(false);
  const [lobbyBusy, setLobbyBusy] = useState(false);
  const myIdRef = useRef(null);

  useEffect(() => {
    if (user) setBalance(user.balance);
  }, [user]);

  // Любое обновление комнаты снимает блокировку кнопок — иначе после
  // первого хода кнопки оставались неактивными до перезагрузки.
  useEffect(() => {
    setActionBusy(false);
    setLobbyBusy(false);
  }, [room]);

  useEffect(() => {
    if (!roomIdParam) {
      setFatal("Комната не выбрана");
      return undefined;
    }
    setFatal("");
    setRoom(null);
    const socket = getSocket();
    let alive = true;
    let hasJoined = false;

    const join = () => {
      if (!alive) return;
      socket.emit("join", {
        sessionToken: token || undefined,
        userId: guest.id,
        userName: name,
        roomId: roomIdParam,
      });
    };

    const onRoom = (state) => {
      if (!alive) return;
      myIdRef.current = state.yourId;
      setRoom(state);
      const me = state.players?.find((player) => player.id === state.yourId);
      if (me && Number.isFinite(me.balance)) setBalance(me.balance);
    };

    const onBalance = (data) => {
      if (Number.isFinite(data?.balance)) setBalance(data.balance);
    };

    const onJoined = () => {
      if (!alive) return;
      hasJoined = true;
      refresh();
    };

    const onError = (data) => {
      if (!alive) return;
      const message = data?.message || "Ошибка";
      notify(message, "error");
      setActionBusy(false);
      setLobbyBusy(false);
      if (!hasJoined && /не найдена|началась|переполнена/i.test(message)) {
        setFatal(message);
      }
    };

    const onStarted = ({ gameType }) => {
      const info = GAMES[gameType] || GAMES.blackjack;
      notify(`Игра началась: ${info.title}`, "success");
    };

    const onFinished = ({ winner }) => {
      if (Array.isArray(winner) && winner.includes(myIdRef.current)) {
        notify("🏆 Вы победили!", "success");
      }
      refresh();
    };

    const onDisconnect = () => notify("Соединение потеряно. Переподключаемся…", "error");
    const onReconnect = () => {
      notify("Соединение восстановлено", "success");
    };

    socket.on("roomUpdated", onRoom);
    socket.on("balance", onBalance);
    socket.on("joined", onJoined);
    socket.on("error", onError);
    socket.on("gameStarted", onStarted);
    socket.on("gameFinished", onFinished);
    socket.on("disconnect", onDisconnect);
    socket.io.on("reconnect", onReconnect);

    socket.on("connect", join);
    if (socket.connected) join();

    return () => {
      alive = false;
      // Уходим из комнаты при переходе на другую страницу, иначе она
      // останется висеть в списке активных, пока не сработает таймаут.
      socket.emit("leaveRoom");
      socket.off("roomUpdated", onRoom);
      socket.off("balance", onBalance);
      socket.off("joined", onJoined);
      socket.off("error", onError);
      socket.off("gameStarted", onStarted);
      socket.off("gameFinished", onFinished);
      socket.off("disconnect", onDisconnect);
      socket.io.off("reconnect", onReconnect);
      socket.off("connect", join);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [roomIdParam, token, name, guest.id]);

  const act = (action, cardId, extra) => {
    if (actionBusy) return;
    setActionBusy(true);
    const payload = { action };
    if (cardId) payload.cardId = cardId;
    if (extra) Object.assign(payload, extra);
    getSocket().emit("playerAction", payload);
  };

  const lobbyAction = (event) => {
    if (lobbyBusy) return;
    setLobbyBusy(true);
    getSocket().emit(event);
    window.setTimeout(() => setLobbyBusy(false), 2200);
  };

  const leave = () => {
    getSocket().emit("leaveRoom");
    navigate("/");
  };

  const inviteUrl = (id) => `${window.location.origin}/join/${encodeURIComponent(id || roomIdParam)}`;

  const copyLink = async () => {
    const link = inviteUrl(room?.id);
    try {
      await navigator.clipboard.writeText(link);
      notify("Ссылка на комнату скопирована 📋", "success");
      return true;
    } catch {
      notify(`Код комнаты: ${room?.id || roomIdParam}`, "info");
      return false;
    }
  };

  const shareLink = async () => {
    const id = room?.id || roomIdParam;
    const link = inviteUrl(id);
    const info = GAMES[room?.gameType] || GAMES.blackjack;
    const text = `Играем в «${info.title}»! Комната ${id} — присоединяйся:`;
    if (navigator.share) {
      try {
        await navigator.share({ title: `CasinoGame · комната ${id}`, text, url: link });
        return;
      } catch (err) {
        if (err?.name === "AbortError") return;
      }
    }
    await copyLink();
  };

  if (fatal) {
    return (
      <div className="card center-card join-error-card">
        <span className="hero-emoji join-error-emoji">🚪</span>
        <h2>Не удалось войти в комнату</h2>
        {roomIdParam ? (
          <p className="muted small">
            Комната <code className="mono">{roomIdParam}</code> недоступна
          </p>
        ) : null}
        <p className="muted">{fatal}</p>
        <div className="actions-row">
          <button type="button" className="btn btn-primary" onClick={() => navigate(0)}>
            🔄 Попробовать снова
          </button>
          <Link to="/" className="btn btn-ghost">
            🏠 На главную
          </Link>
        </div>
        <p className="muted small">
          Возможно, ссылка устарела — попросите друга создать новую комнату или откройте
          активные комнаты на главной.
        </p>
      </div>
    );
  }

  if (!room) {
    return (
      <div className="card center-card join-loading-card">
        <span className="spinner big" />
        <h2>Входим в комнату…</h2>
        {roomIdParam ? (
          <p className="join-loading-code">
            Код комнаты: <code className="mono">{roomIdParam}</code>
          </p>
        ) : null}
        <p className="muted small">Подключаемся к столу, это займёт пару секунд</p>
      </div>
    );
  }

  const info = GAMES[room.gameType] || GAMES.blackjack;
  const me = room.players.find((player) => player.id === room.yourId);
  const isCreator = room.creatorId === room.yourId;
  const isMyTurn = room.currentTurn === room.yourId && room.status === "playing";
  const luck = isLuckGame(room.gameType);
  const won = room.status === "finished"
    && room.winner?.includes(room.yourId)
    && room.results?.[room.yourId]?.outcome === "win";
  const botsCount = room.players.filter((p) => p.isBot).length;

  return (
    <div className="game-screen">
      {won ? <Confetti /> : null}
      <div className="game-topbar card">
        <button type="button" className="icon-btn" onClick={leave} title="Выйти из комнаты">
          ←
        </button>
        <div className="game-title">
          <strong>
            {info.icon} {info.title}
          </strong>
          <span className="muted small">
            Комната {room.id} · {playersLabel(info)}
          </span>
        </div>
        <div className="game-pills">
          <span className="chip">{room.status === "playing" ? "🔵" : room.status === "finished" ? "🏁" : "⏳"} {STATUS[room.status] || room.status}</span>
          <span className="chip">💰 {fmt(room.bet)}</span>
          <span className="chip">💳 {fmt(balance)}</span>
        </div>
        <button type="button" className="btn btn-ghost btn-small" onClick={leave}>
          Выйти
        </button>
      </div>

      {room.status === "waiting" ? (
        <section className="card center-card lobby-card">
          <span className={`hero-emoji game-hero-${room.gameType}`}>{info.icon}</span>
          <h2>Ожидание игроков</h2>
          <p className="muted small">{info.desc}</p>
          <div className="lobby-meta">
            <span className="chip">💰 Ставка {fmt(room.bet)}</span>
            <span className="chip">👥 {room.players.length}/{room.maxPlayers}</span>
            <span className="chip">🃏 {playersLabel(info)}</span>
          </div>

          <div className="invite-box">
            <div className="invite-head">
              <span className="invite-label">Код комнаты</span>
              <button
                type="button"
                className="room-code room-code-btn"
                onClick={copyLink}
                title="Скопировать код"
              >
                {room.id}
              </button>
            </div>
            <div className="invite-link-row">
              <input
                className="input invite-link-input"
                readOnly
                value={inviteUrl(room.id)}
                onFocus={(event) => event.target.select()}
                aria-label="Ссылка-приглашение"
              />
              <button type="button" className="btn btn-primary btn-small" onClick={copyLink}>
                📋 Копировать
              </button>
            </div>
            <div className="invite-actions">
              <button type="button" className="btn btn-secondary btn-small" onClick={shareLink}>
                📤 Поделиться
              </button>
              <a
                className="btn btn-ghost btn-small"
                href={`https://t.me/share/url?url=${encodeURIComponent(inviteUrl(room.id))}&text=${encodeURIComponent(`Играем в «${info.title}»! Присоединяйся к комнате ${room.id}:`)}`}
                target="_blank"
                rel="noreferrer"
              >
                ✈️ Telegram
              </a>
              <a
                className="btn btn-ghost btn-small"
                href={`https://wa.me/?text=${encodeURIComponent(`Играем в «${info.title}»! Присоединяйся: ${inviteUrl(room.id)}`)}`}
                target="_blank"
                rel="noreferrer"
              >
                💬 WhatsApp
              </a>
            </div>
            <p className="muted small invite-hint">
              Друг откроет ссылку — и сразу попадёт в эту комнату. Или пусть введёт код{" "}
              <code className="mono">{room.id}</code> на главной.
            </p>
          </div>

          <div className="lobby-slots">
            {Array.from({ length: room.maxPlayers }, (_, index) => {
              const player = room.players[index];
              if (!player) {
                return (
                  <div key={`slot-${index}`} className="lobby-slot empty">
                    <span className="slot-avatar">＋</span>
                    <span className="muted small">Свободно</span>
                  </div>
                );
              }
              const isMe = player.id === room.yourId;
              return (
                <div key={player.id} className={`lobby-slot${isMe ? " is-me" : ""}${player.connected === false ? " offline" : ""}`}>
                  <span className="slot-avatar">{player.isBot ? "🤖" : "🎮"}</span>
                  <span className="slot-name">{player.name}</span>
                  <span className="muted small">
                    {player.isBot ? "Бот" : isMe ? "Вы" : "Игрок"}
                    {player.id === room.creatorId ? " · 👑" : ""}
                    {player.connected === false ? " · offline" : ""}
                  </span>
                </div>
              );
            })}
          </div>

          <p className="muted small">
            {!isCreator
              ? "Ждём, пока создатель начнёт игру."
              : room.players.length >= room.maxPlayers
                ? "Комната заполнена — можно начинать!"
                : room.players.length < 2
                  ? "Нужно минимум 2 игрока: позовите друга по коду/ссылке или добавьте бота."
                  : `Можно начинать или пригласить ещё игроков (${room.players.length}/${room.maxPlayers}).`}
          </p>

          <details className="rules-box">
            <summary>Правила игры</summary>
            <p className="muted small">{info.rules}</p>
          </details>

          <div className="actions-row">
            {isCreator ? (
              <>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={room.players.length < 2 || lobbyBusy}
                  onClick={() => lobbyAction("startGame")}
                >
                  {lobbyBusy ? <span className="spinner" /> : "▶ Начать игру"}
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={room.players.length >= room.maxPlayers || lobbyBusy}
                  onClick={() => lobbyAction("addBot")}
                >
                  🤖 Добавить бота
                </button>
                {botsCount > 0 ? (
                  <button
                    type="button"
                    className="btn btn-ghost"
                    disabled={lobbyBusy}
                    onClick={() => lobbyAction("removeBot")}
                  >
                    ➖ Убрать бота
                  </button>
                ) : null}
              </>
            ) : null}
            <button type="button" className="btn btn-ghost" onClick={copyLink}>
              📋 Скопировать ссылку
            </button>
          </div>
        </section>
      ) : null}

      {room.status === "playing" ? (
        <>
          <section className={`card status-card${isMyTurn ? " is-my-turn" : ""}`}>
            <strong>{statusLine(room)}</strong>
            {room.gameType === "blackjack" && me ? (
              <span className="muted"> · Ваши очки: {me.score ?? "—"}</span>
            ) : null}
            {room.gameType === "dice" && hasResult(me) && me ? (
              <span className="muted"> · Вы выбросили {me.dice}</span>
            ) : null}
            {room.gameType === "coin" && me && hasResult(me) ? (
              <span className="muted"> · Ваш выбор: {gameValueLabel("coin", me.dice)}</span>
            ) : null}
            {room.gameType === "roulette" && me && hasResult(me) ? (
              <span className="muted"> · Ваша ставка: {gameValueLabel("roulette", me.dice)}</span>
            ) : null}
            {room.gameType === "rps" && me && hasResult(me) ? (
              <span className="muted"> · Выбор сделан, ждём соперника</span>
            ) : null}
          </section>

          {room.gameType === "blackjack" ? <PlayersGrid room={room} /> : null}

          {room.gameType === "blackjack" && isMyTurn ? (
            <div className="actions-row sticky-actions">
              <button type="button" className="btn btn-primary" disabled={actionBusy} onClick={() => act("hit")}>
                🃏 Взять карту
              </button>
              <button type="button" className="btn btn-secondary" disabled={actionBusy} onClick={() => act("stand")}>
                ✋ Хватит
              </button>
            </div>
          ) : null}

          {luck ? (
            <LuckStage
              room={room}
              me={me}
              isMyTurn={isMyTurn}
              actionBusy={actionBusy}
              act={act}
            />
          ) : null}

          {room.gameType === "tictactoe" ? (
            <TicTacToeBoard
              room={room}
              me={me}
              isMyTurn={isMyTurn}
              actionBusy={actionBusy}
              act={act}
            />
          ) : null}

          {room.gameType === "connect4" ? (
            <Connect4Board
              room={room}
              me={me}
              isMyTurn={isMyTurn}
              actionBusy={actionBusy}
              act={act}
            />
          ) : null}

          {room.gameType === "durak" ? (
            <DurakBoard
              room={room}
              me={me}
              isMyTurn={isMyTurn}
              actionBusy={actionBusy}
              act={act}
              notify={notify}
            />
          ) : null}
        </>
      ) : null}

      {room.status === "finished" ? (
        <section className="card center-card result-card">
          <span className={`hero-emoji result-emoji${won ? " win-bounce" : ""}`}>
            {won || room.winner?.includes(room.yourId) ? "🏆" : "💔"}
          </span>
          <h2 className={won ? "gradient-text" : ""}>{resultTitle(room, won)}</h2>
          {room.gameType === "coin" && room.coinFlip ? (
            <p className="muted small coin-flip-line">
              Монетка: <strong>{gameValueLabel("coin", room.coinFlip)}</strong>
            </p>
          ) : null}
          {room.gameType === "roulette" && room.roulette ? (
            <p className="muted small coin-flip-line">
              Шарик: <strong>{room.roulette.number} · {ROULETTE_COLORS[room.roulette.color]?.label || room.roulette.color}</strong>
            </p>
          ) : null}

          <div className="results-list">
            {room.players.map((player, index) => {
              const result = room.results?.[player.id] || {};
              const outcome = result.outcome || "tie";
              const amount = Number(result.amount || 0);
              return (
                <div
                  key={player.id}
                  className={`result-row ${outcome}`}
                  style={{ animationDelay: `${index * 0.07}s` }}
                >
                  <span>
                    {player.name}
                    {player.id === room.yourId ? " (вы)" : ""}
                  </span>
                  <span className="muted">{resultDetail(room, player, result)}</span>
                  <strong className={amount > 0 ? "green" : amount < 0 ? "red" : ""}>
                    {OUTCOME[outcome] || "Возврат"}
                    {outcome === "bot" ? "" : ` ${amount > 0 ? "+" : ""}${fmt(amount)}`}
                  </strong>
                </div>
              );
            })}
          </div>

          <div className="actions-row">
            {isCreator ? (
              <button
                type="button"
                className="btn btn-primary"
                disabled={lobbyBusy}
                onClick={() => lobbyAction("rematch")}
              >
                {lobbyBusy ? <span className="spinner" /> : "🔄 Играть ещё"}
              </button>
            ) : (
              <span className="muted small">Создатель может запустить новую партию</span>
            )}
            <Link to="/" className="btn btn-ghost">
              🏠 На главную
            </Link>
          </div>
        </section>
      ) : null}
    </div>
  );
}

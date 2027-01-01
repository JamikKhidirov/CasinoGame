export const GAMES = {
  blackjack: {
    icon: "🃏",
    title: "Блэкджек 21",
    short: "Блэкджек",
    desc: "Наберите 21 очко или ближе всех к нему — и не переберите.",
    rules: "Карты 2–10 по номиналу, валют/дама/король — 10, туз — 11 или 1. Если перебор — вы выбываете.",
    maxPlayers: 4,
  },
  durak: {
    icon: "♠️",
    title: "Дурак",
    short: "Дурак",
    desc: "Атакуйте, отбивайтесь и подкидывайте карты. Проиграл тот, кто остался с картами.",
    rules: "Козырь бьёт любую масть, старшая карта той же масти бьёт младшую. В кону до 6 пар карт.",
    maxPlayers: 4,
  },
  dice: {
    icon: "🎲",
    title: "Кости",
    short: "Кости",
    desc: "Бросьте кубик — у кого больше, тот забирает банк.",
    rules: "Значения от 1 до 6. При равенстве банк делится между победителями.",
    maxPlayers: 4,
    kind: "luck",
    min: 1,
    max: 6,
  },
  dart: {
    icon: "🎯",
    title: "Дротики",
    short: "Дротики",
    desc: "Точный бросок в мишень: 5 — в яблочко, 0 — мимо.",
    rules: "Значения от 0 до 5. Больше — лучше.",
    maxPlayers: 4,
    kind: "luck",
    min: 0,
    max: 5,
  },
  football: {
    icon: "⚽",
    title: "Футбол",
    short: "Футбол",
    desc: "Забейте больше голов сопернику.",
    rules: "Значения от 1 до 5. 3–5 голов — уверенная победа.",
    maxPlayers: 4,
    kind: "luck",
    min: 1,
    max: 5,
  },
  basketball: {
    icon: "🏀",
    title: "Баскетбол",
    short: "Баскетбол",
    desc: "Больше попаданий — больше очков.",
    rules: "Значения от 1 до 5. Больше — лучше.",
    maxPlayers: 4,
    kind: "luck",
    min: 1,
    max: 5,
  },
  bowling: {
    icon: "🎳",
    title: "Боулинг",
    short: "Боулинг",
    desc: "Сбейте как можно больше кеглей одним броском.",
    rules: "Значения от 1 до 6. Больше — лучше.",
    maxPlayers: 4,
    kind: "luck",
    min: 1,
    max: 6,
  },
  slot: {
    icon: "🎰",
    title: "Слот",
    short: "Слот",
    desc: "Крутите барабаны — соберите лучшую комбинацию.",
    rules: "Значения от 0 до 63. Больше — лучше.",
    maxPlayers: 4,
    kind: "luck",
    min: 0,
    max: 63,
  },
  coin: {
    icon: "🪙",
    title: "Монетка",
    short: "Монетка",
    desc: "Выберите орёл или решку — угадайте результат подброса.",
    rules: "После выбора всех игроков монетка подбрасывается. Угадавшие забирают банк.",
    maxPlayers: 4,
    kind: "coin",
  },
};

export const COIN_SIDES = {
  heads: { label: "Орёл", icon: "🦅" },
  tails: { label: "Решка", icon: "🪙" },
};

export function isLuckGame(gameType) {
  return Boolean(GAMES[gameType]?.kind);
}

export function hasResult(player) {
  return Boolean(player) && player.dice !== null && player.dice !== undefined;
}

export function gameValueLabel(gameType, value) {
  if (value === null || value === undefined || value === "") return "—";
  if (gameType === "coin") return COIN_SIDES[value]?.label || String(value);
  if (gameType === "football" || gameType === "basketball") {
    return `${value} ${Number(value) === 1 ? "мяч" : "мяча"}`;
  }
  if (gameType === "bowling") return `${value} кегл.`;
  return String(value);
}

export const OUTCOME = {
  win: "Победа",
  lose: "Проигрыш",
  tie: "Ничья",
  bot: "Бот",
};

export const STATUS = {
  waiting: "Ожидание",
  playing: "Игра идёт",
  finished: "Завершена",
};

export const DEPOSIT_STATUS = {
  pending: "На проверке",
  approved: "Зачислено",
  rejected: "Отклонено",
};

export const TX_TYPE = {
  bet: "Ставка",
  win: "Выигрыш",
  deposit: "Пополнение",
  withdraw: "Вывод",
  refund: "Возврат",
  admin: "Админ",
  transfer: "Перевод",
  promo: "Промокод",
  daily: "Бонус",
};

export function fmt(value) {
  const number = Number(value ?? 0);
  if (!Number.isFinite(number)) return "0";
  return Math.round(number).toLocaleString("ru-RU");
}

export function fmtSigned(value) {
  const number = Number(value ?? 0);
  return `${number > 0 ? "+" : ""}${fmt(number)}`;
}

export function fmtDate(ts) {
  if (!ts) return "—";
  return new Date(ts * 1000).toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function playerName(user) {
  if (!user) return "Игрок";
  return user.first_name || user.username || `Игрок_${user.id}`;
}

/** Гостевой ID для игры без Telegram: отрицательный, чтобы не пересечься с Telegram ID. */
export function guestIdentity() {
  let id = "";
  try { id = localStorage.getItem("casino_player_id") || ""; } catch { /* ignore */ }
  if (!/^-?\d+$/.test(id) || Number(id) > 0) {
    id = String(-Math.floor(100000000 + Math.random() * 899999999));
    try { localStorage.setItem("casino_player_id", id); } catch { /* ignore */ }
  }
  let name = "";
  try { name = localStorage.getItem("casino_player_name") || ""; } catch { /* ignore */ }
  if (!name) {
    name = `Игрок_${Math.floor(Math.random() * 1000)}`;
    try { localStorage.setItem("casino_player_name", name); } catch { /* ignore */ }
  }
  return { id, name };
}

export function saveGuestName(name) {
  try { localStorage.setItem("casino_player_name", name); } catch { /* ignore */ }
}

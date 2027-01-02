export const GAME_CATEGORIES = [
  { key: "all", label: "Все игры", icon: "🎮" },
  { key: "cards", label: "Карточные", icon: "🃏" },
  { key: "board", label: "Логические", icon: "🧠" },
  { key: "sport", label: "Спорт", icon: "⚽" },
  { key: "luck", label: "Удача", icon: "🍀" },
];

export const GAMES = {
  blackjack: {
    icon: "🃏",
    title: "Блэкджек 21",
    short: "Блэкджек",
    desc: "Наберите 21 очко или ближе всех к нему — и не переберите.",
    rules: "Карты 2–10 по номиналу, валет/дама/король — 10, туз — 11 или 1. Перебор — вы выбываете. Побеждает тот, кто ближе всех к 21.",
    maxPlayers: 4,
    category: "cards",
  },
  durak: {
    icon: "♠️",
    title: "Дурак",
    short: "Дурак",
    desc: "Атакуйте, отбивайтесь и подкидывайте карты. Проиграл тот, кто остался с картами.",
    rules: "Козырь бьёт любую масть, старшая карта той же масти бьёт младшую. В кону до 6 пар карт. Подкидывать карты того же достоинства могут все, кроме защищающегося. Режимы: подкидной, переводной (защищающийся может перевести неотбитые карты картой того же достоинства) и без козырей. Играют 2–4 человека.",
    maxPlayers: 4,
    category: "cards",
  },
  tictactoe: {
    icon: "⭕",
    title: "Крестики-нолики",
    short: "Крестики-нолики",
    desc: "Классическая партия на поле 3×3 для двух игроков.",
    rules: "Первый игрок ставит ❌, второй — ⭕. Соберите три своих знака в ряд по горизонтали, вертикали или диагонали.",
    maxPlayers: 2,
    category: "board",
  },
  rps: {
    icon: "✊",
    title: "Камень-ножницы-бумага",
    short: "Камень-ножницы-бумага",
    desc: "Сделайте скрытый выбор — победит сильнейший.",
    rules: "Камень бьёт ножницы, ножницы режут бумагу, бумага накрывает камень. При одинаковом выборе — ничья и возврат ставок.",
    maxPlayers: 2,
    category: "board",
    kind: "choice",
  },
  dice: {
    icon: "🎲",
    title: "Кости",
    short: "Кости",
    desc: "Бросьте кубик — у кого больше, тот забирает банк.",
    rules: "Значения от 1 до 6. При равенстве банк делится между победителями.",
    maxPlayers: 6,
    category: "luck",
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
    maxPlayers: 6,
    category: "sport",
    kind: "luck",
    min: 0,
    max: 5,
  },
  football: {
    icon: "⚽",
    title: "Футбол",
    short: "Футбол",
    desc: "Ударьте по воротам: больше 3 — гол, иначе мимо.",
    rules: "Выпадает 1–5. 4 или 5 — гол, 1–3 — мимо. Побеждает тот, кто забил гол, а если оба забили или оба промахнулись — ничья.",
    maxPlayers: 6,
    category: "sport",
    kind: "luck",
    min: 1,
    max: 5,
  },
  basketball: {
    icon: "🏀",
    title: "Баскетбол",
    short: "Баскетбол",
    desc: "Бросок в кольцо: больше 3 — попадание, иначе мимо.",
    rules: "Выпадает 1–5. 4 или 5 — гол (попадание), 1–3 — мимо. Побеждает тот, кто забил, а если оба забили или оба промахнулись — ничья.",
    maxPlayers: 4,
    category: "sport",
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
    maxPlayers: 6,
    category: "sport",
    kind: "luck",
    min: 1,
    max: 6,
  },
  slot: {
    icon: "🎰",
    title: "Слот",
    short: "Слот",
    desc: "Крутите барабаны — соберите лучшую комбинацию.",
    rules: "Три барабана, значения от 0 до 63. Больше — лучше.",
    maxPlayers: 6,
    category: "luck",
    kind: "luck",
    min: 0,
    max: 63,
  },
  coin: {
    icon: "🪙",
    title: "Монетка",
    short: "Монетка",
    desc: "Выберите орёл или решку — угадайте результат подброса.",
    rules: "После выбора всех игроков монетка подбрасывается. Угадавшие забирают банк. Если не угадал никто — ставки возвращаются.",
    maxPlayers: 6,
    category: "luck",
    kind: "coin",
  },
  roulette: {
    icon: "🎡",
    title: "Рулетка",
    short: "Рулетка",
    desc: "Угадайте цвет шарика: красное или чёрное.",
    rules: "Колесо от 0 до 36. Красное или чёрное — угадавшие делят банк. Зеро или если никто не угадал — ставки возвращаются.",
    maxPlayers: 6,
    category: "luck",
    kind: "choice",
  },
  wheel: {
    icon: "🎡",
    title: "Колесо фортуны",
    short: "Колесо",
    desc: "Крутите колесо — у кого сектор больше, тот забирает банк.",
    rules: "Колесо из 12 секторов (0–11). У кого выпадет больше — тот побеждает. При равенстве — ничья и возврат ставок.",
    maxPlayers: 6,
    category: "luck",
    kind: "luck",
    min: 0,
    max: 11,
  },
  connect4: {
    icon: "🔴",
    title: "Четыре в ряд",
    short: "Четыре в ряд",
    desc: "Бросайте фишки в столбцы и соберите четыре в ряд.",
    rules: "Игроки по очереди бросают фишку в один из 7 столбцов. Побеждает тот, кто первым соберёт 4 своих фишки по горизонтали, вертикали или диагонали. Если поле заполнилось — ничья.",
    maxPlayers: 2,
    category: "board",
  },
};

export const DURAK_MODES = {
  classic: { label: "Подкидной", desc: "Классический дурак с подкидыванием карт." },
  transfer: { label: "Переводной", desc: "Защищающийся может перевести неотбитые карты картой того же достоинства." },
  no_trump: { label: "Без козырей", desc: "Козырей нет — бьёт только старшая карта той же масти." },
};

export const COIN_SIDES = {
  heads: { label: "Орёл", icon: "🦅" },
  tails: { label: "Решка", icon: "🪙" },
};

export const ROULETTE_COLORS = {
  red: { label: "Красное", icon: "🔴" },
  black: { label: "Чёрное", icon: "⚫" },
  green: { label: "Зеро", icon: "🟢" },
};

export const RPS_CHOICES = {
  rock: { label: "Камень", icon: "✊" },
  paper: { label: "Бумага", icon: "✋" },
  scissors: { label: "Ножницы", icon: "✌️" },
};

export function isLuckGame(gameType) {
  return Boolean(GAMES[gameType]?.kind);
}

export function isChoiceGame(gameType) {
  return ["coin", "roulette", "rps"].includes(gameType);
}

export function playersLabel(game) {
  const max = game?.maxPlayers || 4;
  return max <= 2 ? "2 игрока" : `2–${max} игроков`;
}

export function hasResult(player) {
  return Boolean(player) && player.dice !== null && player.dice !== undefined;
}

export function gameValueLabel(gameType, value) {
  if (value === null || value === undefined || value === "") return "—";
  if (gameType === "coin") return COIN_SIDES[value]?.label || String(value);
  if (gameType === "roulette") return ROULETTE_COLORS[value]?.label || String(value);
  if (gameType === "rps") return RPS_CHOICES[value]?.label || String(value);
  if (gameType === "football" || gameType === "basketball") {
    return Number(value) > 3 ? `Гол (${value})` : `Мимо (${value})`;
  }
  if (gameType === "bowling") return `${value} кегл.`;
  if (gameType === "wheel") return `Сектор ${value}`;
  return String(value);
}

export function gameValueIcon(gameType, value) {
  if (value === null || value === undefined) return GAMES[gameType]?.icon || "🎮";
  if (gameType === "coin") return COIN_SIDES[value]?.icon || "🪙";
  if (gameType === "roulette") return ROULETTE_COLORS[value]?.icon || "⚪";
  if (gameType === "rps") return RPS_CHOICES[value]?.icon || "✊";
  return GAMES[gameType]?.icon || "🎮";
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
  hold: "Заморозка",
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

/** Достаёт код комнаты из ссылки-приглашения или введённого текста.
 *  Понимает: "A1B2C3", "/join/A1B2C3", "/game?room=A1B2C3", полный URL. */
export function parseRoomCode(raw) {
  const value = String(raw || "").trim();
  if (!value) return "";
  const fromJoin = value.match(/\/join\/([A-Za-z0-9_-]+)/i);
  if (fromJoin) return fromJoin[1].toUpperCase();
  const fromQuery = value.match(/[?&]room=([A-Za-z0-9_-]+)/i);
  if (fromQuery) return fromQuery[1].toUpperCase();
  const plain = value.match(/^[A-Za-z0-9_-]{4,12}$/);
  if (plain) return value.toUpperCase();
  // На случай ссылки с кодом в конце пути
  const tail = value.split("?")[0].split("/").filter(Boolean).pop() || "";
  if (/^[A-Za-z0-9_-]{4,12}$/.test(tail)) return tail.toUpperCase();
  return value.replace(/[^A-Za-z0-9_-]/g, "").toUpperCase().slice(0, 12);
}


/**
 * 🧪 E2E-тест веб-казино: настоящий сервер + настоящий socket.io-client.
 *
 * Поднимает casino/server.js на свободном порту с временной SQLite,
 * подключает двух игроков и полностью проигрывает партии:
 *   • Кости    — оба бросают кубик, проверяются результаты и выплаты
 *   • Блэкджек — ходы hit/stand до завершения
 *   • Дурак    — атака/защита/бито до завершения
 *
 * Запуск:  node tests/web_e2e.js
 */
const { spawn } = require("child_process");
const path = require("path");
const fs = require("fs");
const os = require("os");
const { io } = require(path.join(__dirname, "..", "casino", "node_modules", "socket.io-client"));

const ROOT = path.resolve(__dirname, "..");
const PORT = 4123 + Math.floor(Math.random() * 300);
const BASE = `http://127.0.0.1:${PORT}`;
const TMP_DB = path.join(os.tmpdir(), `casino_e2e_${Date.now()}.db`);

let passed = 0;
let failed = 0;
function ok(name) {
  passed += 1;
  console.log(`  OK  ${name}`);
}
function fail(name, extra) {
  failed += 1;
  console.log(`  FAIL  ${name}${extra ? " :: " + extra : ""}`);
}
function check(cond, name, extra) {
  if (cond) ok(name);
  else fail(name, extra);
}

function once(socket, event, timeoutMs = 8000) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      socket.off(event, handler);
      reject(new Error(`timeout waiting for "${event}"`));
    }, timeoutMs);
    function handler(payload) {
      clearTimeout(timer);
      socket.off(event, handler);
      resolve(payload);
    }
    socket.on(event, handler);
  });
}

function waitForState(client, predicate, timeoutMs = 8000) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      client.socket.off("roomUpdated", handler);
      reject(new Error("timeout waiting for room state"));
    }, timeoutMs);
    function handler(state) {
      if (!predicate(state)) return;
      clearTimeout(timer);
      client.socket.off("roomUpdated", handler);
      resolve(state);
    }
    client.socket.on("roomUpdated", handler);
  });
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function startServer() {
  const node = process.execPath;
  const child = spawn(node, [path.join(ROOT, "casino", "server.js")], {
    cwd: ROOT,
    env: {
      ...process.env,
      PORT: String(PORT),
      DB_PATH: TMP_DB,
      ADMIN_PASSWORD: "e2e-pass",
      MOVE_TIMEOUT: "15",
      APP_MODE: "business",
      WITHDRAW_MIN: "1000",
    },
    stdio: ["ignore", "pipe", "pipe"],
  });
  child.stdout.on("data", () => {});
  child.stderr.on("data", (buf) => {
    const text = String(buf);
    if (!/ExperimentalWarning/.test(text)) process.stdout.write(`[server] ${text}`);
  });

  const deadline = Date.now() + 15000;
  while (Date.now() < deadline) {
    try {
      const res = await fetch(`${BASE}/health`);
      if (res.ok) return child;
    } catch (_) { /* сервер ещё стартует */ }
    await sleep(200);
  }
  throw new Error("server did not start");
}

function connectClient(userId, name) {
  const socket = io(BASE, { transports: ["websocket"], reconnection: false, forceNew: true });
  // Сервер приводит ID к числу, поэтому и в тестах храним его числом.
  const client = { socket, userId: Number(userId), name, state: null, errors: [] };
  socket.on("roomUpdated", (state) => { client.state = state; });
  socket.on("error", (data) => { client.errors.push(data && data.message); });
  socket.on("gameFinished", (payload) => { client.finished = payload; });
  return client;
}

function act(client, action, cardId) {
  client.socket.emit("playerAction", cardId ? { action, cardId } : { action });
}

async function createRoomMulti(clients, gameType, bet = 100, maxPlayers = 2, options = {}) {
  const [host, ...others] = clients;
  for (const client of clients) client.state = null;

  const hostJoined = once(host.socket, "joined");
  const hostStarted = once(host.socket, "gameStarted");
  host.socket.emit("join", {
    userId: host.userId,
    userName: host.name,
    gameType,
    bet,
    maxPlayers,
    ...options,
  });
  const joined = await hostJoined;
  const roomId = joined.roomId;

  for (let i = 0; i < others.length; i += 1) {
    const client = others[i];
    const isLast = i === others.length - 1;
    const statePromise = isLast
      ? waitForState(host, (s) => s.players.length === clients.length)
      : null;
    const guestJoined = once(client.socket, "joined");
    client.socket.emit("join", { userId: client.userId, userName: client.name, roomId });
    await guestJoined;
    if (statePromise) await statePromise;
  }

  host.socket.emit("startGame");
  await hostStarted;
  await sleep(120);
  return roomId;
}

async function createRoom(host, guest, gameType, bet = 100) {
  return createRoomMulti([host, guest], gameType, bet, 2);
}

/* ------------------------------- Кости ------------------------------ */
async function testDice(host, guest) {
  console.log("КОСТИ");
  await createRoom(host, guest, "dice");

  const finished = Promise.all([
    once(host.socket, "gameFinished", 20000),
    once(guest.socket, "gameFinished", 20000),
  ]);

  const clients = [host, guest];
  for (let step = 0; step < 20; step += 1) {
    const room = clients[0].state;
    if (!room || room.status !== "playing") break;
    const current = clients.find((c) => c.state && c.state.currentTurn === c.state.yourId);
    if (!current) {
      await sleep(120);
      continue;
    }
    const me = current.state.players.find((p) => p.id === current.state.yourId);
    if (me && me.dice) {
      await sleep(120);
      continue;
    }
    act(current, "roll");
    await waitForState(current, (s) => {
      const mine = s.players.find((p) => p.id === s.yourId);
      return !mine || mine.dice !== null;
    }).catch(() => {});
  }

  const [hostEnd, guestEnd] = await finished;
  const finalState = host.state;
  check(finalState.status === "finished", "игра завершилась");
  check(Array.isArray(hostEnd.winner) && hostEnd.winner.length >= 1, "есть победитель");
  const diceValues = Object.values(finalState.results || {}).map((r) => r.dice);
  check(diceValues.length === 2 && diceValues.every((v) => Number.isInteger(v) && v >= 1 && v <= 6),
    "у обоих игроков корректные броски", JSON.stringify(diceValues));
  const payouts = Object.values(finalState.results || {}).reduce((sum, r) => sum + (r.payout || 0), 0);
  check(payouts === finalState.bet * 2, "банк выплачен полностью", `payouts=${payouts}`);
  check(host.errors.length === 0 && guest.errors.length === 0,
    "нет ошибок у клиентов", JSON.stringify([...host.errors, ...guest.errors]));
  check(guestEnd && guestEnd.results, "результаты пришли всем");
}

/* ----------------------------- Блэкджек ----------------------------- */
async function testBlackjack(host, guest) {
  console.log("БЛЭКДЖЕК");
  host.state = null;
  guest.state = null;
  await createRoom(host, guest, "blackjack");

  const finished = Promise.all([
    once(host.socket, "gameFinished", 25000),
    once(guest.socket, "gameFinished", 25000),
  ]);

  const clients = [host, guest];
  for (let step = 0; step < 40; step += 1) {
    const room = host.state;
    if (!room || room.status !== "playing") break;
    const current = clients.find((c) => c.state && c.state.currentTurn === c.state.yourId);
    if (!current) {
      await sleep(120);
      continue;
    }
    const me = current.state.players.find((p) => p.id === current.state.yourId);
    if (!me || me.stood || me.busted) {
      await sleep(120);
      continue;
    }
    const action = me.score < 17 && Math.random() > 0.25 ? "hit" : "stand";
    act(current, action);
    await sleep(150);
  }

  await finished;
  const finalState = host.state;
  check(finalState.status === "finished", "игра завершилась");
  const scores = finalState.players.map((p) => p.score);
  check(scores.every((s) => Number.isInteger(s) && s >= 2), "очки посчитаны", JSON.stringify(scores));
  check(finalState.players.every((p) => p.handCount >= 2), "у всех есть карты");
  check(Object.keys(finalState.results || {}).length === 2, "результаты по всем игрокам");
  check(host.errors.length === 0 && guest.errors.length === 0,
    "нет ошибок у клиентов", JSON.stringify([...host.errors, ...guest.errors]));
}

/* ------------------------------- Дурак ------------------------------ */
function canBeat(card, target, trumpSuit) {
  if (card.suit === target.suit) return card.value > target.value;
  if (card.suit === trumpSuit && target.suit !== trumpSuit) return true;
  return false;
}

async function testDurak(host, guest) {
  console.log("ДУРАК");
  host.state = null;
  guest.state = null;
  await createRoom(host, guest, "durak");

  const finished = Promise.all([
    once(host.socket, "gameFinished", 40000),
    once(guest.socket, "gameFinished", 40000),
  ]);

  const clients = [host, guest];
  let lastSignature = "";

  for (let step = 0; step < 400; step += 1) {
    const room = host.state;
    if (!room || room.status !== "playing") break;

    const signature = JSON.stringify({
      t: room.table, a: room.attacker, d: room.defender, turn: room.currentTurn,
      hands: room.players.map((p) => p.handCount),
    });
    if (signature === lastSignature) {
      await sleep(150);
      continue;
    }
    lastSignature = signature;

    const current = clients.find((c) => c.state && c.state.currentTurn === c.state.yourId);
    if (!current) {
      await sleep(120);
      continue;
    }
    const state = current.state;
    const me = state.players.find((p) => p.id === state.yourId);
    if (!me) {
      await sleep(120);
      continue;
    }
    const trumpSuit = state.trump ? state.trump.suit : null;
    const table = state.table || [];
    const undefended = table.filter((pair) => !pair.defend);

    if (state.currentTurn === state.defender) {
      if (undefended.length) {
        const pair = undefended[0];
        const card = (me.hand || []).find((c) => canBeat(c, pair.attack, trumpSuit));
        if (card) act(current, "defend", card.id);
        else act(current, "take");
      } else {
        await sleep(120);
      }
    } else if (state.currentTurn === state.attacker) {
      if (table.length && !undefended.length) {
        act(current, "pass");
      } else {
        const ranks = new Set();
        for (const pair of table) {
          if (pair.attack) ranks.add(pair.attack.name);
          if (pair.defend) ranks.add(pair.defend.name);
        }
        const card = ranks.size
          ? (me.hand || []).find((c) => ranks.has(c.name))
          : (me.hand || [])[0];
        if (card) act(current, "attack", card.id);
        else act(current, "pass");
      }
    }
    await sleep(160);
  }

  const [hostEnd] = await finished;
  const finalState = host.state;
  check(finalState.status === "finished", "игра завершилась");
  check(Array.isArray(hostEnd.winner) && hostEnd.winner.length >= 1, "есть победитель");
  check(Object.keys(finalState.results || {}).length === 2, "результаты по всем игрокам");
  const payouts = Object.values(finalState.results || {}).reduce((sum, r) => sum + (r.payout || 0), 0);
  check(payouts === finalState.bet * 2, "банк выплачен полностью", `payouts=${payouts}`);
  check(host.errors.length === 0 && guest.errors.length === 0,
    "нет ошибок у клиентов", JSON.stringify([...host.errors, ...guest.errors]));
}

/* --------------------------- Удачные игры -------------------------- */
const LUCK_RANGES = {
  dart: [0, 5],
  football: [1, 5],
  basketball: [1, 5],
  bowling: [1, 6],
  slot: [0, 63],
  wheel: [0, 11],
};

async function testLuckGames(host, guest) {
  console.log("УДАЧНЫЕ ИГРЫ (ДРОТИКИ, ФУТБОЛ, БАСКЕТБОЛ, БОУЛИНГ, СЛОТ)");
  for (const [gameType, [min, max]] of Object.entries(LUCK_RANGES)) {
    host.state = null;
    guest.state = null;
    await createRoom(host, guest, gameType, 100);

    const finished = Promise.all([
      once(host.socket, "gameFinished", 20000),
      once(guest.socket, "gameFinished", 20000),
    ]);

    const clients = [host, guest];
    for (let step = 0; step < 40; step += 1) {
      const room = host.state;
      if (!room || room.status !== "playing") break;
      const current = clients.find((c) => c.state && c.state.currentTurn === c.state.yourId);
      if (!current) {
        await sleep(80);
        continue;
      }
      const me = current.state.players.find((p) => p.id === current.state.yourId);
      if (!me || (me.dice !== null && me.dice !== undefined)) {
        await sleep(80);
        continue;
      }
      act(current, "roll");
      await waitForState(current, (s) => {
        const mine = s.players.find((p) => p.id === s.yourId);
        return !mine || (mine.dice !== null && mine.dice !== undefined);
      }, 5000).catch(() => {});
      await sleep(60);
    }

    const [hostEnd] = await finished;
    const finalState = host.state;
    check(finalState.status === "finished", `${gameType}: игра завершилась`);
    check(Array.isArray(hostEnd.winner) && hostEnd.winner.length >= 1, `${gameType}: есть победитель`);
    const values = Object.values(finalState.results || {}).map((r) => r.dice);
    check(
      values.length === 2 && values.every((v) => Number.isInteger(v) && v >= min && v <= max),
      `${gameType}: результаты в диапазоне ${min}..${max}`,
      JSON.stringify(values)
    );
    const payouts = Object.values(finalState.results || {}).reduce((sum, r) => sum + (r.payout || 0), 0);
    check(payouts === finalState.bet * 2, `${gameType}: банк выплачен полностью`, `payouts=${payouts}`);
    check(
      host.errors.length === 0 && guest.errors.length === 0,
      `${gameType}: нет ошибок у клиентов`,
      JSON.stringify([...host.errors, ...guest.errors])
    );
  }
}

async function testCoin(host, guest) {
  console.log("МОНЕТКА");

  // Разные стороны: ровно один угадывает.
  host.state = null;
  guest.state = null;
  await createRoom(host, guest, "coin", 100);
  const finished = Promise.all([
    once(host.socket, "gameFinished", 15000),
    once(guest.socket, "gameFinished", 15000),
  ]);
  const pick = (client, side) => client.socket.emit("playerAction", { action: "pick", side });
  for (let step = 0; step < 30; step += 1) {
    const room = host.state;
    if (!room || room.status !== "playing") break;
    const current = [host, guest].find((c) => c.state?.currentTurn === c.state?.yourId);
    if (!current) {
      await sleep(60);
      continue;
    }
    const me = current.state.players.find((p) => p.id === current.state.yourId);
    if (me && (me.dice === "heads" || me.dice === "tails")) {
      await sleep(60);
      continue;
    }
    pick(current, current === host ? "heads" : "tails");
    await sleep(80);
  }
  const [coinEnd] = await finished;
  const coinState = host.state;
  check(coinState.status === "finished", "монетка: игра завершилась");
  check(coinState.coinFlip === "heads" || coinState.coinFlip === "tails",
    "монетка: сторона подброшена", String(coinState.coinFlip));
  check(coinEnd.winner?.length === 1, "монетка: ровно один победитель", JSON.stringify(coinEnd.winner));
  const coinResults = Object.values(coinState.results || {});
  check(
    coinResults.some((r) => r.outcome === "win") && coinResults.some((r) => r.outcome === "lose"),
    "монетка: есть победа и поражение",
    JSON.stringify(coinState.results)
  );
  const coinPayouts = coinResults.reduce((sum, r) => sum + (r.payout || 0), 0);
  check(coinPayouts === 200, "монетка: банк выплачен полностью", `payouts=${coinPayouts}`);

  // Одинаковые стороны: ничья и возврат ставок.
  host.state = null;
  guest.state = null;
  await createRoom(host, guest, "coin", 100);
  const finishedTie = Promise.all([
    once(host.socket, "gameFinished", 15000),
    once(guest.socket, "gameFinished", 15000),
  ]);
  for (let step = 0; step < 30; step += 1) {
    const room = host.state;
    if (!room || room.status !== "playing") break;
    const current = [host, guest].find((c) => c.state?.currentTurn === c.state?.yourId);
    if (!current) {
      await sleep(60);
      continue;
    }
    const me = current.state.players.find((p) => p.id === current.state.yourId);
    if (me && (me.dice === "heads" || me.dice === "tails")) {
      await sleep(60);
      continue;
    }
    pick(current, "heads");
    await sleep(80);
  }
  await finishedTie;
  const tieState = host.state;
  const tieOutcomes = Object.values(tieState.results || {}).map((r) => r.outcome);
  check(
    tieOutcomes.length === 2 && tieOutcomes.every((o) => o === "tie"),
    "монетка: одинаковая сторона даёт ничью",
    JSON.stringify(tieState.results)
  );
  const tiePayouts = Object.values(tieState.results || {}).reduce((sum, r) => sum + (r.payout || 0), 0);
  check(tiePayouts === 200, "монетка: при ничьей ставки возвращены", `payouts=${tiePayouts}`);
  check(
    host.errors.length === 0 && guest.errors.length === 0,
    "монетка: нет ошибок у клиентов",
    JSON.stringify([...host.errors, ...guest.errors])
  );
}

/* ------------------------------ Дурак 3 игрока --------------------- */
async function testDurakThree(host, guest, third) {
  console.log("ДУРАК НА ТРОИХ");
  const clients = [host, guest, third];
  await createRoomMulti(clients, "durak", 10, 3);
  await sleep(220);

  const finished = Promise.all(
    clients.map((client) => once(client.socket, "gameFinished", 70000))
  );

  let tossed = false;
  let tossAttempts = 0;
  let lastSignature = "";

  for (let step = 0; step < 900; step += 1) {
    const room = host.state;
    if (!room || room.status !== "playing") break;

    const signature = JSON.stringify({
      t: room.table,
      a: room.attacker,
      d: room.defender,
      turn: room.currentTurn,
      hands: room.players.map((p) => p.handCount),
    });
    if (signature === lastSignature) {
      await sleep(110);
      continue;
    }
    lastSignature = signature;

    // Помощник (третий игрок) подкидывает карту того же достоинства.
    if (!tossed) {
      const helper = room.players.find(
        (p) => !p.out && p.id !== room.attacker && p.id !== room.defender
      );
      const helperClient = helper ? clients.find((c) => c.userId === helper.id) : null;
      const helperState = helperClient?.state;
      const table = room.table || [];
      if (
        helperClient
        && helperState
        && helperState.status === "playing"
        && table.length > 0
        && table.length < 6
      ) {
        const ranks = new Set();
        for (const pair of table) {
          if (pair.attack) ranks.add(pair.attack.name);
          if (pair.defend) ranks.add(pair.defend.name);
        }
        const helperMe = helperState.players.find((p) => p.id === helperState.yourId);
        const card = (helperMe?.hand || []).find((c) => ranks.has(c.name));
        if (card) {
          tossAttempts += 1;
          const prevLen = table.length;
          const prevHand = helperMe.hand.length;
          const changed = waitForState(
            host,
            (s) => s.status !== "playing"
              || (s.table || []).length > prevLen
              || (s.players.find((p) => p.id === helper.id)?.handCount ?? 99) < prevHand,
            4000
          ).catch(() => null);
          helperClient.socket.emit("playerAction", { action: "toss", cardId: card.id });
          const after = await changed;
          if (after && (after.status === "finished" || (after.table || []).length > prevLen)) {
            tossed = true;
          }
          await sleep(90);
          continue;
        }
      }
    }

    const current = clients.find(
      (c) => c.state && c.state.currentTurn === c.state.yourId
    );
    if (!current) {
      await sleep(90);
      continue;
    }
    const state = current.state;
    const me = state.players.find((p) => p.id === state.yourId);
    if (!me) {
      await sleep(90);
      continue;
    }
    const trumpSuit = state.trump ? state.trump.suit : null;
    const table = state.table || [];
    const undefended = table.filter((pair) => !pair.defend);

    if (state.currentTurn === state.defender) {
      if (undefended.length) {
        const pair = undefended[0];
        const card = (me.hand || []).find((c) => canBeat(c, pair.attack, trumpSuit));
        if (card) act(current, "defend", card.id);
        else act(current, "take");
      }
    } else if (state.currentTurn === state.attacker) {
      if (table.length && !undefended.length) {
        act(current, "pass");
      } else {
        const ranks = new Set();
        for (const pair of table) {
          if (pair.attack) ranks.add(pair.attack.name);
          if (pair.defend) ranks.add(pair.defend.name);
        }
        const card = ranks.size
          ? (me.hand || []).find((c) => ranks.has(c.name))
          : (me.hand || [])[0];
        if (card && table.length < 6) act(current, "attack", card.id);
        else if (table.length && !undefended.length) act(current, "pass");
      }
    }
    await sleep(140);
  }

  const [hostEnd, guestEnd, thirdEnd] = await finished;
  const finalState = host.state;
  check(finalState.status === "finished", "дурак 3: игра завершилась");
  check(Array.isArray(hostEnd.winner) && hostEnd.winner.length >= 1, "дурак 3: есть победители");
  check(
    Object.keys(finalState.results || {}).length === 3
      && guestEnd?.results && thirdEnd?.results,
    "дурак 3: результаты пришли всем трём игрокам"
  );
  check(
    finalState.players.some((p) => p.out),
    "дурак 3: хотя бы один игрок вышел",
    JSON.stringify(finalState.players.map((p) => ({ name: p.name, out: p.out, cards: p.handCount })))
  );
  const payouts = Object.values(finalState.results || {})
    .reduce((sum, r) => sum + (r.payout || 0), 0);
  check(payouts === finalState.bet * 3, "дурак 3: банк на троих выплачен полностью",
    `payouts=${payouts}`);
  check(host.errors.length === 0 && guest.errors.length === 0 && third.errors.length === 0,
    "дурак 3: нет ошибок у клиентов",
    JSON.stringify([...host.errors, ...guest.errors, ...third.errors]));
  // Подкидывание помощником проверяем, если в раздаче был подходящий ранг.
  if (tossAttempts > 0) {
    check(tossed, "дурак 3: помощник подкинул карту того же достоинства");
  } else {
    ok("дурак 3: подходящих для подкидывания карт не выпало (пропуск)");
  }
  await sleep(150);
}

/* ------------------------------ Рулетка ----------------------------- */
const ROULETTE_RED = new Set([1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36]);

async function testRoulette(host, guest) {
  console.log("РУЛЕТКА");
  await createRoom(host, guest, "roulette", 10);

  const finished = Promise.all([
    once(host.socket, "gameFinished", 15000),
    once(guest.socket, "gameFinished", 15000),
  ]);

  for (let step = 0; step < 60; step += 1) {
    const room = host.state;
    if (!room || room.status !== "playing") break;
    const current = [host, guest].find(
      (c) => c.state && c.state.currentTurn === c.state.yourId
    );
    if (!current) {
      await sleep(60);
      continue;
    }
    const me = current.state.players.find((p) => p.id === current.state.yourId);
    if (me && (me.dice === "red" || me.dice === "black")) {
      await sleep(60);
      continue;
    }
    const side = current === host ? "red" : "black";
    current.socket.emit("playerAction", { action: "pick", side });
    await sleep(100);
  }

  const [end] = await finished;
  const state = host.state;
  check(state.status === "finished", "рулетка: игра завершилась");
  const spin = state.roulette;
  check(
    Boolean(spin) && Number.isInteger(spin.number) && spin.number >= 0 && spin.number <= 36
      && ["red", "black", "green"].includes(spin.color),
    "рулетка: шарик выпал на корректное число и цвет",
    JSON.stringify(spin)
  );
  if (spin) {
    const expected = spin.number === 0 ? "green" : (ROULETTE_RED.has(spin.number) ? "red" : "black");
    check(spin.color === expected, "рулетка: цвет числа определён верно",
      `${spin.number} -> ${spin.color}`);
  }
  const results = Object.values(state.results || {});
  check(results.length === 2, "рулетка: результаты по обоим игрокам");
  const payouts = results.reduce((sum, r) => sum + (r.payout || 0), 0);
  check(payouts === 20, "рулетка: банк выплачен полностью", `payouts=${payouts}`);
  if (spin?.color === "green") {
    check(results.every((r) => r.outcome === "tie"), "рулетка: зеро возвращает ставки",
      JSON.stringify(state.results));
  } else {
    check(
      results.some((r) => r.outcome === "win") && results.some((r) => r.outcome === "lose"),
      "рулетка: угадавший выигрывает, другой проигрывает",
      JSON.stringify(state.results)
    );
  }
  check(host.errors.length === 0 && guest.errors.length === 0,
    "рулетка: нет ошибок у клиентов",
    JSON.stringify([...host.errors, ...guest.errors]));
}

/* ------------------------- Крестики-нолики -------------------------- */
async function testTicTacToe(host, guest) {
  console.log("КРЕСТИКИ-НОЛИКИ");
  await createRoom(host, guest, "tictactoe", 10);

  const finished = Promise.all([
    once(host.socket, "gameFinished", 15000),
    once(guest.socket, "gameFinished", 15000),
  ]);

  const firstState = host.state;
  check(firstState?.players.every((p) => p.mark === "X" || p.mark === "O"),
    "крестики-нолики: игрокам розданы знаки X и O",
    JSON.stringify(firstState?.players?.map((p) => ({ name: p.name, mark: p.mark }))));

  const moves = [0, 3, 1, 4, 2]; // X: 0,1,2 — верхняя линия; O: 3,4
  for (let i = 0; i < moves.length; i += 1) {
    const state = host.state;
    if (!state || state.status !== "playing") break;
    const cell = moves[i];
    const expectedMark = i % 2 === 0 ? "X" : "O";
    const who = state.currentTurn === host.userId ? host : guest;
    const changed = waitForState(host, (s) => s.board[cell] === expectedMark, 4000).catch(() => null);
    who.socket.emit("playerAction", { action: "move", cell });
    await changed;
    await sleep(80);
  }

  const [end] = await finished;
  const state = host.state;
  check(state.status === "finished", "крестики-нолики: игра завершилась");
  check(state.board.slice(0, 3).every((v) => v === "X"), "крестики-нолики: поле заполнено верно",
    JSON.stringify(state.board));
  check(JSON.stringify(state.winningLine) === JSON.stringify([0, 1, 2]),
    "крестики-нолики: победная линия найдена", JSON.stringify(state.winningLine));
  check(end.winner?.length === 1 && end.winner[0] === host.userId,
    "крестики-нолики: победил первый игрок (X)", JSON.stringify(end.winner));
  check(state.results?.[host.userId]?.outcome === "win"
    && state.results?.[host.userId]?.amount === 10,
    "крестики-нолики: победитель получил банк", JSON.stringify(state.results));
  check(state.results?.[guest.userId]?.outcome === "lose",
    "крестики-нолики: второй игрок проиграл", JSON.stringify(state.results));
  check(host.errors.length === 0 && guest.errors.length === 0,
    "крестики-нолики: нет ошибок у клиентов",
    JSON.stringify([...host.errors, ...guest.errors]));
}

/* -------------------- Камень-ножницы-бумага ------------------------- */
async function playRpsRound(host, guest, hostPick, guestPick) {
  await createRoom(host, guest, "rps", 10);
  const finished = Promise.all([
    once(host.socket, "gameFinished", 15000),
    once(guest.socket, "gameFinished", 15000),
  ]);

  host.socket.emit("playerAction", { action: "pick", side: hostPick });
  await waitForState(guest, (s) => {
    if (s.currentTurn !== guest.userId) return false;
    const hostPlayer = s.players.find((p) => p.id === host.userId);
    return hostPlayer && hostPlayer.dice === null;
  }, 4000).catch(() => {});
  const hiddenHostChoice = guest.state?.players.find((p) => p.id === host.userId)?.dice;

  guest.socket.emit("playerAction", { action: "pick", side: guestPick });
  const [end] = await finished;
  return { end, hiddenHostChoice };
}

async function testRps(host, guest) {
  console.log("КАМЕНЬ-НОЖНИЦЫ-БУМАГА");
  const winRound = await playRpsRound(host, guest, "rock", "scissors");
  const state = host.state;
  check(state.status === "finished", "КНБ: игра завершилась");
  check(winRound.hiddenHostChoice === null, "КНБ: выбор соперника скрыт до финала",
    String(winRound.hiddenHostChoice));
  check(winRound.end.winner?.length === 1 && winRound.end.winner[0] === host.userId,
    "КНБ: камень победил ножницы", JSON.stringify(winRound.end.winner));
  const hostDice = state.results?.[host.userId]?.dice;
  const guestDice = state.results?.[guest.userId]?.dice;
  check(hostDice === "rock" && guestDice === "scissors", "КНБ: результаты раскрыты после финала",
    `${hostDice} vs ${guestDice}`);
  const payouts = Object.values(state.results || {})
    .reduce((sum, r) => sum + (r.payout || 0), 0);
  check(payouts === 20, "КНБ: банк выплачен полностью", `payouts=${payouts}`);
  check(state.results?.[host.userId]?.outcome === "win"
    && state.results?.[guest.userId]?.outcome === "lose",
    "КНБ: победитель и проигравший определены", JSON.stringify(state.results));

  const tieRound = await playRpsRound(host, guest, "paper", "paper");
  const tieState = host.state;
  check(tieRound.end.winner?.length === 2, "КНБ: при равном выборе ничья",
    JSON.stringify(tieRound.end.winner));
  check(
    Object.values(tieState.results || {}).every((r) => r.outcome === "tie"),
    "КНБ: ничья возвращает ставки",
    JSON.stringify(tieState.results)
  );
  check(host.errors.length === 0 && guest.errors.length === 0,
    "КНБ: нет ошибок у клиентов",
    JSON.stringify([...host.errors, ...guest.errors]));
}

/* --------------------- Лимиты игроков по играм ---------------------- */
async function testConnect4(host, guest) {
  console.log("ЧЕТЫРЕ В РЯД");
  await createRoom(host, guest, "connect4", 10);
  await sleep(120);
  check(host.state?.players.every((p) => p.mark === "X" || p.mark === "O"),
    "четыре в ряд: игрокам выданы знаки X/O", JSON.stringify(host.state?.players));

  // X бросает в столбец 0, O — в столбец 1. X собирает 4 по вертикали.
  const moves = [0, 1, 0, 1, 0, 1, 0];
  for (let i = 0; i < moves.length; i += 1) {
    const col = moves[i];
    const state = host.state;
    if (!state || state.status !== "playing") break;
    const who = state.currentTurn === host.userId ? host : guest;
    const before = (state.board || []).filter(Boolean).length;
    const changed = waitForState(host, (s) =>
      s.status === "finished" || (s.board || []).filter(Boolean).length > before, 4000
    ).catch(() => null);
    who.socket.emit("playerAction", { action: "drop", column: col });
    await changed;
    await sleep(60);
  }
  const state = host.state;
  check(state.status === "finished", "четыре в ряд: игра завершилась", String(state.status));
  check(state.winner?.length === 1 && state.winner[0] === host.userId,
    "четыре в ряд: вертикаль X победила", JSON.stringify(state.winner));
  check(state.results?.[host.userId]?.outcome === "win"
    && state.results?.[host.userId]?.amount === 10,
    "четыре в ряд: победитель получил банк", JSON.stringify(state.results?.[host.userId]));
  check(state.results?.[guest.userId]?.outcome === "lose",
    "четыре в ряд: проигравший отмечен", JSON.stringify(state.results?.[guest.userId]));
  check(host.errors.length === 0 && guest.errors.length === 0,
    "четыре в ряд: нет ошибок у клиентов",
    JSON.stringify([...host.errors, ...guest.errors]));
}

async function testDurakModes(host, guest) {
  console.log("РЕЖИМЫ ДУРАКА");
  await createRoomMulti([host, guest], "durak", 10, 2, { durakMode: "no_trump" });
  await sleep(120);
  check(host.state?.durakMode === "no_trump", "дурак: режим без козырей сохранён",
    String(host.state?.durakMode));
  check(host.state?.trump === null, "дурак: в режиме без козырей козыря нет",
    JSON.stringify(host.state?.trump));
  host.socket.emit("leaveRoom");
  guest.socket.emit("leaveRoom");
  await sleep(150);

  await createRoomMulti([host, guest], "durak", 10, 2, { durakMode: "transfer" });
  await sleep(120);
  check(host.state?.durakMode === "transfer", "дурак: переводной режим сохранён",
    String(host.state?.durakMode));
  check(Boolean(host.state?.trump), "дурак: в переводном режиме козырь есть");
  host.socket.emit("leaveRoom");
  guest.socket.emit("leaveRoom");
  await sleep(150);
}

async function testMaxPlayers() {
  console.log("ЛИМИТЫ ИГРОКОВ");
  const cap = connectClient("900000005", "Лимит");
  const capGuest = connectClient("900000006", "Второй");
  const capExtra = connectClient("900000007", "Третий");
  await Promise.all([
    cap.socket.connected ? Promise.resolve() : once(cap.socket, "connect"),
    capGuest.socket.connected ? Promise.resolve() : once(capGuest.socket, "connect"),
    capExtra.socket.connected ? Promise.resolve() : once(capExtra.socket, "connect"),
  ]);
  try {
    // Крестики-нолики: максимум 2, даже если запросить 6.
    const tttStateP = waitForState(cap, (s) => s.gameType === "tictactoe");
    const tttJoined = once(cap.socket, "joined");
    cap.socket.emit("join", {
      userId: cap.userId,
      userName: cap.name,
      gameType: "tictactoe",
      bet: 10,
      maxPlayers: 6,
    });
    await tttJoined;
    const tttState = await tttStateP;
    check(tttState.maxPlayers === 2, "крестики-нолики: лимит 2 игрока",
      String(tttState.maxPlayers));

    const guestJoined = once(capGuest.socket, "joined");
    capGuest.socket.emit("join", {
      userId: capGuest.userId,
      userName: capGuest.name,
      roomId: tttState.id,
    });
    await guestJoined;
    const fullState = await waitForState(cap, (s) => s.players.length === 2);
    check(fullState.players.length === 2, "крестики-нолики: два игрока за столом");

    const overflow = once(capExtra.socket, "error");
    capExtra.socket.emit("join", {
      userId: capExtra.userId,
      userName: capExtra.name,
      roomId: tttState.id,
    });
    const err = await overflow;
    check(/переполнена/i.test(String(err?.message || "")),
      "крестики-нолики: третий игрок не может войти", JSON.stringify(err));

    // Кости: до 6 игроков.
    const diceStateP = waitForState(cap, (s) => s.gameType === "dice");
    const diceJoined = once(cap.socket, "joined");
    cap.socket.emit("join", {
      userId: cap.userId,
      userName: cap.name,
      gameType: "dice",
      bet: 10,
      maxPlayers: 6,
    });
    await diceJoined;
    const diceState = await diceStateP;
    check(diceState.maxPlayers === 6, "кости: лимит 6 игроков", String(diceState.maxPlayers));

    for (let count = 2; count <= 6; count += 1) {
      const filled = waitForState(cap, (s) => s.players.length === count, 4000);
      cap.socket.emit("addBot");
      await filled;
    }
    check(cap.state?.players.length === 6, "кости: стол заполняется шестью игроками",
      String(cap.state?.players.length));

    // Дурак: не больше 4 игроков.
    const durakStateP = waitForState(cap, (s) => s.gameType === "durak");
    const durakJoined = once(cap.socket, "joined");
    cap.socket.emit("join", {
      userId: cap.userId,
      userName: cap.name,
      gameType: "durak",
      bet: 10,
      maxPlayers: 6,
    });
    await durakJoined;
    const durakState = await durakStateP;
    check(durakState.maxPlayers === 4, "дурак: лимит 4 игрока", String(durakState.maxPlayers));
  } finally {
    cap.socket.close();
    capGuest.socket.close();
    capExtra.socket.close();
  }
}

/* --------------------- Боты в новых играх --------------------------- */
async function testBotNewGames(host) {
  console.log("БОТЫ В НОВЫХ ИГРАХ (РУЛЕТКА, КРЕСТИКИ-НОЛИКИ, КНБ)");

  // Рулетка с ботом.
  host.state = null;
  let joined = once(host.socket, "joined");
  host.socket.emit("join", {
    userId: host.userId,
    userName: host.name,
    gameType: "roulette",
    bet: 10,
    maxPlayers: 2,
  });
  let roomId = (await joined).roomId;
  let withBot = waitForState(host, (s) => s.players.some((p) => p.isBot));
  host.socket.emit("addBot");
  await withBot;
  let started = once(host.socket, "gameStarted");
  let finished = once(host.socket, "gameFinished", 20000);
  host.socket.emit("startGame");
  await started;
  await sleep(120);
  host.socket.emit("playerAction", { action: "pick", side: "red" });
  await finished;
  const rouletteBot = host.state.players.find((p) => p.isBot);
  check(host.state.status === "finished" && Boolean(host.state.roulette),
    "рулетка с ботом: игра завершилась");
  check(rouletteBot && (rouletteBot.dice === "red" || rouletteBot.dice === "black"),
    "рулетка с ботом: бот сделал ставку", JSON.stringify(rouletteBot));

  // Крестики-нолики с ботом.
  host.state = null;
  joined = once(host.socket, "joined");
  host.socket.emit("join", {
    userId: host.userId,
    userName: host.name,
    gameType: "tictactoe",
    bet: 10,
    maxPlayers: 2,
  });
  roomId = (await joined).roomId;
  withBot = waitForState(host, (s) => s.players.some((p) => p.isBot));
  host.socket.emit("addBot");
  await withBot;
  started = once(host.socket, "gameStarted");
  finished = once(host.socket, "gameFinished", 30000);
  host.socket.emit("startGame");
  await started;
  for (let step = 0; step < 100; step += 1) {
    const state = host.state;
    if (!state || state.status !== "playing") break;
    if (state.currentTurn === state.yourId) {
      const empty = state.board.findIndex((cell) => !cell);
      if (empty >= 0) host.socket.emit("playerAction", { action: "move", cell: empty });
    }
    await sleep(150);
  }
  await finished;
  const tttBot = host.state.players.find((p) => p.isBot);
  check(host.state.status === "finished", "крестики-нолики с ботом: игра завершилась");
  check(tttBot?.mark === "O" && host.state.board.some((cell) => cell === "O"),
    "крестики-нолики с ботом: бот походил", JSON.stringify(host.state.board));

  // КНБ с ботом.
  host.state = null;
  joined = once(host.socket, "joined");
  host.socket.emit("join", {
    userId: host.userId,
    userName: host.name,
    gameType: "rps",
    bet: 10,
    maxPlayers: 2,
  });
  roomId = (await joined).roomId;
  withBot = waitForState(host, (s) => s.players.some((p) => p.isBot));
  host.socket.emit("addBot");
  await withBot;
  started = once(host.socket, "gameStarted");
  finished = once(host.socket, "gameFinished", 20000);
  host.socket.emit("startGame");
  await started;
  await sleep(120);
  host.socket.emit("playerAction", { action: "pick", side: "rock" });
  await finished;
  const rpsBot = host.state.players.find((p) => p.isBot);
  check(host.state.status === "finished", "КНБ с ботом: игра завершилась");
  check(rpsBot && ["rock", "paper", "scissors"].includes(rpsBot.dice),
    "КНБ с ботом: бот сделал выбор", JSON.stringify(rpsBot));
  check(Boolean(roomId), "новые игры: комнаты создаются");
}

async function testBotNewGame(host) {
  console.log("БОТ В НОВОЙ ИГРЕ (СЛОТ)");
  host.state = null;
  const joined = once(host.socket, "joined");
  host.socket.emit("join", {
    userId: host.userId,
    userName: host.name,
    gameType: "slot",
    bet: 25,
    maxPlayers: 2,
  });
  const { roomId } = await joined;
  check(Boolean(roomId), "слот: комната создана");

  const withBot = waitForState(host, (s) => s.players.some((p) => p.isBot));
  host.socket.emit("addBot");
  await withBot;

  const started = once(host.socket, "gameStarted");
  const finished = once(host.socket, "gameFinished", 25000);
  host.socket.emit("startGame");
  await started;

  for (let step = 0; step < 60; step += 1) {
    const state = host.state;
    if (!state || state.status !== "playing") break;
    if (state.currentTurn === state.yourId) {
      const me = state.players.find((p) => p.id === state.yourId);
      if (me && (me.dice === null || me.dice === undefined)) {
        host.socket.emit("playerAction", { action: "roll" });
      }
    }
    await sleep(120);
  }

  const end = await finished;
  check(host.state.status === "finished", "слот с ботом: игра завершилась");
  check(Array.isArray(end.winner) && end.winner.length >= 1, "слот с ботом: есть победитель");
  const bot = host.state.players.find((p) => p.isBot);
  check(
    Boolean(bot) && Number.isInteger(bot.dice) && bot.dice >= 0 && bot.dice <= 63,
    "слот с ботом: бот крутил барабаны",
    JSON.stringify(bot)
  );
}

/* --------------------------- Бот вместо друга ---------------------- */
async function testBotsSolo(host) {
  console.log("БОТЫ (соло)");
  host.state = null;

  const joined = once(host.socket, "joined");
  host.socket.emit("join", {
    userId: host.userId,
    userName: host.name,
    gameType: "dice",
    bet: 50,
    maxPlayers: 2,
  });
  const { roomId } = await joined;
  check(Boolean(roomId), "комната создана");

  const withBot = waitForState(host, (s) => s.players.some((p) => p.isBot));
  host.socket.emit("addBot");
  const botState = await withBot;
  check(
    botState.players.length === 2 && botState.players.some((p) => p.isBot),
    "бот добавлен в комнату"
  );

  const started = once(host.socket, "gameStarted");
  const finished = once(host.socket, "gameFinished", 20000);
  host.socket.emit("startGame");
  await started;

  for (let step = 0; step < 40; step += 1) {
    const state = host.state;
    if (!state || state.status !== "playing") break;
    if (state.currentTurn === state.yourId) {
      const me = state.players.find((p) => p.id === state.yourId);
      if (me && !me.dice) host.socket.emit("playerAction", { action: "roll" });
    }
    await sleep(200);
  }

  const end = await finished;
  check(host.state.status === "finished", "соло-игра с ботом завершилась");
  check(Array.isArray(end.winner) && end.winner.length >= 1, "есть победитель в соло-игре");
  const bot = host.state.players.find((p) => p.isBot);
  check(
    Boolean(bot) && Number.isInteger(bot.dice) && bot.dice >= 1 && bot.dice <= 6,
    "бот бросил кубик",
    JSON.stringify(bot)
  );
}

/* --------------------- REST: вход, донаты, админка ------------------ */
const sqlite3 = require(path.join(ROOT, "casino", "node_modules", "sqlite3"));

function dbRun(sql, params = []) {
  return new Promise((resolve, reject) => {
    const db = new sqlite3.Database(TMP_DB);
    db.run(sql, params, function onDone(err) {
      db.close();
      if (err) reject(err);
      else resolve(this);
    });
  });
}

function dbGet(sql, params = []) {
  return new Promise((resolve, reject) => {
    const db = new sqlite3.Database(TMP_DB);
    db.get(sql, params, (err, row) => {
      db.close();
      if (err) reject(err);
      else resolve(row || null);
    });
  });
}

async function httpJson(method, urlPath, { body, token } = {}) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(BASE + urlPath, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  let data = null;
  try { data = await res.json(); } catch (_) { data = null; }
  return { status: res.status, data };
}

async function insertLoginCode(code, userId) {
  const now = Math.floor(Date.now() / 1000);
  for (let attempt = 0; attempt < 10; attempt += 1) {
    try {
      await dbRun(
        "INSERT INTO login_codes (code, user_id, username, first_name, status, created_at, expires_at) "
        + "VALUES (?, ?, ?, ?, 'confirmed', ?, ?)",
        [code, userId, "rest_tester", "REST Тест", now, now + 900]
      );
      return;
    } catch (err) {
      if (!/SQLITE_BUSY/.test(String(err.message))) throw err;
      await sleep(150);
    }
  }
  throw new Error("не удалось записать код входа в БД");
}

async function testRestApi() {
  console.log("REST / ВХОД / ДОНАТЫ / АДМИНКА");

  const unauth = await httpJson("GET", "/api/me/transactions");
  check(unauth.status === 401, "без токена личный кабинет закрыт", String(unauth.status));

  const badCode = await httpJson("POST", "/api/auth/login", { body: { code: "ZZZZZZZZ" } });
  check(badCode.status === 404, "неизвестный код отклонён", String(badCode.status));

  const code = "E2E" + Math.floor(10000 + Math.random() * 89999);
  await insertLoginCode(code, 900001111);
  const login = await httpJson("POST", "/api/auth/login", { body: { code } });
  check(login.status === 200 && login.data?.token, "вход по коду из Telegram работает", String(login.status));
  const token = login.data.token;
  check(login.data?.user?.id === 900001111, "ID аккаунта = Telegram ID", JSON.stringify(login.data?.user));

  const reuse = await httpJson("POST", "/api/auth/login", { body: { code } });
  check(reuse.status === 410, "код одноразовый", String(reuse.status));

  const me = await httpJson("GET", "/api/auth/me", { token });
  check(me.status === 200 && me.data?.user?.id === 900001111, "сессия возвращает игрока");

  const donate = await httpJson("POST", "/api/donate", { token, body: { amount: 500, comment: "e2e" } });
  check(donate.status === 200 && donate.data?.id, "заявка на донат создаётся", String(donate.status));

  const donateBad = await httpJson("POST", "/api/donate", { token, body: { amount: 0 } });
  check(donateBad.status === 400, "нулевой донат отклонён", String(donateBad.status));

  const board = await httpJson("GET", "/api/leaderboard?kind=balance&limit=5");
  check(board.status === 200 && Array.isArray(board.data?.rows), "топ игроков доступен без входа");

  const userStats = await httpJson("GET", "/api/user/900001111/stats");
  check(userStats.status === 200 && userStats.data?.totals, "статистика игрока доступна");

  const adminBad = await httpJson("POST", "/api/admin/login", { body: { password: "wrong" } });
  check(adminBad.status === 401, "неверный пароль админа отклонён", String(adminBad.status));

  const adminLogin = await httpJson("POST", "/api/admin/login", { body: { password: "e2e-pass" } });
  check(adminLogin.status === 200 && adminLogin.data?.token, "вход в админку работает");
  const adminToken = adminLogin.data.token;

  const noAdmin = await httpJson("GET", "/api/admin/overview");
  check(noAdmin.status === 401, "админка без токена закрыта", String(noAdmin.status));

  const overview = await httpJson("GET", "/api/admin/overview", { token: adminToken });
  check(overview.status === 200 && overview.data?.totalUsers >= 1, "обзор админки отдаёт статистику");

  const credit = await httpJson("POST", "/api/admin/balance", {
    token: adminToken,
    body: { userId: 900001111, delta: 250, reason: "E2E начисление" },
  });
  check(credit.status === 200 && credit.data?.balance === 1000 + 250, "админ пополняет баланс",
    JSON.stringify(credit.data));

  const pending = await httpJson("GET", "/api/admin/deposits?status=pending", { token: adminToken });
  const depositRow = (pending.data?.rows || []).find((row) => row.user_id === 900001111);
  check(Boolean(depositRow), "донат виден в админке");

  if (depositRow) {
    const resolve = await httpJson("POST", `/api/admin/deposits/${depositRow.id}/resolve`, {
      token: adminToken,
      body: { approve: true },
    });
    check(resolve.status === 200 && resolve.data?.status === "approved", "админ подтверждает донат");

    const approved = await httpJson("GET", "/api/admin/deposits?status=approved", { token: adminToken });
    check(
      (approved.data?.rows || []).some((row) => row.id === depositRow.id),
      "подтверждённый донат попадает в историю"
    );
  }

  const users = await httpJson("GET", "/api/admin/users?q=900001111", { token: adminToken });
  const userRow = (users.data?.rows || []).find((row) => row.id === 900001111);
  check(
    userRow && userRow.balance === 1000 + 250 + 500,
    "после доната баланс зачислен",
    JSON.stringify(userRow)
  );

  const txs = await httpJson("GET", "/api/me/transactions", { token });
  check(
    (txs.data?.rows || []).some((row) => row.type === "deposit"),
    "пополнение видно в операциях игрока"
  );

  // ---- режим «Бизнес/Развлечение» ----
  const modeDefault = await httpJson("GET", "/api/mode");
  check(modeDefault.status === 200 && modeDefault.data?.mode === "business",
    "по умолчанию режим «Бизнес»", JSON.stringify(modeDefault.data));

  const setFun = await httpJson("PUT", "/api/admin/settings", {
    token: adminToken,
    body: { mode: "fun" },
  });
  check(setFun.status === 200 && setFun.data?.mode === "fun", "админ включает режим «Развлечение»");

  const modeFun = await httpJson("GET", "/api/mode");
  check(modeFun.data?.mode === "fun" && modeFun.data?.paymentsEnabled === false,
    "публичный режим сразу стал fun");

  const funDeposit = await httpJson("POST", "/api/donate", { token, body: { amount: 500 } });
  check(funDeposit.status === 403, "в fun-режиме пополнение запрещено", String(funDeposit.status));

  const funWithdraw = await httpJson("POST", "/api/withdraw", {
    token,
    body: { amount: 1000, method: "card", target: "2202200000001111", holder: "Тест Тестов" },
  });
  check(funWithdraw.status === 403, "в fun-режиме вывод запрещён", String(funWithdraw.status));

  const setBusiness = await httpJson("PUT", "/api/admin/settings", {
    token: adminToken,
    body: { mode: "business" },
  });
  check(setBusiness.status === 200 && setBusiness.data?.mode === "business",
    "админ возвращает режим «Бизнес»");

  // ---- комиссии из админки ----
  check(setBusiness.data?.withdrawFeePercent === 5,
    "комиссия за вывод по умолчанию 5%", String(setBusiness.data?.withdrawFeePercent));
  const badFee = await httpJson("PUT", "/api/admin/settings", {
    token: adminToken,
    body: { withdrawFee: 150 },
  });
  check(badFee.status === 400, "комиссия за вывод больше 100% отклонена", String(badFee.status));
  const setCommission = await httpJson("PUT", "/api/admin/settings", {
    token: adminToken,
    body: { commissionPercent: 10, withdrawFee: 5 },
  });
  check(setCommission.status === 200 && setCommission.data?.commissionPercent === 10,
    "админ задаёт комиссию с выигрыша", JSON.stringify(setCommission.data));
  const resetCommission = await httpJson("PUT", "/api/admin/settings", {
    token: adminToken,
    body: { commissionPercent: 0 },
  });
  check(resetCommission.status === 200 && resetCommission.data?.commissionPercent === 0,
    "админ отключает комиссию с выигрыша");

  // ---- вывод на карту ----
  const badWithdraw = await httpJson("POST", "/api/withdraw", {
    token,
    body: { amount: 1000, method: "card", target: "123", holder: "Иван Иванов" },
  });
  check(badWithdraw.status === 400, "некорректный номер карты отклонён", String(badWithdraw.status));

  const withdraw = await httpJson("POST", "/api/withdraw", {
    token,
    body: {
      amount: 1000,
      method: "card",
      target: "2202 2000 0000 1111",
      holder: "Иван Иванов",
      bank: "Сбербанк",
    },
  });
  check(withdraw.status === 200 && withdraw.data?.id, "заявка на вывод создаётся",
    JSON.stringify(withdraw.data));
  check(withdraw.data?.balance === 750, "сумма вывода заморожена", String(withdraw.data?.balance));
  check(withdraw.data?.fee === 50 && withdraw.data?.payoutAmount === 950,
    "комиссия 5% удержана из вывода", JSON.stringify(withdraw.data));

  const wdInfo = await httpJson("GET", "/api/donate/info", { token });
  check(wdInfo.data?.withdrawFeePercent === 5, "кабинет показывает комиссию за вывод");
  const wdHistory = (wdInfo.data?.withdrawals || []).find((row) => row.id === withdraw.data?.id);
  check(Boolean(wdHistory) && wdHistory.fee === 50, "вывод с комиссией виден в кабинете игрока",
    JSON.stringify(wdHistory));

  const pendingWd = await httpJson("GET", "/api/admin/withdrawals?status=pending", { token: adminToken });
  const wdRow = (pendingWd.data?.rows || []).find((row) => row.id === withdraw.data?.id);
  check(Boolean(wdRow), "вывод виден в админке");
  check(wdRow?.payout_target === "2202200000001111" && wdRow?.payout_name === "Иван Иванов",
    "админ видит реквизиты вывода", JSON.stringify(wdRow));
  check(wdRow?.fee === 50, "админка видит комиссию вывода", JSON.stringify(wdRow));

  if (wdRow) {
    const resolveWd = await httpJson("POST", `/api/admin/withdrawals/${wdRow.id}/resolve`, {
      token: adminToken,
      body: { approve: true },
    });
    check(resolveWd.status === 200 && resolveWd.data?.status === "approved",
      "админ подтверждает вывод");
  }

  const balanceAfterWd = await dbGet("SELECT balance FROM users WHERE id=?", [900001111]);
  check(balanceAfterWd?.balance === 750, "после подтверждения баланс не меняется",
    JSON.stringify(balanceAfterWd));

  const logout = await httpJson("POST", "/api/auth/logout", { token });
  check(logout.status === 200, "выход из аккаунта работает");
  const afterLogout = await httpJson("GET", "/api/auth/me", { token });
  check(afterLogout.status === 401, "после выхода токен недействителен", String(afterLogout.status));
}

/* --------------------------- Комнаты ------------------------------- */
async function testRoomVisibility() {
  console.log("ОЧИСТКА КОМНАТ");

  const client = connectClient("900000003", "Комната");
  if (!client.socket.connected) await once(client.socket, "connect");
  const joined = once(client.socket, "joined");
  client.socket.emit("join", {
    userId: client.userId,
    userName: client.name,
    gameType: "dice",
    bet: 10,
    maxPlayers: 2,
  });
  const { roomId } = await joined;

  const visible = await httpJson("GET", "/api/rooms");
  check(
    (visible.data || []).some((room) => room.id === roomId),
    "созданная комната видна в списке"
  );

  // Обрыв связи: игрок больше не онлайн — комната не должна светиться в списке.
  client.socket.disconnect();
  await sleep(500);
  const hidden = await httpJson("GET", "/api/rooms");
  check(
    !(hidden.data || []).some((room) => room.id === roomId),
    "комната без онлайн-игрока скрыта из списка"
  );

  // Явный выход из комнаты удаляет её сразу.
  const leaver = connectClient("900000004", "Выходящий");
  if (!leaver.socket.connected) await once(leaver.socket, "connect");
  const joined2 = once(leaver.socket, "joined");
  leaver.socket.emit("join", {
    userId: leaver.userId,
    userName: leaver.name,
    gameType: "dice",
    bet: 10,
    maxPlayers: 2,
  });
  const second = await joined2;
  leaver.socket.emit("leaveRoom");
  await sleep(500);
  const afterLeave = await httpJson("GET", "/api/rooms");
  check(
    !(afterLeave.data || []).some((room) => room.id === second.roomId),
    "после явного выхода пустая комната удалена"
  );
  leaver.socket.disconnect();
}

/* ------------------------------------------------------------------ */
async function main() {
  console.log(`DB: ${TMP_DB}`);
  console.log(`PORT: ${PORT}`);
  const server = await startServer();
  const host = connectClient("900000001", "Хозяин");
  const guest = connectClient("900000002", "Гость");
  const third = connectClient("900000010", "Третий");
  try {
    await Promise.all([
      once(host.socket, "connect"),
      once(guest.socket, "connect"),
      once(third.socket, "connect"),
    ]);
    await testDice(host, guest);
    await testBlackjack(host, guest);
    await testDurak(host, guest);
    await testDurakThree(host, guest, third);
    await testLuckGames(host, guest);
    await testCoin(host, guest);
    await testRoulette(host, guest);
    await testTicTacToe(host, guest);
    await testRps(host, guest);
    await testConnect4(host, guest);
    await testDurakModes(host, guest);
    await testMaxPlayers();
    await testBotsSolo(host);
    await testBotNewGame(host);
    await testBotNewGames(third);
    await testRestApi();
    await testRoomVisibility();
  } catch (err) {
    fail("исключение", err && err.message);
    console.error(err);
  } finally {
    host.socket.close();
    guest.socket.close();
    third.socket.close();
    server.kill("SIGTERM");
    await sleep(800);
    for (const suffix of ["", "-wal", "-shm"]) {
      try { fs.unlinkSync(TMP_DB + suffix); } catch (_) { /* ignore */ }
    }
  }

  console.log(`\nПРОЙДЕНО: ${passed}, ПРОВАЛЕНО: ${failed}`);
  if (failed === 0) console.log("ALL_WEB_E2E_OK");
  process.exit(failed === 0 ? 0 : 1);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

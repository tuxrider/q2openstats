// Виджет оружия: A = зеркальные бары для 1×1, B = матрица для 3+; оружие и предметы разделены.
const fs = require("fs"), path = require("path"), vm = require("vm");
const ROOT = path.resolve(__dirname, "../../web");
const el = () => ({ value: "", textContent: "", href: "", addEventListener() {}, classList: { add() {}, remove() {} } });
const sb = {
  console, URL, URLSearchParams, Math, Date, Intl, JSON, Promise, isNaN, parseFloat, Number, String,
  Object, Array, Set, RegExp, Error, setTimeout, clearTimeout,
  location: { href: "http://x/", hash: "#/" }, window: { addEventListener() {}, scrollTo() {} },
  history: { replaceState() {} },
  document: { documentElement: { lang: "", dataset: {} }, addEventListener() {}, getElementById: el,
              querySelectorAll: () => [], querySelector: el },
  localStorage: { getItem: () => "ru", setItem() {} }, matchMedia: () => ({ matches: false }),
  navigator: { language: "ru" }, fetch: () => Promise.reject(new Error("n/a")),
};
sb.globalThis = sb; vm.createContext(sb);
vm.runInContext(fs.readFileSync(path.join(ROOT, "app.js"), "utf8"), sb);
const Q = sb.__q2;

const W = (nick, weapon, dealt, kills, acc, pick, miss, recvd) =>
  ({ nick, weapon, dealt: String(dealt), kills: String(kills), acc: acc == null ? "-" : acc + "%",
     deaths: "1", recvd: String(recvd || 0), pick: String(pick), miss: String(miss) });

const duel = [
  W("alice", "railgun", 2600, 11, 42, 9, 8, 300), W("bob", "railgun", 300, 0, 16, 8, 9, 2600),
  W("alice", "rocket launcher", 891, 2, 15, 9, 7, 1682), W("bob", "rocket launcher", 1592, 7, 32, 7, 9, 891),
  W("alice", "chaingun", 462, 2, 10, 4, 12, 846), W("bob", "chaingun", 846, 2, 11, 12, 4, 462),
  W("alice", "combat armor", 0, 0, null, 21, 27, 0), W("bob", "combat armor", 0, 0, null, 27, 21, 0),
  W("alice", "adrenaline", 0, 0, null, 5, 3, 0), W("bob", "adrenaline", 0, 0, null, 3, 5, 0),
];
const zeroRow = duel.concat([W("alice", "bfg", 0, 0, 0, 0, 0, 0), W("bob", "bfg", 0, 0, 0, 0, 0, 0)]);
const team = duel.concat([
  W("carol", "railgun", 1200, 5, 30, 6, 4, 400), W("dave", "railgun", 700, 3, 22, 5, 6, 200),
  W("carol", "combat armor", 0, 0, null, 10, 20, 0), W("dave", "combat armor", 0, 0, null, 8, 22, 0),
]);

let fails = 0;
const t = (n, c, x = "") => { console.log(`${c ? "ok  " : "FAIL"} ${n} ${x}`); if (!c) fails++; };

Q.WST.items = true; Q.WST.unused = false; Q.WST.received = false;
const m1 = Q.weaponModel(duel);
t("модель: 2 игрока", m1.names.length === 2);
t("модель: оружие отделено от предметов",
  m1.weapons.every(w => !/armor|adrenaline/.test(w.name)) && m1.items.length === 2,
  `weapons=${m1.weapons.length} items=${m1.items.length}`);
t("модель: сортировка по урону", m1.weapons[0].name === "railgun" && m1.weapons[1].name === "rocket launcher");
t("модель: доля урона считается от суммы матча",
  m1.weapons[0].share === Math.round(100 * 2900 / m1.grand), `rail ${m1.weapons[0].share}%`);

const h1 = Q.renderWeapons(duel);
t("1×1 → зеркальный режим", h1.includes('class="wduel"') && !h1.includes("wmatrix"));
t("1×1: строки оружия есть", (h1.match(/class="wrow"/g) || []).length === 3,
  (h1.match(/class="wrow"/g) || []).length + " строк");
t("1×1: победитель строки помечен", /wside right win/.test(h1) && /wside left win/.test(h1));
const hz0 = Q.renderWeapons(zeroRow);
t("неиспользованный ствол скрыт по умолчанию", !/bfg/.test(hz0));
Q.WST.unused = true;
const hz1 = Q.renderWeapons(zeroRow);
t("чип «неиспользованное» показывает его с пустым треком",
  /bfg/.test(hz1) && (hz1.match(/<i style="width:0%"/g) || []).length >= 2,
  "width:0% x" + (hz1.match(/<i style="width:0%"/g) || []).length);
Q.WST.unused = false;
t("1×1: предметы показаны (взял/всего)", h1.includes('class="irow"') && /21<\/b><span class="mut num">\/48/.test(h1));
t("1×1: без undefined/NaN", !/undefined|NaN|\[object/.test(h1));

const h2 = Q.renderWeapons(team);
t("4 игрока → матрица", h2.includes("wmatrix") && !h2.includes('class="wduel"'));
t("матрица: колонка на каждого", (h2.match(/<th[^>]*title=/g) || []).length >= 4);
t("матрица: предметы компактом (взял/всего %)", /\/\d+ \d+%/.test(h2) && !h2.includes("упущено</span>"));
t("матрица: тултип ячейки сdamage/frags/acc", /title="alice: [^"]*урон/.test(h2));
t("матрица: строка итога", h2.includes("wtot"));

Q.WST.received = true;
const h3 = Q.renderWeapons(duel);
t("чип «получено» добавляет строку", h3.includes("wrecv") || h3.includes(" ↤"));
Q.WST.received = false; Q.WST.items = false;
const h4 = Q.renderWeapons(duel);
t("чип «предметы» выключает блок", !h4.includes('class="irow"'));
Q.WST.items = true;

const h5 = Q.renderWeapons([]);
t("пустой набор → аккуратная заглушка", h5.includes(Q.I18N.ru["w.empty"]));

console.log(fails ? `\n${fails} проблем` : "\nвиджет оружия корректен в обоих режимах");
process.exit(fails ? 1 : 0);

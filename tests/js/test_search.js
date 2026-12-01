// Юнит-тесты фильтрации (тот же код, что использует живой поиск на месте).
const fs = require("fs"), path = require("path"), vm = require("vm");
const ROOT = path.resolve(__dirname, "../../web");
const API = path.resolve(__dirname, "fixtures/api");
const el = () => ({ value: "", textContent: "", href: "", addEventListener() {},
                    classList: { add() {}, remove() {} } });
const sb = {
  console, URL, URLSearchParams, Math, Date, Intl, JSON, Promise, isNaN, parseFloat, Number,
  String, Object, Array, Set, RegExp, Error, setTimeout, clearTimeout,
  location: { href: "http://fixtures.test/", hash: "#/" },
  window: { addEventListener() {}, scrollTo() {} }, history: { replaceState() {} },
  document: { documentElement: { lang: "", dataset: {} }, addEventListener() {},
              getElementById: el, querySelectorAll: () => [], querySelector: el },
  localStorage: { getItem: () => "en", setItem() {} }, matchMedia: () => ({ matches: false }),
  navigator: { language: "en" }, fetch: () => Promise.reject(new Error("не нужен")),
};
sb.globalThis = sb; vm.createContext(sb);
vm.runInContext(fs.readFileSync(path.join(ROOT, "app.js"), "utf8"), sb);
const Q = sb.__q2;
const rows = JSON.parse(fs.readFileSync(path.join(API, "monthly",
  fs.readdirSync(path.join(API, "monthly"))[0]), "utf8")).matches;
let fails = 0;
const t = (n, c, x = "") => { console.log(`${c ? "ok  " : "FAIL"} ${n} ${x}`); if (!c) fails++; };

const subset = Q.filterRows(rows, "alice", "", "");
t("фильтр по нику даёт подмножество", subset.length > 0 && subset.length < rows.length,
  `${subset.length}/${rows.length}`);
t("свежие сверху", subset.every((m, i, a) => !i || a[i - 1].ts_start >= m.ts_start));
t("исходный массив не мутируется", rows.length === JSON.parse(fs.readFileSync(path.join(API, "monthly",
  fs.readdirSync(path.join(API, "monthly"))[0]), "utf8")).matches.length);
t("регистронезависимость", Q.filterRows(rows, "ALICE", "", "").length === subset.length);
t("фильтр по карте", Q.filterRows(rows, "", "fakearena", "").every(m => m.map === "fakearena"));
t("фильтр по статусу", Q.filterRows(rows, "", "", "canceled").every(m => m.status === "canceled"));
t("поиск по ключу матча", Q.filterRows(rows, "20260101-100000", "", "").length === 1);
const pls = JSON.parse(fs.readFileSync(path.join(API, "players.json"), "utf8")).players;
t("filterPlayers", Q.filterPlayers(pls, "bo").every(p => /bo/i.test(p.nick)));
t("пустой запрос не фильтрует", Q.filterRows(rows, "", "", "").length === rows.length);
console.log(fails ? `\n${fails} проблем` : "\nпоиск/фильтры корректны");
process.exit(fails ? 1 : 0);

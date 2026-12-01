// Рендер-тест SPA на синтетических фикстурах api/ (tests/make_api_fixtures.py).
// Проверяет: все ключи перевода есть в обоих словарях, вью рендерятся без undefined/NaN,
// в EN-выводе нет кириллицы, ключевые строки интерфейса на месте.
const fs = require("fs"), path = require("path"), vm = require("vm");
const ROOT = path.resolve(__dirname, "../../web");
const API = path.resolve(__dirname, "fixtures/api");
const src = fs.readFileSync(path.join(ROOT, "app.js"), "utf8");

const keys = [...new Set([...src.matchAll(/\bt\(\s*"([a-z0-9.]+)"\s*\)/g)].map(m => m[1]))];
let fails = 0;

function load(lang) {
  const store = { q2lang: lang, q2theme: "dark" };
  const el = () => ({ value: "", textContent: "", href: "", placeholder: "",
                     addEventListener() {}, classList: { add() {}, remove() {} } });
  const sb = {
    console, URL, URLSearchParams, Math, Date, Intl, JSON, Promise, isNaN, parseFloat,
    Number, String, Object, Array, Set, RegExp, Error, setTimeout, clearTimeout,
    location: { href: "http://fixtures.test/stats/", hash: "#/" },
    window: { addEventListener() {}, scrollTo() {} },
    history: { replaceState() {} },
    document: { documentElement: { lang: "", dataset: {} }, addEventListener() {},
                getElementById: el, querySelectorAll: () => [], querySelector: el },
    localStorage: { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = v; } },
    matchMedia: () => ({ matches: false }), navigator: { language: "xx" },
    fetch: url => {
      const rel = String(url).replace(/^.*\/api\//, "");
      const p = path.join(API, decodeURIComponent(rel));
      return Promise.resolve(fs.existsSync(p)
        ? { ok: true, status: 200, text: () => Promise.resolve(fs.readFileSync(p, "utf8")) }
        : { ok: false, status: 404 });
    },
  };
  sb.globalThis = sb;
  vm.createContext(sb);
  vm.runInContext(src, sb);
  return sb.__q2;
}

(async () => {
  const Q0 = load("en");
  for (const k of keys) for (const l of ["ru", "en"])
    if (!(k in Q0.I18N[l])) { console.log(`FAIL ключ «${k}» нет в словаре ${l}`); fails++; }
  console.log(`${keys.length} ключей UI проверены в ru и en`);

  const sum = JSON.parse(fs.readFileSync(path.join(API, "summary.json"), "utf8"));
  const key = sum.recent[0].key, slug = sum.ladder[0].slug, mo = sum.recent[0].ts_start.slice(0, 7);
  const need = {
    ru: ["Матчи", "Лестница", "сыгран", "скачать демку"],
    en: ["Matches", "Ladder", "finished", "download demo"],
  };
  // ярлыки навбара живут в статичном HTML (applyChrome) — проверяем словарь напрямую
  for (const [l, words] of [["ru", ["обзор", "матчи", "игроки"]], ["en", ["overview", "matches", "players"]]])
    for (const w of words) {
      const vals = Object.values(Q0.I18N[l]);
      if (!vals.includes(w)) { console.log(`FAIL ${l}: nav-строка «${w}» отсутствует`); fails++; }
    }

  for (const lang of ["ru", "en"]) {
    const Q = load(lang); Q.setLang(lang);
    const views = {
      home: await Q.viewHome(),
      matches: await Q.viewMatches(new URLSearchParams("month=" + mo)),
      match: await Q.viewMatch(key),
      players: await Q.viewPlayers(new URLSearchParams("sort=winrate")),
      player: await Q.viewPlayer(slug),
    };
    const joined = Object.values(views).join("\n");
    for (const [name, html] of Object.entries(views)) {
      const undef = /undefined|NaN|\[object Object\]/.test(html);
      const rawKey = /[">](nav|sec|th|kpi|m|p|sub|f|ago)\.[a-z]/.test(html);
      const cyr = lang === "en" && /[а-я]{3,}/.test(html);
      if (undef || rawKey || cyr) { fails++; console.log(`FAIL ${lang}/${name}${undef ? " undefined" : ""}${rawKey ? " сырой ключ" : ""}${cyr ? " кириллица" : ""}`); }
      else console.log(`ok   ${lang}/${name} (${html.length} B)`);
    }
    for (const w of need[lang])
      if (!joined.includes(w)) { console.log(`FAIL ${lang}: строка «${w}» не найдена`); fails++; }
  }

  const Q = load("en");
  const ago = Q.fmtAgo(new Date(Date.now() - 45 * 60e3).toISOString().slice(0, 19).replace("T", " "));
  if (!/45 min ago/.test(ago)) { console.log("FAIL fmtAgo: " + ago); fails++; }
  else console.log("ok   fmtAgo EN: " + ago);

  console.log(fails ? `\n${fails} проблем` : "\nлокализация и рендер чистые");
  process.exit(fails ? 1 : 0);
})();

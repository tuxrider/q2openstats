/* OpenTDM stats — SPA без сборки и зависимостей. Данные: статические api/*.json (build_static.py).
   UI двухъязычный (RU/EN), язык хранится в localStorage, поиск фильтрует список на месте. */
(() => {
"use strict";

const API = new URL("api/", location.href).href;

/* ============================================================ i18n */
const I18N = {
  ru: {
    "nav.home": "обзор", "nav.matches": "матчи", "nav.players": "игроки",
    "search.ph": "ник, карта, ключ матча…", "skip": "к содержимому",
    "brand.sub": "результаты · PING",
    "foot.src": "данные: демки MVD2 + console-log", "foot.demos": "список демок",
    "foot.link": "ссылка на эту страницу", "foot.updated": "обновлено",
    "err.title": "не загрузилось", "err.body": "обнови страницу; если не помогло — проверь, что отдаётся",
    "noscript": "Для этой страницы нужен JavaScript: данные лежат в api/*.json и подгружаются на клиенте.",
    "kpi.matches": "матчей", "kpi.players": "игроков", "kpi.frags": "убийств", "kpi.events": "событий входа",
    "kpi.aborted": "обрванных демок", "kpi.uniq": "уникальных ников", "kpi.hist": "за всю историю",
    "kpi.renames": "смен ника",
    "sec.activity": "Активность по месяцам", "sec.weapons": "Оружие", "sec.recent": "Последние матчи",
    "sec.ladder": "Лестница", "sec.maps": "Карты", "sec.players": "Игроки", "sec.frags": "Лента фрагов",
    "sec.h2h": "Очные встречи", "sec.last": "Последние матчи", "sec.all": "все матчи", "sec.allp": "все",
    "th.player": "игрок", "th.matches": "матчи", "th.wins": "победы", "th.wr": "wr%", "th.kd": "k/d",
    "th.kills": "убийств", "th.deaths": "смертей", "th.dmg": "урон", "th.best": "лучший", "th.map": "карта",
    "th.avg": "среднее фрагов", "th.date": "дата", "th.outcome": "исход", "th.score": "счёт", "th.team": "команда",
    "th.kds": "k/d/s", "th.ot": "тк", "th.sui": "суи", "th.weapon": "оружие", "th.dealt": "нанесено",
    "th.pick": "поднято", "th.acc": "точность", "th.games": "игр",
    "h.matches": "Матчи", "h.players": "Игроки",
    "sub.players": "никей", "sub.byquery": "по запросу", "sub.sort": "сортировка",
    "f.all": "все статусы", "f.finished": "сыграны", "f.forfeit": "форфейт", "f.canceled": "отменены",
    "f.aborted": "обрваны", "f.months": "месяц", "f.map": "карта", "f.q": "поиск", "f.oldest": "← самый старый месяц",
    "empty.rows": "матчей нет", "empty.noWeapon": "нет данных по оружию (есть только в демках)",
    "m.demo": "скачать демку", "m.nodemo": "демо недоступна", "m.demomissing": "демо нет",
    "m.duration": "идёт", "m.limit": "лимит", "m.verified": "сверено",
    "m.src.both": "демка+лог", "m.src.demo": "из демки", "m.src.log": "из лога",
    "m.lost": "Демка этого матча не сохранилась — запись не найдена в demos/.",
    "p.winrate": "winrate", "p.dmgdealt": "урон нанесён", "p.dmgrecv": "получено", "p.best": "лучший счёт",
    "p.aliases": "другие ники этого игрока:", "p.lastact": "последняя активность", "p.tk": "тимвкилов",
    "p.noTK": "без тимвкилов", "self": "сам", "suicide": "суи", "ago.now": "только что",
    "ago.min": "мин назад", "ago.hour": "ч назад", "ago.day": "дн назад",
    "copied": "ссылка скопирована", "copyfail": "не вышло: скопируй адрес из строки",
    "nope": "такой страницы нет",
    "pl.matches": ["матч", "матча", "матчей"], "pl.shown": ["показан", "показано", "показано"],
  },
  en: {
    "nav.home": "overview", "nav.matches": "matches", "nav.players": "players",
    "search.ph": "nick, map, match key…", "skip": "skip to content",
    "brand.sub": "results · PING",
    "foot.src": "data: MVD2 demos + console-log", "foot.demos": "demo list",
    "foot.link": "link to this page", "foot.updated": "updated",
    "err.title": "failed to load", "err.body": "reload the page; if it persists check that this URL works:",
    "noscript": "This page needs JavaScript: data lives in api/*.json and is fetched on the client.",
    "kpi.matches": "matches", "kpi.players": "players", "kpi.frags": "frags", "kpi.events": "sign-in events",
    "kpi.aborted": "aborted demos", "kpi.uniq": "unique nicks", "kpi.hist": "all-time",
    "kpi.renames": "nick changes",
    "sec.activity": "Activity by month", "sec.weapons": "Weapons", "sec.recent": "Recent matches",
    "sec.ladder": "Ladder", "sec.maps": "Maps", "sec.players": "Players", "sec.frags": "Frag feed",
    "sec.h2h": "Head to head", "sec.last": "Recent matches", "sec.all": "all matches", "sec.allp": "all",
    "th.player": "player", "th.matches": "gp", "th.wins": "wins", "th.wr": "wr%", "th.kd": "k/d",
    "th.kills": "kills", "th.deaths": "deaths", "th.dmg": "damage", "th.best": "best", "th.map": "map",
    "th.avg": "avg frags", "th.date": "date", "th.outcome": "outcome", "th.score": "score", "th.team": "team",
    "th.kds": "k/d/s", "th.ot": "tk", "th.sui": "sui", "th.weapon": "weapon", "th.dealt": "dealt",
    "th.pick": "picked", "th.acc": "accuracy", "th.games": "games",
    "h.matches": "Matches", "h.players": "Players",
    "sub.players": "nicks", "sub.byquery": "matching", "sub.sort": "sorted by",
    "f.all": "all statuses", "f.finished": "finished", "f.forfeit": "forfeit", "f.canceled": "canceled",
    "f.aborted": "aborted", "f.months": "month", "f.map": "map", "f.q": "search", "f.oldest": "← oldest month",
    "empty.rows": "no matches", "empty.noWeapon": "no weapon data (demos only)",
    "m.demo": "download demo", "m.nodemo": "demo unavailable", "m.demomissing": "no demo",
    "m.duration": "length", "m.limit": "limit", "m.verified": "verified",
    "m.src.both": "demo+log", "m.src.demo": "from demo", "m.src.log": "from log",
    "m.lost": "The demo of this match was not kept — no file found in demos/.",
    "p.winrate": "winrate", "p.dmgdealt": "damage dealt", "p.dmgrecv": "received", "p.best": "best score",
    "p.aliases": "other nicks of this player:", "p.lastact": "last activity", "p.tk": "team kills",
    "p.noTK": "no team kills", "self": "self", "suicide": "sui", "ago.now": "just now",
    "ago.min": "min ago", "ago.hour": "h ago", "ago.day": "d ago",
    "copied": "link copied", "copyfail": "could not copy: use the address bar",
    "nope": "no such page",
    "pl.matches": ["match", "matches", "matches"], "pl.shown": ["shown", "shown", "shown"],
  },
};
const STATUS = {
  ru: { finished: ["ok", "сыгран"], forfeit: ["acc", "форфейт"], canceled: ["bad", "отменён"],
        aborted: ["", "обрван"], finished_no_winner: ["", "без победителя"], unknown: ["", "нет данных"] },
  en: { finished: ["ok", "finished"], forfeit: ["acc", "forfeit"], canceled: ["bad", "canceled"],
        aborted: ["", "aborted"], finished_no_winner: ["", "no winner"], unknown: ["", "no data"] },
};

let lang = localStorage.getItem("q2lang") || (String(navigator.language || "").toLowerCase().startsWith("ru") ? "ru" : "en");
if (!I18N[lang]) lang = "ru";
const t = (k) => (I18N[lang][k] != null ? I18N[lang][k] : (I18N.ru[k] != null ? I18N.ru[k] : k));
const L = () => (lang === "ru" ? "ru-RU" : "en-GB");
function plural(n, key) {
  const f = t(key);
  if (!Array.isArray(f)) return `${n} ${f}`;
  if (lang === "ru") {
    const m10 = n % 10, m100 = n % 100;
    const i = m10 === 1 && m100 !== 11 ? 0 : (m10 >= 2 && m10 <= 4 && (m100 < 10 || m100 >= 20)) ? 1 : 2;
    return `${n} ${f[i]}`;
  }
  return `${n} ${f[n === 1 ? 0 : 1]}`;
}

/* ============================================================ utilities */
const ESCM = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ESCM[c]);
const num = (n) => (n == null || isNaN(n) ? "—" : Number(n).toLocaleString(L()));
const parseTs = (s) => (s ? new Date(String(s).replace(" ", "T") + "Z") : null);
const TZ = () => Intl.DateTimeFormat().resolvedOptions().timeZone;
const fmtDay = (s) => { const d = parseTs(s); return d ? d.toLocaleDateString(L(), { day: "2-digit", month: "short", timeZone: TZ() }) : "—"; };
const fmtTime = (s) => { const d = parseTs(s); return d ? d.toLocaleTimeString(L(), { hour: "2-digit", minute: "2-digit", timeZone: TZ() }) : ""; };
const fmtDur = (sec) => {
  if (sec == null || isNaN(sec) || sec < 0) return "—";
  return `${Math.floor(sec / 60)}:${String(Math.round(sec % 60)).padStart(2, "0")}`;
};
const fmtAgo = (s) => {
  const d = parseTs(s); if (!d) return "—";
  const sec = (Date.now() - d.getTime()) / 1000;
  if (sec < 0) return "—";
  if (sec < 90) return lang === "ru" ? "только что" : "just now";
  if (sec < 5400) return `${Math.round(sec / 60)} ${t("ago.min")}`;
  if (sec < 172800) return `${Math.round(sec / 3600)} ${t("ago.hour")}`;
  return `${Math.round(sec / 86400)} ${t("ago.day")}`;
};
const initials = (nick) => (nick || "?").trim()[0] || "?";
const isTeam = (m) => m.mode === "team" || ["Hometeam", "Visitors"].includes(m.winner_nick);
const badge = (st) => {
  const map = STATUS[lang] || STATUS.ru;
  const [cls, txt] = map[st] || ["", st || "—"];
  return `<span class="${("badge " + cls).trim()}">${esc(txt)}</span>`;
};
const hash = () => location.hash.replace(/^#\/?/, "");
const go = (h) => { location.hash = h; };

/* ============================================================ data */
const memo = new Map();
async function getJSON(rel) {
  const url = API + rel.replace(/^\/+/, "");
  if (memo.has(url)) return memo.get(url);
  const p = fetch(url, { cache: "no-cache" }).then((r) => {
    if (!r.ok) { memo.delete(url); throw new Error(r.status + " " + url); }
    return r.text().then(JSON.parse);
  }).catch((e) => { memo.delete(url); throw e; });
  memo.set(url, p);
  return p;
}
const summary = () => getJSON("summary.json");
const playersIdx = () => getJSON("players.json");
const matchCard = (k) => getJSON("match/" + encodeURIComponent(k) + ".json");
const playerCard = (s) => getJSON("player/" + encodeURIComponent(s) + ".json");
const monthFile = (mo) => getJSON("monthly/" + mo + ".json");

/* ============================================================ bits */
const kpi = (v, l, sub) => `<div class="card kpi"><b>${esc(v)}</b><span>${esc(l)}</span>${sub ? `<i>${esc(sub)}</i>` : ""}</div>`;
const bar = (v, max, cls) => `<span class="bar ${cls || ""}"><i style="width:${max > 0 ? Math.max(3, Math.round(v / max * 100)) : 0}%"></i></span>`;
const head = (title, sub, extra) =>
  `<div class="page-head"><div><h1>${title}</h1>${sub ? `<p>${sub}</p>` : ""}</div><div class="grow"></div>${extra || ""}</div>`;
const errBox = (e) => `<div class="card"><div class="bd"><b>${esc(t("err.title"))}</b>
  <p class="mut">${esc(e && e.message || e)}<br>${esc(t("err.body"))} <code>${esc(API)}summary.json</code>.</p></div></div>`;
const empty = (x) => `<div class="empty">${esc(x)}</div>`;

function applyChrome() {
  document.documentElement.lang = lang;
  document.title = lang === "ru" ? "OpenTDM · статистика матчей" : "OpenTDM · match stats";
  document.querySelectorAll("#nav a").forEach((a) => { a.textContent = t("nav." + (a.getAttribute("data-tab") || "home")); });
  document.querySelector(".brand-txt i").textContent = t("brand.sub");
  document.getElementById("q").placeholder = t("search.ph");
  document.querySelector(".skip").textContent = t("skip");
  document.getElementById("foot-src").textContent = t("foot.src");
  const fd = document.getElementById("foot-demos");
  if (fd) { fd.textContent = t("foot.demos");
    // ссылка работает и в старой раскладке (стата на /stats/), и в новой (стата на /)
    fd.href = location.pathname.indexOf("/stats/") === 0 ? "/" : "/demos/"; }
  document.getElementById("copylink").textContent = t("foot.link");
  const b = document.getElementById("lang");
  if (b) b.textContent = lang === "ru" ? "EN" : "RU";
}
function markActive(name) {
  document.querySelectorAll("#nav a").forEach((a) => {
    const tab = a.getAttribute("data-tab");
    if ((tab === "" && name === "home") || (tab && tab === name)) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
}
function footInfo(s) {
  const el = document.getElementById("foot-gen");
  if (el && s) el.textContent = t("foot.updated") + " " + fmtAgo(s.generated);
}

/* ============================================================ rows */
const matchRows = (rows) => rows.map((m) => {
  const shown = m.status === "finished" || m.status === "forfeit";
  return `<div class="mrow" data-href="#/match/${esc(m.key)}">
    <div class="mdate">${fmtDay(m.ts_start)}<br>${fmtTime(m.ts_start)}</div>
    <div>
      <div class="mtitle"><b>${esc(m.winner_nick || "—")}</b>
        <span class="map">${esc(m.map || "?")}</span>${badge(m.status)}
        ${m.overtime ? '<span class="badge acc">ot</span>' : ""}
        ${m.demo_name ? "" : `<span class="badge">${esc(t("m.demomissing"))}</span>`}
      </div>
      <div class="mpl">${(m.players || []).slice(0, 6).map((p) => `<span>${esc(p.nick)} <b class="num">${p.score == null ? "?" : p.score}</b></span>`).join("<span>·</span>")}</div>
    </div>
    <div class="right"><div class="msc">${shown && m.score_a != null
      ? `<span class="w">${m.score_a}</span><span class="l"> : ${m.score_b}</span>` : ""}</div>
      <div class="mdate">${m.duration_s ? fmtDur(m.duration_s) : ""}</div></div>
  </div>`;
}).join("") || empty(t("empty.rows"));

/* ============================================================ view: overview */
async function viewHome() {
  const s = await summary(); footInfo(s);
  const tt = s.totals, mx = Math.max(...s.months.map((m) => m.matches), 1);
  const wmax = Math.max(...s.weapons.map((w) => w.frags), 1);
  const lmax = Math.max(...s.ladder.map((p) => p.matches), 1);
  return head("OpenTDM", `${plural(tt.matches, "pl.matches")} · ${num(tt.players)} ${t("kpi.players")} · ${s.months[0].month} → ${s.months[s.months.length - 1].month}`) +
    `<div class="grid g4">
      ${kpi(num(tt.matches), t("kpi.matches"), `${num(tt.demos_recorded - tt.matches)} ${t("kpi.aborted")}`)}
      ${kpi(num(tt.players), t("kpi.players"), t("kpi.uniq"))}
      ${kpi(num(tt.frags), t("kpi.frags"), t("kpi.hist"))}
      ${kpi(num(tt.identity_events), t("kpi.events"), `${num(tt.name_changes)} ${t("kpi.renames")}`)}
     </div>
     <div class="two" style="margin-top:14px">
      <section class="card"><div class="hd"><h2>${esc(t("sec.activity"))}</h2><span class="grow"></span>
        <a class="quiet" href="#/matches">${esc(t("sec.all"))} →</a></div>
        <div class="bd"><div class="barlist">${s.months.map((m) => `<div class="row"><span class="mut">${esc(m.month)}</span>${bar(m.matches, mx)}<span class="n">${num(m.matches)}</span></div>`).join("")}</div></div>
      </section>
      <section class="card"><div class="hd"><h2>${esc(t("sec.weapons"))}</h2></div>
        <div class="bd"><div class="barlist">${s.weapons.slice(0, 8).map((w) => `<div class="row"><span>${esc(w.weapon)}</span>${bar(w.frags, wmax, "blue")}<span class="n">${num(w.frags)}</span></div>`).join("")}</div></div>
      </section>
     </div>
     <div class="two" style="margin-top:14px">
      <section class="card"><div class="hd"><h2>${esc(t("sec.recent"))}</h2><span class="grow"></span><a class="quiet" href="#/matches">→</a></div>
        <div class="bd tight">${matchRows(s.recent)}</div></section>
      <section class="card"><div class="hd"><h2>${esc(t("sec.ladder"))}</h2><span class="grow"></span><a class="quiet" href="#/players">${esc(t("sec.allp"))} →</a></div>
        <div class="bd tight"><table class="tbl"><thead><tr><th>${esc(t("th.player"))}</th><th>${esc(t("th.matches"))}</th><th>${esc(t("th.wins"))}</th><th></th></tr></thead>
        <tbody>${s.ladder.slice(0, 10).map((p) => `<tr class="click" data-href="#/player/${esc(p.slug)}">
          <td><span class="who"><span class="avatar">${esc(initials(p.nick))}</span>${esc(p.nick)}</span></td>
          <td class="r">${p.matches}</td><td class="r">${p.wins}</td><td style="width:90px">${bar(p.matches, lmax)}</td></tr>`).join("")}</tbody></table></div></section>
     </div>
     <p class="sect-title">${esc(t("sec.maps"))}</p>
     <section class="card"><div class="bd tight"><table class="tbl"><thead><tr>
       <th>${esc(t("th.map"))}</th><th>${esc(t("th.matches"))}</th><th>${esc(t("th.avg"))}</th><th style="width:40%"></th></tr></thead>
       <tbody>${s.maps.map((m) => `<tr class="click" data-href="#/matches?map=${esc(m.map)}">
        <td>${esc(m.map)}</td><td class="r">${num(m.matches)}</td><td class="r">${m.avg_frags}</td>
        <td class="w-left">${bar(m.matches, Math.max(...s.maps.map((x) => x.matches), 1))}</td></tr>`).join("")}</tbody></table></div></section>`;
}

/* ============================================================ view: matches */
async function viewMatches(params) {
  const s = await summary(); footInfo(s);
  const months = s.months.map((m) => m.month).reverse();
  const mo = params.get("month") || months[0];
  const mapF = params.get("map") || "", stF = params.get("status") || "";
  const q = (params.get("q") || "").trim();
  const data = await monthFile(mo);
  SEARCH.last = data.matches;

  return head(t("h.matches"), `<span id="mcount">${filterNote(data.matches, q, mapF, stF, data.count)}</span> · ${esc(mo)}`) +
    `<div class="card"><div class="bd">
      <div class="chips">${months.map((m) => `<button class="chip" data-set="month" data-v="${esc(m)}" aria-pressed="${m === mo}">${esc(m)}</button>`).join("")}</div>
      <div class="chips" style="margin-top:9px">
        ${[["", t("f.all")], ["finished", t("f.finished")], ["forfeit", t("f.forfeit")], ["canceled", t("f.canceled")], ["aborted", t("f.aborted")]]
          .map(([v, l]) => `<button class="chip" data-set="status" data-v="${v}" aria-pressed="${v === stF}">${esc(l)}</button>`).join("")}
        ${mapF ? `<button class="chip" data-set="map" data-v="" aria-pressed="true">${t("f.map")}: ${esc(mapF)} ✕</button>` : ""}
      </div></div></div>
    <p class="sect-title">${esc(mo)}</p>
    <section class="card"><div class="bd tight" id="mlist">${matchRows(filterRows(data.matches, q, mapF, stF))}</div>
      <div class="center" style="padding:10px"><a class="quiet" href="#/matches?month=${esc(months[months.length - 1])}${q ? "&q=" + encodeURIComponent(q) : ""}">${esc(t("f.oldest"))}</a></div>
    </section>`;
}
function filterRows(rows, q, mapF, stF) {
  const ql = q.toLowerCase();
  return rows.slice().sort((a, b) => (a.ts_start < b.ts_start ? 1 : a.ts_start > b.ts_start ? -1 : 0))
    .filter((m) => (!mapF || m.map === mapF) && (!stF || m.status === stF) &&
      (!ql || (m.winner_nick || "").toLowerCase().includes(ql) || (m.key || "").toLowerCase().includes(ql) ||
       (m.map || "").toLowerCase().includes(ql) || (m.players || []).some((p) => (p.nick || "").toLowerCase().includes(ql))));
}
function filterNote(rows, q, mapF, stF, total) {
  return `${filterRows(rows, q, mapF, stF).length} / ${total}`;
}

/* ============================================================ view: match */
async function viewMatch(key) {
  const d = await matchCard(key);
  const m = d.match, pl = d.players || [], fr = d.frags || [], wp = d.weapons || [];
  const teams = [...new Set(pl.map((p) => p.team).filter(Boolean))];
  const start = parseTs(m.ts_start);
  const maxDmg = Math.max(...pl.map((p) => p.dmg_dealt || 0), 1);
  const sides = isTeam(m)
    ? [["Hometeam", m.score_a], ["Visitors", m.score_b]].map(([n, v]) =>
        `<div class="score-side ${m.winner_nick === n ? "win" : "loss"}"><div class="pt">${v == null ? "—" : v}</div><div class="nm">${esc(n)}</div></div>`)
    : pl.slice().sort((a, b) => (b.score || 0) - (a.score || 0)).slice(0, 2).map((p) =>
        `<div class="score-side ${!m.winner_nick || p.nick === m.winner_nick ? "win" : "loss"}">
           <div class="pt">${p.score == null ? "—" : p.score}</div>
           <div class="nm"><a href="#/player/${esc(p.slug)}">${esc(p.nick)}</a></div></div>`);
  const agg = {};
  wp.forEach((w) => {
    const k = w.nick + "\u0000" + w.weapon;
    const o = agg[k] = agg[k] || { nick: w.nick, weapon: w.weapon, kills: 0, dealt: 0, pick: 0, hits: 0, n: 0 };
    ["kills", "dealt", "pick"].forEach((f) => { const v = +w[f]; if (!isNaN(v)) o[f] += v; });
    const a = parseFloat(w.acc); if (!isNaN(a)) { o.hits += a; o.n++; }
  });
  const srcBadge = m.src_demo && m.src_log ? t("m.src.both") : m.src_demo ? t("m.src.demo") : t("m.src.log");

  return head(`<a class="quiet" href="#/matches">${esc(t("h.matches"))}</a> / <span class="num">${esc(m.key)}</span>`,
              esc(m.level_name || ""),
              `<div class="grow"></div>${m.demo_url ? `<a class="btn pri" href="${esc(m.demo_url)}" download>
                 <svg viewBox="0 0 24 24"><path d="M12 3v12m0 0l-4-4m4 4l4-4M4 21h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
                 ${esc(t("m.demo"))}</a>` : `<span class="badge">${esc(t("m.nodemo"))}</span>`}`) +
    `<section class="card"><div class="score-panel">
      <div class="score-top">${sides.join('<div class="score-vs">vs</div>')}</div>
      <div class="kv"><span>${fmtDay(m.ts_start)}, ${fmtTime(m.ts_start)}</span>
        ${m.duration_s ? `<span>${t("m.duration")} <b>${fmtDur(m.duration_s)}</b></span>` : ""}
        <span>${t("th.map")} <b>${esc(m.map || "?")}</b></span>
        ${m.mode ? `<span>${t("th.outcome")} <b>${esc(m.mode)}</b></span>` : ""}
        ${m.timelimit_min ? `<span>${t("m.limit")} <b>${m.timelimit_min}</b></span>` : ""}
        ${m.overtime ? `<span><b>OT</b></span>` : ""}${badge(m.status)}
        ${m.verify === "ok" ? `<span class="badge ok">${esc(t("m.verified"))}</span>` : ""}
        <span class="badge">${esc(srcBadge)}</span></div>
      ${m.reason ? `<div class="center mut" style="font-size:12.5px">${esc(m.reason)}</div>` : ""}
    </div></section>
    <p class="sect-title">${esc(t("sec.players"))}</p>
    <section class="card"><div class="bd tight"><table class="tbl"><thead><tr>
      <th>${esc(t("th.player"))}</th>${teams.length ? `<th>${esc(t("th.team"))}</th>` : ""}
      <th>${esc(t("th.kills"))}</th><th>${esc(t("th.deaths"))}</th><th>${esc(t("th.sui"))}</th>
      <th>${esc(t("th.ot"))}</th><th>${esc(t("th.score"))}</th><th>${esc(t("th.dmg"))}</th><th style="width:14%"></th></tr></thead>
      <tbody>${pl.map((p) => `<tr class="click" data-href="#/player/${esc(p.slug)}">
        <td><span class="who"><span class="avatar">${esc(initials(p.nick))}</span><b>${esc(p.nick)}</b>${p.captain ? "©" : ""}</span></td>
        ${teams.length ? `<td class="mut">${esc(p.team || "—")}</td>` : ""}
        <td class="r">${p.kills ?? "—"}</td><td class="r">${p.deaths ?? "—"}</td><td class="r">${p.suicides ?? "—"}</td>
        <td class="r">${p.teamkills ?? "—"}</td><td class="r"><b>${p.score ?? "—"}</b></td>
        <td class="r">${num(p.dmg_dealt)}</td><td class="w-left">${bar(p.dmg_dealt || 0, maxDmg)}</td></tr>`).join("")}</tbody></table></div></section>
    ${Object.keys(agg).length ? `<p class="sect-title">${esc(t("sec.weapons"))}</p>
      <section class="card"><div class="bd tight"><div class="scroll-x"><table class="tbl"><thead><tr>
        <th>${esc(t("th.player"))}</th><th>${esc(t("th.weapon"))}</th><th>${esc(t("th.kills"))}</th>
        <th>${esc(t("th.dealt"))}</th><th>${esc(t("th.pick"))}</th><th>${esc(t("th.acc"))}</th><th style="width:16%"></th></tr></thead>
        <tbody>${Object.values(agg).sort((a, b) => b.dealt - a.dealt).map((w) => {
          const acc = w.n ? Math.round(w.hits / w.n) : null;
          return `<tr><td class="mut">${esc(w.nick)}</td><td>${esc(w.weapon)}</td><td class="r">${w.kills || "—"}</td>
            <td class="r">${num(w.dealt)}</td><td class="r">${w.pick || "—"}</td>
            <td class="r">${acc == null ? "—" : acc + "%"}</td><td class="w-left">${bar(acc || 0, 100, "blue")}</td></tr>`;
        }).join("")}</tbody></table></div></div></section>` : ""}
    ${fr.length ? `<p class="sect-title">${esc(t("sec.frags"))} <span class="mut">(${fr.length})</span></p>
      <section class="card"><div class="bd tight timeline">
        ${fr.map((f, i) => {
          const tme = parseTs(f.ts);
          const off = tme && start ? fmtDur((tme - start) / 1000) : (tme ? "" : `#${i + 1}`);
          return `<div class="tl ${f.suicide ? "sui" : ""}"><span class="t">${esc(off)}</span>
            <span class="k right">${f.suicide ? "" : esc(f.killer || "?")}</span>
            <span class="wp">${esc(f.suicide ? t("suicide") : (f.weapon || "·"))}</span>
            <span class="v">${esc(f.victim)}${f.suicide ? ` (${t("self")})` : ""}</span></div>`;
        }).join("")}</div></section>` : ""}
    ${m.demo_exists === 0 ? `<div class="card" style="margin-top:14px"><div class="bd">${esc(t("m.lost"))} ${m.src_log ? "" : ""}</div></div>` : ""}`;
}

/* ============================================================ view: players */
async function viewPlayers(params) {
  const d = await playersIdx();
  const q = (params.get("q") || "").trim(), sort = params.get("sort") || "matches", dir = params.get("dir") === "asc" ? 1 : -1;
  let rows = filterPlayers(d.players, q);
  rows.sort((a, b) => (a[sort] > b[sort] ? 1 : a[sort] < b[sort] ? -1 : 0) * dir);
  const mx = Math.max(...rows.map((p) => p.matches), 1);
  const cols = [["nick", t("th.player")], ["matches", t("th.matches")], ["wins", t("th.wins")], ["winrate", t("th.wr")],
                ["kd", t("th.kd")], ["kills", t("th.kills")], ["deaths", t("th.deaths")], ["dmg_dealt", t("th.dmg")], ["best", t("th.best")]];
  return head(t("h.players"), `${rows.length} ${t("sub.players")}${q ? ` ${t("sub.byquery")} «${esc(q)}»` : ""} · ${t("sub.sort")}: ${esc(sort)}`) +
    `<section class="card"><div class="bd tight"><div class="scroll-x"><table class="tbl" id="ptbl"><thead><tr>
      ${cols.map(([k, l]) => `<th data-sort="${k}" data-sorted="${k === sort ? 1 : 0}" ${k === "nick" ? 'style="text-align:left"' : ""}>${esc(l)}${k === sort ? (dir < 0 ? " ↓" : " ↑") : ""}</th>`).join("")}
      <th style="width:16%">${esc(t("sec.activity"))}</th></tr></thead>
      <tbody id="ptbody">${playerRows(rows, mx)}</tbody></table></div></div></section>`;
}
function playerRows(rows, mx) {
  return rows.map((p) => `<tr class="click" data-href="#/player/${esc(p.slug)}">
    <td><span class="who"><span class="avatar">${esc(initials(p.nick))}</span><b>${esc(p.nick)}</b>
      ${p.aliases.length ? `<span class="badge" title="${esc(p.aliases.join(", "))}">+${p.aliases.length}</span>` : ""}</span></td>
    <td class="r">${p.matches}</td><td class="r">${p.wins}</td><td class="r">${p.winrate}%</td><td class="r">${p.kd}</td>
    <td class="r">${num(p.kills)}</td><td class="r">${num(p.deaths)}</td><td class="r">${num(p.dmg_dealt)}</td>
    <td class="r">${p.best ?? "—"}</td><td class="w-left">${bar(p.matches, mx)}</td></tr>`).join("")
    || `<tr><td colspan="10" class="empty">${esc(t("empty.rows"))}</td></tr>`;
}
const filterPlayers = (all, q) => all.filter((p) => !q || p.nick.toLowerCase().includes(q.toLowerCase()));

/* ============================================================ view: player */
async function viewPlayer(slug) {
  const d = await playerCard(slug);
  const p = d.player, ms = d.matches || [];
  const byMonth = {};
  ms.forEach((m) => { const k = (m.ts_start || "").slice(0, 7); if (k) byMonth[k] = (byMonth[k] || 0) + 1; });
  const months = Object.keys(byMonth).sort().slice(-12);
  const mxm = Math.max(...months.map((k) => byMonth[k]), 1);
  const wmax = Math.max(...(d.weapons.length ? d.weapons.map((w) => w[1]) : [1]), 1);

  return head(`<a class="quiet" href="#/players">${esc(t("h.players"))}</a> / ${esc(p.nick)}`,
              `${plural(p.matches, "pl.matches")} · ${p.wins} ${t("th.wins")} · ${t("p.lastact")} ${fmtAgo(p.last)}`) +
    `<section class="card"><div class="phead"><div class="big">${esc(initials(p.nick))}</div>
      <div class="grid g4" style="flex:1;min-width:280px">
        ${kpi(p.winrate + "%", t("p.winrate"), `${p.wins}/${p.matches}`)}
        ${kpi(p.kd, "K/D", `${num(p.kills)} / ${num(p.deaths)}`)}
        ${kpi(num(p.dmg_dealt), t("p.dmgdealt"), `${t("p.dmgrecv")} ${num(p.dmg_recv)}`)}
        ${kpi(p.best ?? "—", t("p.best"), p.teamkills ? `${p.teamkills} ${t("p.tk")}` : t("p.noTK"))}
      </div>
      <div style="text-align:center"><div class="spark">
        ${months.map((k) => `<i title="${k}: ${byMonth[k]}" style="height:${Math.round(byMonth[k] / mxm * 34) || 2}px"></i>`).join("")}
      </div><div class="mdate" style="margin-top:4px">${months[0] || ""} → ${months[months.length - 1] || ""}</div></div>
    </div></section>
    ${p.aliases && p.aliases.length ? `<div class="card" style="margin-top:12px"><div class="bd">
      <b class="mut" style="font-size:12.5px">${esc(t("p.aliases"))}</b>
      ${p.aliases.map((a) => `<span class="pill">${esc(a)}</span>`).join(" ")}</div></div>` : ""}
    <div class="two" style="margin-top:14px">
      <section class="card"><div class="hd"><h2>${esc(t("sec.last"))}</h2><span class="grow"></span>
        <a class="quiet" href="#/matches?q=${encodeURIComponent(p.nick)}">${esc(t("sec.all"))} →</a></div>
        <div class="bd tight"><div class="scroll-x"><table class="tbl"><thead><tr>
          <th>${esc(t("th.date"))}</th><th>${esc(t("th.map"))}</th><th>${esc(t("th.outcome"))}</th>
          <th>${esc(t("th.score"))}</th><th>${esc(t("th.kds"))}</th><th>${esc(t("th.dmg"))}</th></tr></thead>
          <tbody>${ms.slice(0, 40).map((m) => {
            const won = m.winner_nick && m.winner_nick.toLowerCase() === (p.nick || "").toLowerCase();
            return `<tr class="click" data-href="#/match/${esc(m.key)}">
              <td class="mut nowrap">${fmtDay(m.ts_start)} ${fmtTime(m.ts_start)}</td><td>${esc(m.map || "—")}</td>
              <td class="${won ? "wl-w" : "wl-l"}">${esc(m.winner_nick || (m.status === "canceled" ? t("f.canceled").toLowerCase() : "—"))}</td>
              <td class="r"><b>${m.score ?? "—"}</b> <span class="mut">(${m.score_a ?? "?"}:${m.score_b ?? "?"})</span></td>
              <td class="r">${m.kills}/${m.deaths}/${m.suicides}</td><td class="r">${num(m.dmg_dealt)}</td></tr>`;
          }).join("")}</tbody></table></div></div></section>
      <div>
        <section class="card"><div class="hd"><h2>${esc(t("sec.weapons"))}</h2></div>
          <div class="bd">${d.weapons.length ? `<div class="barlist">${d.weapons.slice(0, 9).map(([w, n]) =>
            `<div class="row"><span>${esc(w)}</span>${bar(n, wmax)}<span class="n">${n}</span></div>`).join("")}</div>` : empty(t("empty.noWeapon"))}</div></section>
        ${d.head2head && d.head2head.length ? `<section class="card" style="margin-top:14px"><div class="hd"><h2>${esc(t("sec.h2h"))}</h2></div>
          <div class="bd tight"><table class="tbl"><thead><tr><th>${esc(t("th.player"))}</th><th>${esc(t("th.games"))}</th><th>${esc(t("th.wins"))}</th><th></th></tr></thead>
          <tbody>${d.head2head.slice(0, 10).map((h) => `<tr class="click" data-href="#/matches?q=${encodeURIComponent(h.opponent)}">
            <td>${esc(h.opponent)}</td><td class="r">${h.games}</td><td class="r">${h.wins}</td>
            <td class="w-left">${bar(h.wins, h.games, "green")}</td></tr>`).join("")}</tbody></table></div></section>` : ""}
      </div></div>`;
}

/* ============================================================ search (in-place, без сброса поля) */
const SEARCH = { last: [], mo: null };
async function runSearch(value) {
  const h = hash();
  const [path, qs] = h.split("?");
  const parts = path.split("/").filter(Boolean);
  const name = parts[0] || "home";
  const params = new URLSearchParams(qs || "");
  const q = value.trim();
  params.set("q", q); if (!q) params.delete("q");

  if (name === "matches" && SEARCH.last.length) {
    const mo = params.get("month") || SEARCH.mo;
    params.set("month", mo);
    const rows = filterRows(SEARCH.last, q, params.get("map") || "", params.get("status") || "");
    const box = document.getElementById("mlist");
    if (box) { box.innerHTML = matchRows(rows); wire(box, params);
      const c = document.getElementById("mcount"); if (c) c.textContent = `${rows.length} / ${SEARCH.last.length}`;
      history.replaceState(null, "", "#/matches?" + params.toString());   // URL без перезаписи поля
      return; }
  }
  if (name === "players") {
    const d = await playersIdx();
    const sort = params.get("sort") || "matches", dir = params.get("dir") === "asc" ? 1 : -1;
    let rows = filterPlayers(d.players, q);
    rows.sort((a, b) => (a[sort] > b[sort] ? 1 : a[sort] < b[sort] ? -1 : 0) * dir);
    const tb = document.getElementById("ptbody");
    if (tb) { tb.innerHTML = playerRows(rows, Math.max(...rows.map((x) => x.matches), 1)); wire(tb, params);
      history.replaceState(null, "", "#/players?" + params.toString()); return; }
  }
  // остальные экраны: уходим в матчи, значение поля сохранится (см. render/wireSearch)
  go((name === "players" ? "players?" : "matches?") + params.toString());
}

/* ============================================================ router */
let token = 0, LAST_VIEW = null;
async function render() {
  const raw = hash();
  const [path, qs] = raw.split("?");
  const parts = path.split("/").filter(Boolean);
  const params = new URLSearchParams(qs || "");
  const name = parts[0] || "home";
  const my = ++token;
  markActive(name); applyChrome();
  const inp = document.getElementById("q");
  const fromUrl = params.get("q");
  if (fromUrl != null) inp.value = fromUrl;
  else if (name !== LAST_VIEW) inp.value = "";
  LAST_VIEW = name;
  const main = document.getElementById("main");
  if (name !== "matches") main.innerHTML = `<div class="skeleton"><i></i><i style="width:70%"></i><i style="width:45%"></i></div>`;
  try {
    let html = "";
    if (name === "home") html = await viewHome();
    else if (name === "matches") html = await viewMatches(params);
    else if (name === "match") html = await viewMatch(decodeURIComponent(parts[1] || ""));
    else if (name === "players") html = await viewPlayers(params);
    else if (name === "player") html = await viewPlayer(decodeURIComponent(parts[1] || ""));
    else html = empty(t("nope"));
    if (my !== token) return;                     // пока мы ждали сети, уже другая навигация
    main.innerHTML = html;
    const mo = (hash().split("?")[1] || "").match(/month=([^&]+)/);
    SEARCH.mo = mo ? mo[1] : (SEARCH.mo || null);
    wire(main, params);
  } catch (e) {
    if (my !== token) return;
    console.error(e); main.innerHTML = errBox(e);
  }
}

function wire(root, params) {
  root.querySelectorAll("[data-href]").forEach((el) => el.addEventListener("click", (ev) => {
    if (ev.metaKey || ev.ctrlKey) return;
    ev.preventDefault(); go(el.getAttribute("data-href").replace(/^#/, ""));
    window.scrollTo({ top: 0, behavior: "smooth" });
  }));
  root.querySelectorAll("[data-set]").forEach((b) => b.addEventListener("click", () => {
    const p = new URLSearchParams(params || "");
    const k = b.getAttribute("data-set"), v = b.getAttribute("data-v");
    if (v === "") p.delete(k); else p.set(k, v);
    const q = document.getElementById("q").value.trim();
    if (q) p.set("q", q); else p.delete("q");
    go("matches?" + p.toString());
  }));
  root.querySelectorAll("#ptbl th[data-sort]").forEach((th) => th.addEventListener("click", () => {
    const p = new URLSearchParams(location.hash.split("?")[1] || "");
    const k = th.getAttribute("data-sort");
    if (p.get("sort") === k) p.set("dir", p.get("dir") === "asc" ? "desc" : "asc"); else { p.set("sort", k); p.set("dir", "desc"); }
    go("players?" + p.toString());
  }));
}

/* ============================================================ chrome */
function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg; el.classList.add("on");
  clearTimeout(toast._t); toast._t = setTimeout(() => el.classList.remove("on"), 1800);
}
function initTheme() {
  const saved = localStorage.getItem("q2theme");
  document.documentElement.dataset.theme = saved || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
  document.getElementById("theme").addEventListener("click", () => {
    const n = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    document.documentElement.dataset.theme = n; localStorage.setItem("q2theme", n);
  });
}
function initLang() {
  document.getElementById("lang").addEventListener("click", () => {
    lang = lang === "ru" ? "en" : "ru";
    localStorage.setItem("q2lang", lang);
    render();                           // текст поиска остаётся: q лежит в URL
  });
}
function initSearch() {
  const inp = document.getElementById("q");
  let t;
  inp.addEventListener("input", () => { clearTimeout(t); t = setTimeout(() => runSearch(inp.value), 200); });
  inp.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { clearTimeout(t); runSearch(inp.value); }
    if (e.key === "Escape") { inp.value = ""; runSearch(""); inp.blur(); }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && document.activeElement !== inp) { e.preventDefault(); inp.focus(); inp.select(); }
  });
}
function initCopy() {
  document.getElementById("copylink").addEventListener("click", (e) => {
    e.preventDefault();
    navigator.clipboard ? navigator.clipboard.writeText(location.href).then(() => toast(t("copied")), () => toast(t("copyfail")))
      : toast(location.href);
  });
}

window.addEventListener("hashchange", () => render());
document.addEventListener("DOMContentLoaded", () => { initTheme(); initLang(); initSearch(); initCopy(); applyChrome(); render(); });

globalThis.__q2 = { esc, num, fmtDur, fmtAgo, parseTs, initials, isTeam, badge, API, t, setLang: (l) => { lang = l; },
                    filterRows, filterPlayers, I18N, viewHome, viewMatches, viewMatch, viewPlayers, viewPlayer };
})();

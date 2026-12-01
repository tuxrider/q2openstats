"""Человекочитаемый markdown-отчёт по БД (история, лестница, любопытное)."""
from __future__ import annotations
import collections
import os
import statistics


def make(cfg, con, path=None):
    cur = con.cursor()
    M = [dict(r) for r in cur.execute("SELECT * FROM match WHERE status!='aborted' "
                                     "ORDER BY ts_start")]
    P = [dict(r) for r in cur.execute(
        "SELECT mp.*, p.nick_main, p.nick_show, m.map, m.ts_start, m.winner_nick, m.demo_name "
        "FROM match_player mp JOIN player p ON p.id=mp.player_id JOIN match m ON m.id=mp.match_id")]
    F = [dict(r) for r in cur.execute("SELECT weapon, is_suicide FROM frag")]
    agg = collections.defaultdict(lambda: {"m": 0, "w": 0, "k": 0, "d": 0, "s": 0, "dd": 0,
                                           "maps": collections.Counter(), "best": -99,
                                           "months": set()})
    for r in P:
        a = agg[r["nick_main"]]
        a["m"] += 1; a["k"] += r["kills"] or 0; a["d"] += r["deaths"] or 0
        a["s"] += r["suicides"] or 0; a["dd"] += r["dmg_dealt"] or 0
        a["best"] = max(a["best"], r["score"] or -99)
        a["maps"][r["map"]] += 1
        a["months"].add((r["ts_start"] or "")[:7])
        if r["winner_nick"] and (r["nick_show"] or "").lower() == r["winner_nick"].lower():
            a["w"] += 1
    L = []
    A = L.append
    A(f"# История матчей ({cfg.server_name})\n")
    A(f"Источник: демки MVD2 + console-логи, собрано q2openstats. "
      f"Пригодных матчей: **{len(M)}**, никей со статами: {len(agg)}, "
      f"фрагов: {len(F)}.\n")
    if M:
        A(f"Период: {M[0]['ts_start']} … {M[-1]['ts_start']}\n")
    A("## Активность по месяцам\n")
    A("| месяц | матчей | никей | обрванных демок |")
    A("|---|---|---|---|")
    months = collections.Counter((m["ts_start"] or "")[:7] for m in M)
    bym = collections.defaultdict(set)
    for r in P:
        bym[(r["ts_start"] or "")[:7]].add(r["nick_main"])
    ab = collections.Counter((m["ts_start"] or "")[:7] for m in
                            cur.execute("SELECT ts_start FROM match WHERE status='aborted'"))
    for mo in sorted(months):
        A(f"| {mo} | {months[mo]} | {len(bym.get(mo, ()))} | {ab.get(mo, 0)} |")
    A("\n## Лестница (≥5 матчей)\n")
    A("| ник | матчей | побед | winrate | убийств | смертей | K/D | урон | лучший счёт | карта №1 |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for n, a in sorted(agg.items(), key=lambda kv: -kv[1]["m"]):
        if a["m"] < 5:
            continue
        kd = (a["k"] / a["d"]) if a["d"] else a["k"]
        A(f"| {n} | {a['m']} | {a['w']} | {100*a['w']/a['m']:.0f}% | {a['k']} | {a['d']} | "
          f"{kd:.2f} | {a['dd']:,} | {a['best']} | {a['maps'].most_common(1)[0][0]} |")
    A("\n## Оружие по фрагам\n")
    A("| оружие | фрагов | доля |")
    A("|---|---|---|")
    w = collections.Counter(x["weapon"] for x in F if x["weapon"])
    tot = sum(w.values()) or 1
    for k, c in w.most_common(12):
        A(f"| {k} | {c} | {100*c/tot:.1f}% |")
    A("\n## Карты\n")
    A("| карта | матчей | среднее фрагов |")
    A("|---|---|---|")
    mp = collections.Counter(m["map"] for m in M if m["map"])
    fr = collections.defaultdict(list)
    for m in M:
        if m["map"]:
            fr[m["map"]].append(m["frags"] or 0)
    for k, c in mp.most_common(12):
        A(f"| {k} | {c} | {statistics.mean(fr[k]):.1f} |")
    A("\n## Любопытное\n")
    def n(x):
        try: return int(x)
        except Exception: return None
    hi = sorted((m for m in M if n(m["score_a"]) is not None), key=lambda m: -n(m["score_a"]))[:5]
    A("- самые результативные: " + "; ".join(f"{m['winner_nick']} {m['score_a']}:{m['score_b']} "
                                             f"({m['map']}, {(m['ts_start'] or '')[:10]})" for m in hi))
    blow = sorted((m for m in M if n(m["score_a"]) is not None and n(m["score_b"]) is not None),
                  key=lambda m: -(n(m["score_a"]) - n(m["score_b"])))[:5]
    A("- самые крупные разрывы: " + "; ".join(f"{m['winner_nick']} {m['score_a']}–{m['score_b']} "
                                              f"({m['map']})" for m in blow))
    A(f"- матчей, где проигравший ушёл в минус (суициды > убийств): "
      f"{sum(1 for m in M if n(m['score_b']) is not None and n(m['score_b']) < 0)}")
    A("\n## Кандидаты на склейку алиасов (похожие ники)\n")
    seen = set()
    for a in agg:
        for b in agg:
            if a >= b:
                continue
            la, lb = a.lower(), b.lower()
            if (la in lb or lb in la) and abs(len(la) - len(lb)) <= 3 \
                    and agg[a]["m"] + agg[b]["m"] >= 4 and (a, b) not in seen:
                seen.add((a, b))
                A(f"- `{a}` ↔ `{b}` (матчей {agg[a]['m']}/{agg[b]['m']})")
    out = path or os.path.join(cfg.data_dir, "REPORT.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    return {"path": out, "lines": len(L)}

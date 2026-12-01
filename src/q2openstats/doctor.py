"""Диагностика: что нашлось, что читается, что умеем. Ничего не пишет, кроме БД по желанию."""
from __future__ import annotations
import os
import sqlite3
import sys
from . import config, db, mvd2


def check(cfg, *, sample=True):
    ok, warn, fail = [], [], []
    def need(cond, msg, hint=""):
        (ok if cond else fail).append(msg + (f"  ← {hint}" if (hint and not cond) else ""))
        return cond

    need(bool(cfg.demos), "demos: путь задан", "q2openstats init или [paths] demos=...")
    if cfg.demos:
        need(os.path.isdir(cfg.demos) and os.access(cfg.demos, os.R_OK | os.X_OK),
             f"demos: {cfg.demos} читается")
        files = [f for f in os.listdir(cfg.demos)] if os.path.isdir(cfg.demos) else []
        n = len([f for f in files if f.endswith((".mvd2", ".mvd2.gz"))])
        need(n > 0, f"демок найдено: {n}")
    good = [l for l in cfg.logs if os.path.isfile(l)]
    need(bool(good), "логи: файлы найдены", "проверь [paths] logs=")
    for l in cfg.logs:
        (ok if os.path.isfile(l) else warn).append(f"лог {l}: {'есть' if os.path.isfile(l) else 'нет'}")

    for d in (cfg.data_dir, cfg.web_dir):
        try:
            os.makedirs(d, exist_ok=True)
            need(os.access(d, os.W_OK), f"{d}: доступен на запись")
        except OSError as e:
            need(False, f"{d}: не создать", str(e))

    for f in ("index.html", "app.css", "app.js"):
        src = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "web", f)
        dst = os.path.join(cfg.web_dir, f)
        (ok if os.path.exists(dst) else warn).append(
            f"SPA {f}: {'на месте' if os.path.exists(dst) else 'не скопирован (q2openstats install-web)'}")

    if cfg.logs and os.path.isfile(good[0]):
        head = open(good[0], "rb").read(200)
        has_prefix = b"Logging console" in head or b"]" in head
        (ok if has_prefix else warn).append("формат лога: похож на console-log q2pro")

    if sample and cfg.demos and os.path.isdir(cfg.demos) and good:
        files = sorted(os.path.join(cfg.demos, f) for f in os.listdir(cfg.demos)
                       if f.endswith((".mvd2", ".mvd2.gz")))
        parsed = 0
        for p in files[:5] + files[-5:]:
            try:
                d = mvd2.parse_demo(p)
                parsed += 1
            except Exception as e:
                fail.append(f"демка {os.path.basename(p)} не разобралась: {e}")
        if parsed:
            ok.append(f"пробный разбор демок: {parsed} файл(ов) без ошибок")
        try:
            text = open(good[0], "rb").read(400000).decode("latin1", "replace")
            from .logparse import parse_log
            ms, ev = parse_log(text)
            ok.append(f"пробный разбор лога: матчей {len(ms)}, событий {len(ev)} (первые ~400 КБ)")
        except Exception as e:
            fail.append(f"лог не разобрался: {e}")

    try:
        con = db.connect(cfg)
        st = db.stats(con)
        if st["matches"]:
            ok.append("БД: " + ", ".join(f"{k}={v}" for k, v in st.items()))
            ver = dict(con.execute("SELECT COALESCE(verify,'-') v, COUNT(*) FROM match GROUP BY v").fetchall())
            (ok if not ver.get("MISMATCH") else fail).append(f"самопроверка счетов: {ver}")
        else:
            warn.append("БД пуста — выполни q2openstats run")
    except sqlite3.Error as e:
        fail.append(f"БД недоступна: {e}")

    return ok, warn, fail


def report(cfg):
    ok, warn, fail = check(cfg)
    print("q2openstats диагностика")
    print(f"конфиг : {cfg.path or '(по умолчанию/окружение)'}")
    for k in ("demos", "logs", "data_dir", "web_dir", "demo_base", "site_url",
              "server_name", "min_interval"):
        v = getattr(cfg, k)
        print(f"{k:11}: {v}")
    print()
    for line in ok:
        print("  ok   " + line)
    for line in warn:
        print("  warn " + line)
    for line in fail:
        print("  FAIL " + line)
    print(f"\nитог: {len(ok)} ok, {len(warn)} предупреждений, {len(fail)} ошибок")
    return 1 if fail else 0

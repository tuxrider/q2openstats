"""CLI: q2openstats <команда>. Всё читается из одного конфига."""
from __future__ import annotations
import argparse
import glob as _glob
import json
import os
import shutil
import sys
import time

from . import __version__, build, config, db, doctor, ingest, mvd2, report as report_mod, snapshot


def _cfg(args):
    return config.Config.load(getattr(args, "conf", None))


def cmd_init(args):
    # явные аргументы важнее автоопределения, но подсказку сначала нормализуем:
    # если указали каталог мода, а не demos/ — находим demos/ внутри него
    if args.demos and not config.has_demos(args.demos):
        better = config.discover_server(args.demos).get("demos")
        if better:
            args.demos = better
    guess = config.discover_server(args.demos) if args.demos else config.discover_server()
    cfg = config.Config(demos=args.demos or guess.get("demos", ""),
                        logs=([p.strip() for p in args.logs.split(",")] if args.logs
                              else guess.get("logs", [])),
                        data_dir=args.data_dir or "", web_dir=args.web_dir or "",
                        site_url=args.site_url or "", server_port=args.port or 27910,
                        server_name=args.name or "opentdm")
    cfg._defaults()
    if not cfg.demos:
        cfg.demos = "/srv/q2/opentdm/demos"
    if not cfg.logs and cfg.demos:
        cand = os.path.join(os.path.dirname(cfg.demos.rstrip("/")), "logs")
        found = sorted(f for f in _glob.glob(os.path.join(cand, "*.log")) if not f.startswith("q2a-"))
        cfg.logs = found or [os.path.join(cand, "ping.log")]
    cfg.save(args.path)
    print(f"записан {args.path}")
    print(cfg.to_ini())
    print("проверь и дополни, затем: q2openstats doctor && q2openstats run")
    if guess.get("demos"):
        print(f"(автоопределение: демки {guess['demos']}, логи {len(guess['logs'])})")
    return 0


def cmd_doctor(args):
    return doctor.report(_cfg(args))


def cmd_ingest(args):
    cfg = _cfg(args)
    con = db.connect(cfg)
    if not getattr(args, "no_demos", False):
        ingest.ingest_demos(cfg, con, force=args.force, limit=getattr(args, "limit", 0))
    if not getattr(args, "no_logs", False):
        idx = ingest.index_keys(cfg)
        for path in cfg.logs:
            if os.path.isfile(path):
                ingest.ingest_log(cfg, con, path, demo_index=idx, force=args.force)
    return 0


def cmd_build(args):
    cfg = _cfg(args)
    con = db.connect(cfg)
    build.build(cfg, con, full=getattr(args, "full", False))
    return 0


def cmd_run(args):
    cfg = _cfg(args)
    stamp = os.path.join(cfg.data_dir, ".last-run")
    os.makedirs(cfg.data_dir, exist_ok=True)
    if not args.force and os.path.exists(stamp):
        age = time.time() - os.path.getmtime(stamp)
        if age < cfg.min_interval:
            print(f"run: пропуск (прошло {age:.0f} с < min_interval={cfg.min_interval})")
            return 0
    rc = cmd_ingest(args)
    cmd_build(args)
    open(stamp, "w").write(str(int(time.time())))
    return rc


def cmd_snapshot(args):
    cfg = _cfg(args)
    snapshot.take(cfg, unit=args.unit)
    return 0


def cmd_report(args):
    cfg = _cfg(args)
    con = db.connect(cfg)
    r = report_mod.make(cfg, con, args.out)
    print(f"отчёт: {r['path']} ({r['lines']} строк)")
    return 0


def cmd_stats(args):
    cfg = _cfg(args)
    con = db.connect(cfg)
    print(json.dumps(db.stats(con), ensure_ascii=False))
    return 0


def cmd_install_web(args):
    cfg = _cfg(args)
    src = os.path.join(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))), "web")
    os.makedirs(cfg.web_dir, exist_ok=True)
    n = 0
    for f in ("index.html", "app.css", "app.js"):
        shutil.copy2(os.path.join(src, f), os.path.join(cfg.web_dir, f))
        n += 1
    print(f"SPA скопирован в {cfg.web_dir} ({n} файла)")
    return 0


def cmd_systemd(args):
    cfg = _cfg(args)
    tpl = os.path.join(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))), "systemd")
    out = {}
    for name in os.listdir(tpl):
        if not name.endswith(".in"):
            continue
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        body = open(os.path.join(tpl, name), encoding="utf-8").read()
        out[name[:-3]] = (body.replace("@PKG_DIR@", root)
                             .replace("@WEB_DIR@", cfg.web_dir)
                             .replace("@DATA_DIR@", cfg.data_dir)
                             .replace("@DEMOS@", cfg.demos or "/nonexistent")
                             .replace("@LOG@", cfg.logs[0] if cfg.logs else "/nonexistent")
                             .replace("@LOGDIR@", os.path.dirname(cfg.logs[0]) if cfg.logs else "/nonexistent")
                             .replace("@CONF@", cfg.path or "")
                             .replace("@NICE@", str(cfg.nice))
                             .replace("@CPU@", cfg.cpu_quota)
                             .replace("@MEM@", cfg.memory_max)
                             .replace("@MIN@", str(cfg.min_interval))
                             .replace("@USER@", args.user or os.environ.get("USER") or "proto"))
    for name, body in out.items():
        if args.write:
            p = f"/etc/systemd/system/{name}"
            open(p, "w", encoding="utf-8").write(body)
            print("записан", p)
        else:
            print(f"----- {name} -----")
            print(body)
    if not args.write:
        print("# установить: sudo q2openstats systemd --write && sudo systemctl "
              "daemon-reload --now enable q2openstats.path q2openstats.timer q2openstats-snapshot.timer")
    return 0


def cmd_nginx(args):
    cfg = _cfg(args)
    tpl = os.path.join(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))), "nginx", "q2openstats.conf")
    body = open(tpl, encoding="utf-8").read()
    print(body.replace("@WEB_DIR@", cfg.web_dir).replace("@DEMOS_DIR@", cfg.demos or "/srv/q2/opentdm/demos")
              .replace("@SERVER_NAME@", cfg.site_url.split("//")[-1].split("/")[0] if cfg.site_url else "YOUR_HOST")
              .replace("@DEMO_BASE_PATH@", (cfg.demo_base.split(cfg.site_url.rstrip('/'))[-1]
                                            if cfg.site_url and cfg.site_url in cfg.demo_base
                                            else "/demos").rstrip("/") or "/demos"))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="q2openstats",
                                description="Статистика матчей Quake 2 (OpenTDM) из демок MVD2 и console-логов")
    p.add_argument("-c", "--conf", help="путь к q2openstats.conf")
    p.add_argument("-V", "--version", action="version", version=f"q2openstats {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="создать конфиг с автопоиском сервера")
    s.add_argument("--path", default="q2openstats.conf")
    s.add_argument("--demos"); s.add_argument("--logs"); s.add_argument("--data-dir")
    s.add_argument("--web-dir")
    s.add_argument("--site-url"); s.add_argument("--port", type=int); s.add_argument("--name")
    s.set_defaults(func=cmd_init)

    sub.add_parser("doctor", help="диагностика источников, БД и SPA").set_defaults(func=cmd_doctor)

    s = sub.add_parser("ingest", help="демки + логи -> SQLite")
    s.add_argument("--force", action="store_true", help="перескан всего")
    s.add_argument("--limit", type=int, default=0)
    s.add_argument("--no-demos", action="store_true"); s.add_argument("--no-logs", action="store_true")
    s.set_defaults(func=cmd_ingest)

    s = sub.add_parser("build", help="SQLite -> api/*.json")
    s.add_argument("--full", action="store_true"); s.set_defaults(func=cmd_build)

    s = sub.add_parser("run", help="ingest + build с дебаунсом (для таймеров)")
    s.add_argument("--force", action="store_true")
    s.add_argument("--limit", type=int, default=0)
    s.add_argument("--no-demos", action="store_true"); s.add_argument("--no-logs", action="store_true")
    s.set_defaults(func=cmd_run)

    s = sub.add_parser("snapshot", help="снимки логов (страховка от перезаписи)")
    s.add_argument("--unit", help="имя systemd-юнита игры для выгрузки из journald")
    s.set_defaults(func=cmd_snapshot)

    s = sub.add_parser("report", help="markdown-отчёт по истории")
    s.add_argument("--out"); s.set_defaults(func=cmd_report)

    sub.add_parser("stats", help="сводка БД в JSON").set_defaults(func=cmd_stats)
    sub.add_parser("install-web", help="скопировать SPA в web_dir").set_defaults(func=cmd_install_web)

    s = sub.add_parser("systemd", help="сгенерировать юниты из конфига")
    s.add_argument("--write", action="store_true"); s.add_argument("--user")
    s.set_defaults(func=cmd_systemd)

    sub.add_parser("nginx", help="напечатать vhost для nginx").set_defaults(func=cmd_nginx)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except config.ConfigError as e:
        print(f"ошибка конфига: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

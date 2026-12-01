"""Загрузка конфигурации. Всё настраиваемое живёт в одном ini-файле (или в окружении).

Приоритет: аргумент CLI > переменные окружения Q2OS_* > ini-файл > автоопределение.
"""
from __future__ import annotations
import configparser
import os
import re
import sys
from dataclasses import dataclass, field, asdict

DEFAULT_NAME = "q2openstats.conf"
SEARCH_ROOTS = ["/srv", "/opt", "/home", os.path.expanduser("~"), "."]
ENV_PREFIX = "Q2OS_"


@dataclass
class Config:
    demos: str = ""                       # папка с .mvd2[.gz]
    logs: list = field(default_factory=list)   # console-логи (пинг/27910/…)
    data_dir: str = ""                    # сюдa: q2openstats.db, secret.key, snapshots
    web_dir: str = ""                     # сюда пишется SPA + api/*.json
    server_name: str = "opentdm"          # как подписывать матчи (несколько инстансов)
    server_port: int = 27910
    site_url: str = ""                    # http://host/ — для репортов и доков
    demo_base: str = ""                   # http://host/demos/ — база ссылок на демки
    min_interval: int = 30                # дебаунс полного цикла, сек
    snapshot_keep_days: int = 45
    nice: int = 15
    cpu_quota: str = "40%"
    memory_max: str = "256M"
    path: str = ""                        # откуда прочитан

    # ------------------------------------------------------------ загрузка
    @classmethod
    def load(cls, path=None, *, discover=True):
        cfg = cls()
        path = path or os.environ.get(ENV_PREFIX + "CONF") or _find_conf()
        if path and os.path.exists(path):
            cfg = cls._from_ini(path)
        cfg._apply_env()
        if discover and (not cfg.demos or not cfg.logs):
            guess = discover_server(cfg.demos or None)
            if not cfg.demos and guess.get("demos"):
                cfg.demos = guess["demos"]
            if not cfg.logs and guess.get("logs"):
                cfg.logs = guess["logs"]
        cfg._defaults()
        if not cfg.data_dir or not cfg.web_dir:
            raise ConfigError("не заданы data_dir / web_dir")
        return cfg

    @classmethod
    def _from_ini(cls, path):
        cp = configparser.ConfigParser(interpolation=None)
        cp.read(path, encoding="utf-8")
        cfg = cls(path=path)
        g = cp["paths"] if cp.has_section("paths") else {}
        s = cp["server"] if cp.has_section("server") else {}
        l = cp["limits"] if cp.has_section("limits") else {}
        cfg.demos = g.get("demos", "").strip()
        cfg.logs = [x.strip() for x in re.split(r"[,\n]", g.get("logs", "")) if x.strip()]
        cfg.data_dir = g.get("data_dir", "").strip()
        cfg.web_dir = g.get("web_dir", "").strip()
        cfg.server_name = s.get("name", cfg.server_name).strip()
        cfg.server_port = int(s.get("port", cfg.server_port))
        cfg.site_url = s.get("site_url", "").strip()
        cfg.demo_base = s.get("demo_base", "").strip()
        cfg.min_interval = int(l.get("min_interval", cfg.min_interval))
        cfg.snapshot_keep_days = int(l.get("snapshot_keep_days", cfg.snapshot_keep_days))
        cfg.nice = int(l.get("nice", cfg.nice))
        cfg.cpu_quota = l.get("cpu_quota", cfg.cpu_quota)
        cfg.memory_max = l.get("memory_max", cfg.memory_max)
        return cfg

    def _apply_env(self):
        m = {"DEMOS": "demos", "LOGS": "logs", "DATA_DIR": "data_dir", "WEB_DIR": "web_dir",
             "SERVER_NAME": "server_name", "SERVER_PORT": "server_port", "SITE_URL": "site_url",
             "DEMO_BASE": "demo_base", "MIN_INTERVAL": "min_interval",
             "SNAPSHOT_KEEP_DAYS": "snapshot_keep_days"}
        for k, attr in m.items():
            v = os.environ.get(ENV_PREFIX + k)
            if not v:
                continue
            if attr == "logs":
                self.logs = [x.strip() for x in re.split(r"[,:;\n]", v) if x.strip()]
            elif attr in ("server_port", "min_interval", "snapshot_keep_days"):
                setattr(self, attr, int(v))
            else:
                setattr(self, attr, v)

    def _defaults(self):
        here = os.path.dirname(os.path.abspath(sys.argv[0] or "."))
        root = os.path.abspath(os.path.join(os.path.dirname(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))))))
        base = self.path and os.path.dirname(os.path.abspath(self.path)) or root
        self.data_dir = self.data_dir or os.path.join(base, "var")
        self.web_dir = self.web_dir or os.path.join(base, "www")
        if not self.demo_base:
            self.demo_base = (self.site_url or "http://localhost/") .rstrip("/") + "/demos/"
        if not self.site_url:
            m = re.match(r"(https?://[^/]+)", self.demo_base)
            self.site_url = m.group(1) + "/" if m else "http://localhost/"
        self.site_url = self.site_url if self.site_url.endswith("/") else self.site_url + "/"

    def to_ini(self):
        return (f"# q2openstats — конфигурация\n"
                f"[paths]\n"
                f"demos = {self.demos}\n"
                f"logs = {chr(10) + chr(9) if len(self.logs) > 1 else ''}{(chr(10) + chr(9)).join(self.logs) if len(self.logs) > 1 else ', '.join(self.logs)}\n"
                f"data_dir = {self.data_dir}\n"
                f"web_dir = {self.web_dir}\n\n"
                f"[server]\n"
                f"name = {self.server_name}\n"
                f"port = {self.server_port}\n"
                f"site_url = {self.site_url}\n"
                f"demo_base = {self.demo_base}\n\n"
                f"[limits]\n"
                f"min_interval = {self.min_interval}\n"
                f"snapshot_keep_days = {self.snapshot_keep_days}\n"
                f"nice = {self.nice}\n"
                f"cpu_quota = {self.cpu_quota}\n"
                f"memory_max = {self.memory_max}\n")

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.to_ini())
        return path

    @property
    def db_path(self):
        return os.path.join(self.data_dir, "q2openstats.db")

    @property
    def secret_path(self):
        return os.path.join(self.data_dir, "secret.key")

    def as_dict(self):
        return asdict(self)


class ConfigError(RuntimeError):
    pass


def _find_conf():
    for cand in (os.environ.get(ENV_PREFIX + "CONF"), os.path.join(os.getcwd(), DEFAULT_NAME),
                 os.path.expanduser(f"~/.config/q2openstats/{DEFAULT_NAME}"),
                 f"/etc/q2openstats/{DEFAULT_NAME}"):
        if cand and os.path.exists(cand):
            return cand
    return None


def demos_iter(cfg: Config):
    """Все демки (.mvd2 и .mvd2.gz) из конфига."""
    if not cfg.demos or not os.path.isdir(cfg.demos):
        return
    for name in sorted(os.listdir(cfg.demos)):
        if name.endswith(".mvd2") or name.endswith(".mvd2.gz"):
            yield os.path.join(cfg.demos, name)


def discover_server(start=None):
    """Попытаться найти каталог OpenTDM-сервера: демки и console-логи."""
    out = {"demos": "", "logs": [], "mod": ""}
    if start:
        # ищем только вокруг указанного пути (плюс соседний каталог logs/)
        roots = [start, os.path.dirname(start.rstrip("/"))]
    else:
        roots = [os.path.join(r, d) for r in SEARCH_ROOTS if os.path.isdir(r)
                 for d in ("", "q2server", "srv")]
    seen = set()
    for root in roots:
        if not root or not os.path.isdir(root) or os.path.abspath(root) in seen:
            continue
        seen.add(os.path.abspath(root))
        try:
            walk = _bounded_walk(root, max_depth=4, skip=("node_modules", ".git", ".cache", "venv"))
        except OSError:
            continue
        for dirpath, dirs, files in walk:
            if not out["demos"] and any(f.endswith(".mvd2.gz") or f.endswith(".mvd2") for f in files) \
                    and os.path.basename(dirpath) in ("demos", "mvds"):
                out["demos"] = dirpath
                out["mod"] = os.path.dirname(dirpath)
            if out["mod"] and os.path.basename(dirpath) == "logs" and any(
                    f.endswith(".log") for f in files):
                out["logs"] = [os.path.join(dirpath, f) for f in sorted(files)
                               if f.endswith(".log") and not f.startswith("q2a-")]
        if out["demos"] and out["logs"]:
            break
    return out


def _bounded_walk(root, max_depth=4, skip=()):
    root_depth = root.rstrip("/").count(os.sep)
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in skip and not d.startswith(".")]
        if dirpath.count(os.sep) - root_depth >= max_depth:
            dirs[:] = []
        yield dirpath, dirs, files

# Конфигурация

Один INI-файл. Ищется в порядке: `--conf`/`-c` → `Q2OS_CONF` → `./q2openstats.conf` →
`~/.config/q2openstats/q2openstats.conf` → `/etc/q2openstats/q2openstats.conf`.
Любой ключ переопределяется переменной `Q2OS_<КЛЮЧ В ВЕРХНЕМ РЕГИСТРЕ>`.
Интерполяция отключена, поэтому значения с `%` (например `%Y-%m-%d`) писать можно.

## [paths]

| ключ | что | примечание |
|---|---|---|
| `demos` | каталог с `*.mvd2` / `*.mvd2.gz` | обычно `<homedir>/<mod>/demos`; пусто → автопоиск при `init` |
| `logs` | console-логи, через запятую или перенос строки | можно несколько: живой `ping.log` + архивный `27910.log` |
| `data_dir` | БД, `secret.key`, снапшоты, `.last-run` | создаётся автоматически |
| `web_dir` | SPA + `api/*.json` | должен читаться веб-сервером |

## [server]

| ключ | что |
|---|---|
| `name` | подпись инстанса в `match.server` (полезно, если серверов несколько) |
| `port` | `match.port`; подставляется в имена логов Q2Admin (`%p`) |
| `site_url` | базовый адрес сайта; по умолчанию `demo_base = <site_url>demos/` |
| `demo_base` | префикс ссылок на демки. `build` сам находит строки со старым префиксом и чинит их (`normalize_demo_urls`), поэтому переезд на другой домен или путь — это одна правка + `build` |

## [limits]

| ключ | по умолчанию | зачем |
|---|---|---|
| `min_interval` | 30 | дебаунс `run`. Нужен, потому что `PathModified` дергается на **каждую** строку лога, а в матче их бывает до ~55/с |
| `snapshot_keep_days` | 45 | сколько хранить снимки логов |
| `nice` | 15 | уступать CPU игровому серверу |
| `cpu_quota` | 40% | жёсткий потолок CPU юнита (защита одноядерной VPS) |
| `memory_max` | 256M | потолок RAM |

## Прочее в `data_dir`

```
q2openstats.db     SQLite (WAL)
secret.key         32 случайных байта, 0600 — ключ HMAC для ip_hash
snapshots/         0700; внутри ping.log.<ts>.snap.gz и journal.<unit>.<ts>.log.gz
.last-run          штамп последнего цикла (дебаунс)
REPORT.md          результат `q2openstats report`
```

Удалишь `secret.key` — старые `ip_hash` перестанут сопоставляться (режим «забыть всех»);
на результаты матчей это не влияет.

## Пример минимального конфига

```ini
[paths]
demos    = /srv/q2/opentdm/demos
logs     = /srv/q2/opentdm/logs/ping.log
data_dir = /var/lib/q2openstats
web_dir  = /var/www/q2openstats

[server]
site_url = https://q2.example.com/
```

Полный пример со всеми ключами: `examples/q2openstats.conf`.

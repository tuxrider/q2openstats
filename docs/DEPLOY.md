# Развёртывание

Ниже — путь «рядом с живым сервером Quake 2», то есть статика + юниты, без отдельного демона.

## 1. Конфиг

```bash
git clone https://github.com/tuxrider/q2openstats && cd q2openstats
pip install -e .                # либо: export PYTHONPATH=$PWD/src
q2openstats init                # автопоиск demos/ и логов → q2openstats.conf
$EDITOR q2openstats.conf        # data_dir, web_dir, site_url, demo_base
q2openstats doctor              # что найдено, что парсится, что в БД
q2openstats run                 # первый полный цикл (~75 с на 500 демок)
q2openstats install-web         # SPA в web_dir
```

Каталог `data_dir` держи закрытым: там `secret.key` и снапшоты логов (0600/0700).

## 2. systemd

```bash
q2openstats systemd                    # посмотреть
sudo q2openstats systemd --write
sudo systemctl daemon-reload
sudo systemctl enable --now q2openstats.path q2openstats.timer q2openstats-snapshot.timer
systemctl list-timers 'q2openstats*'
journalctl -u q2openstats.service -f
```

Что ставится:

| юнит | роль |
|---|---|
| `q2openstats.path` | `PathModified` на лог + `PathChanged` на каталог демок → почти мгновенное обновление |
| `q2openstats.timer` | fallback-опрос раз в 10 мин (на случай потерянных inotify-событий) |
| `q2openstats.service` | `q2openstats run` с дебаунсом; `Nice=15`, `CPUQuota=40%`, `MemoryMax=256M`, `IOSchedulingClass=idle`, `TasksMax=32` |
| `q2openstats-snapshot.{service,timer}` | снимки логов каждые 15 мин, хранение `snapshot_keep_days` |

Одно-ядерная VPS: **не убирай дебаунс**. Без него `path`-юнит будет запускаться до ~55 раз в
секунду во время матча (по числу строк лога) и отберёт CPU у игрового сервера.

## 3. nginx

```bash
q2openstats nginx | sudo tee /etc/nginx/sites-available/q2openstats
sudo ln -s /etc/nginx/sites-available/q2openstats /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/старый-список-демок   # если он больше не нужен
sudo nginx -t && sudo systemctl reload nginx
```

Важные моменты, на которые стоит смотреть, если «страница скачивается вместо открытия»:

* твой прежний `location /` мог содержать блок `types { ... }`. В nginx объявление `types`
  **заменяет** унаследованную карту MIME, поэтому `index.html`, `app.css`, `app.js` уходят как
  `application/octet-stream`, и браузер отказывается применять стили. В шаблоне vhost'а этого нет,
  но если вливаешь в существующий конфиг — добавь `text/html html; text/css css;
  application/javascript js; application/json json;`.
* `gzip on` без `gzip_types` сжимает только `text/html`. Добавь
  `gzip_types text/css application/json application/javascript image/svg+xml;`.
* для `api/*.json` — `Cache-Control: public, max-age=60`, для оболочки — `no-cache`, иначе
  браузер держит старую версию страницы.
* `/logs/` наружу отдавать нельзя (IP, чат, юзер-агенты) — в шаблоне стоит `deny all`.

Проверка после reload:

```bash
curl -sI http://HOST/                | grep -i content-type   # text/html
curl -sI http://HOST/app.css         | grep -i content-type   # text/css
curl -sI http://HOST/api/summary.json| grep -iE 'content-type|cache-control'
```

## 4. HTTPS / домен (опционально)

После certificate'а достаточно поменять `site_url` и `demo_base` в конфиге и выполнить
`q2openstats build --full` — `build.py` сам перепишет `demo_url` во всех матчах (функция
`normalize_demo_urls`), пересобрав только затронутые карточки.

## 5. Несколько инстансов сервера

Лог и демки различаются портом. Вариант 1 — один конфиг на инстанс и разные `data_dir`/`web_dir`.
Вариант 2 — одна БД: добавь все логи в `logs`, а `name`/`port` задают подпись матчей
(`match.server`), после чего на странице можно фильтровать по инстансу.

## 6. Обновление

```bash
git pull
sudo -u <user> q2openstats -c /etc/q2openstats/q2openstats.conf build --full
```

Схема БД меняется через `CREATE TABLE IF NOT EXISTS`; миграций между несовместимыми версиями
пока нет — при изменении схемы удали `data_dir/q2openstats.db*` и выполни `q2openstats run`
(первичный импорт ~1–2 минут на 500 демок).

## 7. Отладка

| симптом | куда смотреть |
|---|---|
| пусто/устарело | `journalctl -u q2openstats.service`, `q2openstats doctor`, `q2openstats stats` |
| «MISMATCH» в `verify` | изменился мод/формат строк → сверься с `docs/MVD2-FORMAT.md` |
| демо не скачивается | `demo_base` в конфиге vs реальный alias в nginx |
| страница белая / скачивается | MIME-типы (см. п. 3) |
| лагает игровой сервер | включи дебаунс/понижь `cpu_quota`, проверь `systemctl status q2openstats.service` |
| лог потерял историю | снимки в `data_dir/snapshots`, либо `journalctl -u <game-unit>` |

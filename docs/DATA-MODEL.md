# Модель данных и правила слияния

## Ключ соединения двух источников

```
match.key = YYYYMMDD-HHMMSS_map
```

Он однозначно получается и из имени демки (`PING___OpenTDM___LT_20261128-103339_omf.mvd2.gz`),
и из строки лога `Recording local MVD to demos/…`. Это единственный надёжный способ смержить
«что было в демке» с «когда это случилось и кто именно заходил».

⚠ Имя демки в логе печатается с побитым первым байтом (`_ING__` вместо `PING__`), поэтому
настоящее имя файла берётся **с диска** по индексу `key → файл` (`ingest.index_keys`), а не из лога.

## Таблицы

| таблица | ключ | назначение |
|---|---|---|
| `player` | `nick_main` (уникальный, нижний регистр) | сущность; `nick_show` — как отображать; `elo`/`elo_n` — задел под рейтинг; `merged_into` — ручной merger алиасов |
| `player_alias` | (`nick`,`player_id`) | варианты ника + `ip_hash` (HMAC) + `client_sig` (версия клиента) + счётчик/период |
| `name_change` | `nkey = hash(ts,old,new)` | прямые пары «старый ник → новый» из лога |
| `match` | `key` | итог матча, ссылки на демку, флаги источников `src_demo`/`src_log`, результат самопроверки `verify` |
| `match_player` | (`match_id`,`player_id`) | kills/deaths/suicides/teamkills/telefrags/dmg±/score, команда, капитан |
| `match_weapon` | (`match_id`,`player_id`,`weapon`) | acc/kills/deaths/dealt/recvd/pick/miss (только из демок) |
| `frag` | (`match_id`,`seq`) | victim/killer/weapon/is_suicide + **ts**, если строка пришла из лога |
| `session_event` | `ekey = hash(ts,kind,nick,detail)` | conn/client/disconnect/timed out/rename |
| `demo_file` | `path` | mtime/size — маркер «демка уже разобрана» |
| `ingest_state` | `path` | inode/offset — сколько лога съедено |
| `dirty` | (`kind`,`k`) | что пересобирать в `api/` (инкрементальный build) |

## Правила слияния (`db.upsert_match`)

1. **`OVERWRITE`** — лог затирает всегда: `ts_end`, `duration_s`, `mode`, `timelimit_min`,
   `server`, `port`.
2. **Остальное — fill-if-null**: первое значение (демка, она обрабатывается первой) авторитетно.
3. **`status` только повышается**: `unknown < aborted < canceled < forfeit < finished`.
   То есть «демка оборвалась, а лог видит финал» → `finished`; обратно — нет.
4. **`frag`**: PK `(match_id, seq)`, версия из лога заменяет демоночную, потому что в ней есть
   абсолютное время; если лог короче — хвост остаётся из демки.
5. `src_demo`/`src_log` — биты, никогда не сбрасываются; по ним в UI показывается
   «из демки» / «из лога» / «демка+лог».

## Самопроверка `verify`

После разбора: `score_a` из строки `X wins, N to M.` сравнивается с `kills − suicides`
победителя по таблице статов.

| значение | смысл |
|---|---|
| `ok` | сошлось (референсный сервер: 707 матчей) |
| `team-score` | победитель — команда (`Hometeam`/`Visitors`), сверяется по снапшоту скорборда |
| `no-winner-row` | строки победителя в статах нет (обрванная демка/дисконнект) |
| `MISMATCH` | расходится — сигнал о баге парсера или о смене формата мода |

## Чего сознательно нет в схеме

* `chat` — не хранится (приватность), хотя парсер его видит;
* `ping`, `time_played`, `timeout count`, `board_first/board_last` (динамика счёта) — собираются,
  но в текущую схему не пишутся; добавить — отдельные таблицы + 10 строк в `ingest.py`;
* сырые IP — только `HMAC(ip)`.

## Примеры запросов

```bash
q2openstats stats                                   # сводка JSON
sqlite3 var/q2openstats.db "
  SELECT p.nick_main, COUNT(*) gp, SUM(mp.kills) k, SUM(mp.deaths) d,
         ROUND(1.0*SUM(mp.kills)/NULLIF(SUM(mp.deaths),0),2) kd
  FROM match_player mp JOIN player p ON p.id=mp.player_id
  GROUP BY p.id ORDER BY gp DESC LIMIT 10;"

sqlite3 var/q2openstats.db "
  SELECT ts_start, map, winner_nick, score_a, score_b, src_demo, src_log
  FROM match WHERE status='finished' ORDER BY ts_start DESC LIMIT 15;"

sqlite3 var/q2openstats.db "
  SELECT weapon, COUNT(*) FROM frag WHERE is_suicide=0 GROUP BY weapon ORDER BY 2 DESC LIMIT 8;"
```

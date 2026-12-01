# q2openstats

Match results and player statistics for **Quake 2 / OpenTDM** servers — extracted from the
**MVD2 demos** and **console logs** the server already writes, stored in SQLite, published as
plain static JSON for a dependency-free web UI.

No web daemon, no database service, no third-party Python/JS packages: standard library only.

```
demos/*.mvd2.gz  ─┐
                  ├─► ingest ─► SQLite ─► build ─► web/api/*.json ─► nginx (static) ─► browser
console logs     ─┘
```

## Why demos are the primary source

An OpenTDM server keeps a console log, but logs get rotated, truncated on restart, or lost.
A demo never does: it is a regular file, and — this is the key observation — **OpenTDM writes
every `svc_print` / `svc_centerprint` message into the MVD2 stream verbatim**. So the frag feed,
the full per-player stat tables and the final score line are inside the demo as plain text.

Result: on a real server, 497 demos produced **93.1% usable matches** (and 99.8% of demos that
actually contain a match), with **zero** discrepancies against the console log on the 65 matches
where both sources exist, and 0 mismatches in 707 self-checks of
`score_of_winner == kills − suicides`.

Two format quirks break a naive `grep`, and both are handled in `mvd2.py`:
1. HUD header lines carry the high bit (`Item` is stored as `Éôåí`) → `& 0x7F`;
2. messages are glued by service bytes (level/NUL) → control bytes become newlines.

## Features

* **Match results** — winner, both scores, status (`finished` / `forfeit` / `canceled` / `aborted`),
  reason, overtime, map, level name, duration.
* **Per-player stats** — kills, deaths, suicides, team kills, telefrags, damage dealt/received, score.
* **Per-weapon breakdown** — accuracy, kills, damage, pickups, misses (from demos).
* **Frag feed** — victim/killer/weapon, with absolute timestamps when the console log is available.
* **Player pages** — winrate, K/D, damage, best score, favourite maps, weapon profile, head-to-head,
  nick-change history.
* **Identity** — nick ↔ IP ↔ client signature (`HMAC(ip)`, raw IPs are never published),
  nick-change graph, alias candidates.
* **Bilingual UI** (RU/EN), dark/light theme, no external fonts or CDNs.
* **Durability** — incremental ingest (`inode`/`offset` state), log snapshots, demo-first design,
  verified against truncate / rotation / deletion scenarios.
* **Cheap** — idle cycle 0.3 s CPU, peak RSS ~30 MB, debounced and capped (`CPUQuota`, `MemoryMax`),
  safe on a 1-core / 1 GB VPS next to the game server.

## Requirements

* Python ≥ 3.8 (stdlib only)
* A Quake 2 server running [OpenTDM](https://github.com/packetflinger/opentdm) on q2proded
  (MVD2 demos). Other mods: the parser keys on OpenTDM's log/phrasing; see `docs/MVD2-FORMAT.md`.
* Optional: Node ≥ 18 to run the front-end tests.

## Quick start

```bash
git clone https://github.com/tuxrider/q2openstats && cd q2openstats

./q2openstats init                    # no install needed (or: pip install -e .)                      # autodetects demos/ and logs, writes q2openstats.conf
$EDITOR q2openstats.conf              # data_dir, web_dir, site_url, demo_base
./q2openstats doctor                  # what was found, what parses, what is in the DB
./q2openstats run                     # ingest + build (first pass ~75 s for 500 demos)
./q2openstats install-web             # copies index.html / app.css / app.js into web_dir
./q2openstats nginx                   # prints an nginx vhost
sudo ./q2openstats systemd --write    # renders path/timer units from your config
```

Then point nginx at `web_dir` — the app reads `api/summary.json` and loads everything else lazily.

## CLI

| command | what it does |
|---|---|
| `init` | create `q2openstats.conf` with auto-detected server paths |
| `doctor` | check sources, sample-parse demos and logs, report DB state |
| `ingest` | demos + logs → SQLite (`--force`, `--limit`, `--no-demos`, `--no-logs`) |
| `build` | SQLite → `api/*.json` (`--full` rebuilds every card) |
| `run` | `ingest` + `build` with debounce — this is what the timers call |
| `snapshot` | gzip snapshots of the logs into `data_dir/snapshots` |
| `report` | markdown history report |
| `stats` | one-line JSON summary (for monitoring) |
| `install-web` | copy the SPA into `web_dir` |
| `systemd` | generate unit files from the config (default: print) |
| `nginx` | print a ready vhost for this install |

## Configuration

Single INI file (searched as `./q2openstats.conf`, `~/.config/q2openstats/q2openstats.conf`,
`/etc/q2openstats/q2openstats.conf`, or `-c/--conf`), every key overridable by
`Q2OS_<UPPER_KEY>`:

```ini
[paths]
demos = /srv/q2/opentdm/demos
logs  = /srv/q2/opentdm/logs/ping.log, /srv/q2/27910.log
data_dir = /var/lib/q2openstats
web_dir  = /var/www/q2openstats

[server]
name = slq2-1
port = 27910
site_url  = http://192.0.2.10/
demo_base = http://192.0.2.10/demos/

[limits]
min_interval = 30          # debounce, seconds
snapshot_keep_days = 45
nice = 15
cpu_quota = 40%
memory_max = 256M
```

Full reference: [docs/CONFIG.md](docs/CONFIG.md). Example file: `examples/q2openstats.conf`.

## Data model

`player`, `player_alias(nick, ip_hash, client_sig)`, `name_change`, `match`, `match_player`,
`match_weapon`, `frag`, `session_event`, `demo_file`, `ingest_state`, `dirty`.

The join key between the two sources is `match.key = YYYYMMDD-HHMMSS_map`, present both in the demo
file name and in the log line `Recording local MVD to demos/...`. Merge rules (demo content wins,
log supplies absolute time and identity) are described in [docs/DATA-MODEL.md](docs/DATA-MODEL.md).

## How it validates itself

1. **Self-check per match** — `verify` = `ok` / `team-score` / `MISMATCH` / `no-winner-row`, comparing
   the score line with `kills − suicides` from the parsed stat table.
2. **`q2openstats doctor`** — sample-parses the newest and oldest demos, the first 400 KB of each log,
   checks permissions and prints the verification breakdown.
3. **Cross-source test** — for matches found in both a demo and a log, winner, both scores, status and
   every per-player number are compared; a mismatch is reported (0 on the reference server, 65/65).
4. **`tests/`** — 29 Python unit/integration tests on synthetic fixtures (bit-7 HUD lines, glued
   service bytes, lost `Stats for` header, `wins by forfeit!`, truncated demo, log truncate/rotation)
   plus Node tests that render every view in both languages.

```bash
make test
```

Requires nothing but Python (Node only for the SPA tests).

## Known limitations

* A demo has no wall-clock time: matches found **only** in demos have no `ts_end`/`duration_s`
  and no absolute frag timestamps (start time comes from the file name).
* Per-weapon rows come from demos only; matches recovered from a lost log have no weapon breakdown.
* Nicknames are identity-weak by nature: `HMAC(ip)` + nick-change events cluster them, but shared
  IPs (LAN parties, CGNAT, VPNs) can still merge distinct humans. `player.merged_into` is provided
  for manual merges; ELO/Glicko is not computed yet (schema column exists).
* Q2Admin *can* emit structured event logs (`q2a_log.cfg`, opened in append mode) but that is a
  separate admin feed — this project does not require it and never depends on it.

## Security and privacy

* Raw IPs are never written to `api/` or to the UI: only `HMAC-SHA256(ip, secret)` truncated to 16 hex
  chars, stored in `data_dir/secret.key` (0600). Deleting that key makes old hashes unreproducible.
* Log snapshots are written `0600` into a `0700` directory.
* The generated nginx vhost denies `/logs/`.
* Console chat is parsed to identify players only; it is not stored and not published.

## Layout

```
src/q2openstats/     config, db, mvd2 (demo parser), logparse, ingest, build, snapshot, report,
                     doctor, cli
web/                 index.html, app.css, app.js  — the SPA (copied to web_dir by install-web)
systemd/*.in         unit templates (@USER@, @LOG@, @DEMOS@, limits) rendered by `q2openstats systemd`
nginx/               example vhost
docs/                CONFIG, MVD2-FORMAT, DATA-MODEL, PIPELINE, DEPLOY
tests/               Python + Node tests, synthetic fixtures (no server data in the repo)
examples/            example config
```

## License

MIT — see [LICENSE](LICENSE).

---

## Быстрый старт (RU)

```bash
./q2openstats init          # сам найдёт demos/ и логи, пишет q2openstats.conf (pip не нужен)
q2openstats doctor          # что нашлось и что парсится
q2openstats run             # демки + логи -> SQLite -> api/*.json
q2openstats install-web     # SPA в web_dir
q2openstats nginx           # готовый vhost (стата на /, демки на /demos/)
sudo q2openstats systemd --write && sudo systemctl daemon-reload \
  && sudo systemctl enable --now q2openstats.path q2openstats.timer q2openstats-snapshot.timer
```

Скрипты переживают перезапись лога (`inode`/`offset` + полный перескан), делают снимки логов
и никогда не публикуют IP. Вопросы по формату демки — в `docs/MVD2-FORMAT.md`.

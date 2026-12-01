import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
import fixgen
from q2openstats import build, config, db, ingest, report, snapshot


class TestPipeline(unittest.TestCase):
    """init -> ingest -> build -> report, плюс идемпотентность и смена базы ссылок."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="q2os-pipe-")
        self.demos = os.path.join(self.tmp, "demos")
        self.logs = os.path.join(self.tmp, "logs")
        fixgen.write_demo(os.path.join(self.demos, "FAKE___OpenTDM___LT_20260101-100000_fakearena.mvd2.gz"))
        fixgen.write_log(os.path.join(self.logs, "ping.log"), "new")
        fixgen.write_log(os.path.join(self.logs, "old.log"), "old")
        self.cfg = config.Config(demos=self.demos, logs=[os.path.join(self.logs, "ping.log"),
                                                         os.path.join(self.logs, "old.log")],
                                 data_dir=os.path.join(self.tmp, "var"),
                                 web_dir=os.path.join(self.tmp, "www"),
                                 demo_base="http://example.test/", site_url="http://example.test/",
                                 server_name="test")
        self.cfg._defaults()
        self.con = db.connect(self.cfg)

    def test_ingest_and_build(self):
        idx = ingest.index_keys(self.cfg)
        self.assertIn("20260101-100000_fakearena", idx)     # реальное имя с диска, а не из лога
        s = ingest.ingest_demos(self.cfg, self.con, verbose=False)
        self.assertEqual(s["ok"], 1)
        for p in self.cfg.logs:
            ingest.ingest_log(self.cfg, self.con, p, demo_index=idx, verbose=False)
        st = db.stats(self.con)
        self.assertEqual(st["matches"], 4)   # 3 из ping.log + 1 из old.log, одна строка смержена с демкой
        self.assertEqual(st["from_demos"], 1)
        self.assertEqual(st["from_logs"], 4)
        row = self.con.execute("SELECT * FROM match WHERE key='20260101-100000_fakearena'").fetchone()
        self.assertTrue(row["src_demo"] and row["src_log"])  # демка и лог — одна строка
        self.assertEqual(row["demo_name"], "FAKE___OpenTDM___LT_20260101-100000_fakearena.mvd2.gz")
        self.assertTrue(row["ts_end"])                      # пришло из лога
        self.assertEqual(row["duration_s"], 600)
        self.assertEqual(row["verify"], "ok")
        r = build.build(self.cfg, self.con, verbose=False)
        self.assertGreater(r["files"], 0)
        api = os.path.join(self.cfg.web_dir, "api")
        for f in ("summary.json", "matches.json", "players.json", "monthly/2026-01.json",
                  "match/20260101-100000_fakearena.json", "player/alice.json"):
            self.assertTrue(os.path.exists(os.path.join(api, f)), f)
        card = json.load(open(os.path.join(api, "match/20260101-100000_fakearena.json")))
        self.assertEqual(card["match"]["winner_nick"], "alice")
        self.assertEqual([p["nick"] for p in card["players"]], ["alice", "bob"])
        self.assertTrue(card["frags"][0]["ts"])             # абсолютное время из лога
        summ = json.load(open(os.path.join(api, "summary.json")))
        self.assertEqual(summ["totals"]["matches"], 4)

    def test_idempotent(self):
        self.test_ingest_and_build()
        files0 = sum(len(fs) for _, _, fs in os.walk(os.path.join(self.cfg.web_dir, "api")))
        r1 = build.build(self.cfg, self.con, verbose=False)          # ничего не поменялось
        self.assertEqual(r1["files"], 0)
        s = ingest.ingest_demos(self.cfg, self.con, verbose=False)
        self.assertEqual((s["ok"], s["skip"]), (0, 1))               # повтор пропущен
        st = db.stats(self.con)
        self.assertEqual(st["matches"], 4)
        files1 = sum(len(fs) for _, _, fs in os.walk(os.path.join(self.cfg.web_dir, "api")))
        self.assertEqual(files0, files1)

    def test_log_tail_incremental(self):
        self.test_ingest_and_build()
        p = self.cfg.logs[0]
        with open(p, "a", encoding="latin1") as f:
            f.write("A [2026-01-01 11:00:00] Match Settings:\n"
                    "A [2026-01-01 11:00:00] Game mode: Team Deathmatch\n"
                    "A [2026-01-01 11:00:00] Recording local MVD to demos/FAKE_x_20260101-110000_fakearena.mvd2.gz\n"
                    "A [2026-01-01 11:10:00] Timelimit hit. Match ended.\n"
                    "A [2026-01-01 11:10:00] carol wins, 7 to 2.\n")
        before = db.stats(self.con)["matches"]
        ingest.ingest_log(self.cfg, self.con, p, demo_index={}, verbose=False)
        self.assertEqual(db.stats(self.con)["matches"], before + 1)  # дочитан только хвост

    def test_truncated_log_resyncans(self):
        self.test_ingest_and_build()
        p = self.cfg.logs[0]
        with open(p, "w", encoding="latin1") as f:           # серwet overwrite при рестарте
            f.write(fixgen.LOG_NEW[:2000])
        ingest.ingest_log(self.cfg, self.con, p, demo_index={}, force=False, verbose=False)
        st = db.stats(self.con)
        self.assertEqual(st["matches"], 4)                    # дублей и «призраков» нет
        ghosts = self.con.execute("SELECT COUNT(*) FROM match WHERE key LIKE 'log%'").fetchone()[0]
        self.assertEqual(ghosts, 0)

    def test_force_rescan_is_idempotent(self):
        self.test_ingest_and_build()
        before = db.stats(self.con)
        idx = ingest.index_keys(self.cfg)
        ingest.ingest_demos(self.cfg, self.con, force=True, verbose=False)   # переразбор всех демок
        for p in self.cfg.logs:
            ingest.ingest_log(self.cfg, self.con, p, demo_index=idx, force=True, verbose=False)
        after = db.stats(self.con)
        self.assertEqual(before, after)          # ни дублей, ни новых строк

    def test_aborted_when_next_match_started(self):
        # матч начался, демку пишет, но не закончился -> следующий Match Settings делает его aborted
        self.test_ingest_and_build()
        p = self.cfg.logs[0]
        with open(p, "a", encoding="latin1") as f:
            f.write("A [2026-01-01 12:00:00] Match Settings:\n"
                    "A [2026-01-01 12:00:00] Recording local MVD to demos/FAKE_20260101-120000_fakearena.mvd2.gz\n"
                    "A [2026-01-01 12:05:00] Match Settings:\n"
                    "A [2026-01-01 12:05:00] Recording local MVD to demos/FAKE_20260101-120500_fakearena.mvd2.gz\n"
                    "A [2026-01-01 12:15:00] Timelimit hit. Match ended.\n"
                    "A [2026-01-01 12:15:00] dana wins, 9 to 4.\n")
        ingest.ingest_log(self.cfg, self.con, p, demo_index={}, verbose=False)
        r = self.con.execute("SELECT status FROM match WHERE key='20260101-120000_fakearena'").fetchone()
        self.assertEqual(r["status"], "aborted")
        r2 = self.con.execute("SELECT status FROM match WHERE key='20260101-120500_fakearena'").fetchone()
        self.assertEqual(r2["status"], "finished")

    def test_demo_url_base_switch(self):
        self.test_ingest_and_build()
        self.cfg.demo_base = "http://example.test/demos/"
        n = db.normalize_demo_urls(self.con, self.cfg.demo_base)
        self.assertEqual(n, 1)
        row = self.con.execute("SELECT demo_url FROM match WHERE demo_name IS NOT NULL").fetchone()
        self.assertTrue(row["demo_url"].startswith("http://example.test/demos/"))
        r = build.build(self.cfg, self.con, verbose=False)
        self.assertGreater(r["files"], 0)                     # карточки пересобраны

    def test_snapshot_and_report(self):
        self.test_ingest_and_build()
        out = snapshot.take(self.cfg, verbose=False)
        self.assertEqual(len(out["written"]), 2)              # оба лога
        self.assertTrue(all(f.endswith(".gz") for f in out["written"]))
        size = sum(os.path.getsize(f) for f in out["written"])
        self.assertGreater(size, 0)
        rep = report.make(self.cfg, self.con)
        text = open(rep["path"], encoding="utf-8").read()
        for need in ("Лестница", "alice", "Карты", "Активность по месяцам"):
            self.assertIn(need, text)


if __name__ == "__main__":
    unittest.main()

import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
import fixgen
from q2openstats.logparse import parse_log


class TestLogNew(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matches, cls.events = parse_log(fixgen.LOG_NEW)

    def test_three_matches(self):
        self.assertEqual([m.key for m in self.matches],
                         ["20260101-100000_fakearena", "20260101-101300_fakearena",
                          "20260101-102100_fakearena"])

    def test_finished_match_fields(self):
        m = self.matches[0]
        self.assertEqual((m.status, m.winner, m.score_a, m.score_b), ("finished", "alice", 5, 1))
        self.assertEqual(m.mode, "team_deathmatch")
        self.assertEqual(m.timelimit, 10)
        self.assertEqual(m.demo_raw, "FAKE___OpenTDM___LT_20260101-100000_fakearena.mvd2.gz")
        self.assertEqual(m.ts_start, "2026-01-01 10:00:00")   # из Recording-строки
        self.assertEqual(m.ts_end, "2026-01-01 10:10:00")
        self.assertEqual(len(m.frags), 3)
        self.assertTrue(all(f["ts"] for f in m.frags))        # абсолютное время есть

    def test_orphan_stats_attributed_to_winner(self):
        m = self.matches[0]
        # в фикстуре у bob потеряна строка «Stats for bob:» — блок должен достаться победителю?
        # нет: сирота привязывается только если score совпадает со score_a победителя
        self.assertIn("alice", m.stats)
        self.assertEqual(m.stats["alice"][1][:3], ["5", "2", "0"])
        self.assertEqual(len(m.orphan), 1)                    # несовпадающая осталась сиротой

    def test_canceled_and_forfeit(self):
        self.assertEqual(self.matches[1].status, "canceled")
        self.assertEqual(self.matches[2].status, "forfeit")
        self.assertEqual(self.matches[2].winner, "bob")       # «wins by forfeit!» с восклицательным

    def test_identity_events(self):
        kinds = [e["kind"] for e in self.events]
        for k in ("conn", "client", "rename", "chat"):
            self.assertIn(k, kinds)
        ren = [e for e in self.events if e["kind"] == "rename"][0]
        self.assertEqual((ren["nick"], ren["new"], ren["ip"]), ("alice", "alice2", "192.0.2.10"))
        self.assertNotIn("cratered", [e.get("detail", "") for e in self.events if e["kind"] == "chat"])

    def test_team_and_captain(self):
        m = self.matches[0]
        self.assertEqual(m.teams["alice"], "Hometeam")
        self.assertIn("alice", m.captains)


class TestLogOld(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matches, cls.events = parse_log(fixgen.LOG_OLD)

    def test_old_prefix(self):
        m = self.matches[0]
        self.assertEqual(m.ts_start, "2026-01-02 11:01:00")   # секунд нет -> добиты :00
        self.assertEqual((m.status, m.winner, m.score_a), ("finished", "alice", 1))

    def test_chat_guessed(self):
        self.assertIn("chat", [e["kind"] for e in self.events])
        self.assertNotIn("cratered", " ".join(e["detail"] for e in self.events if e["kind"] == "chat"))

    def test_orphan_attributed_to_winner(self):
        m = self.matches[0]
        self.assertIn("bob", m.stats)                 # у bob заголовок был
        self.assertIn("alice", m.stats)               # сирота (1/0) совпала со score_a=1
        self.assertEqual(m.stats["alice"][1][:2], ["1", "0"])
        self.assertEqual(len(m.orphan), 0)


if __name__ == "__main__":
    unittest.main()

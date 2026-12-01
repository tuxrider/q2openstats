import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
import fixgen
from q2openstats import mvd2


class TestMvd2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="q2os-demo-")
        cls.path = fixgen.write_demo(os.path.join(cls.tmp, "FAKE___OpenTDM___LT_20260101-100000_fakearena.mvd2.gz"))

    def test_header(self):
        d = mvd2.parse_demo(self.path)
        self.assertEqual(d["magic"], "MVD2")
        self.assertEqual(d["map_cs"], "fakearena")            # из CS_MODELS
        self.assertIn("Fake Arena", d["level_name"])          # из CS_NAME
        self.assertEqual(sorted(d["cs_players"]), ["alice", "bob"])   # из CS_PLAYERSKINS

    def test_bit7_hud_line_is_normalized(self):
        raw = mvd2.read_raw(self.path)
        self.assertIn(b"\xc9\xf4\xe5\xed", raw)               # «Item» со старшим битом
        text = mvd2.to_text(raw)
        self.assertIn("Item |", text)
        self.assertNotIn("\xc9", text)

    def test_stats(self):
        d = mvd2.parse_demo(self.path)
        p = {x["name"]: x for x in d["players"]}
        self.assertEqual(set(p), {"alice", "bob"})
        self.assertEqual((p["alice"]["kills"], p["alice"]["deaths"], p["alice"]["suicides"],
                          p["alice"]["dmg_dealt"], p["alice"]["score"]), (5, 2, 0, 1720, 5))
        self.assertEqual(p["bob"]["score"], 1)                # 3 kills - 2 suicides
        self.assertIn("railgun", p["alice"]["weapons"])
        self.assertEqual(p["alice"]["weapons"]["railgun"]["dealt"], "1600")
        self.assertNotIn("item", p["alice"]["weapons"])       # шапка не попала как оружие

    def test_frags_order_and_weapon_inference(self):
        d = mvd2.parse_demo(self.path, with_frags=True)
        fr = d["frag_log"]
        self.assertEqual([(f["victim"], f["killer"], f["suicide"]) for f in fr][:3],
                         [("alice", "bob", False), ("bob", None, True), ("alice", "bob", False)])
        self.assertEqual(fr[0]["weapon"], "railgun")          # выведено из глагола
        self.assertEqual(fr[2]["weapon"], "chaingun")         # взято из сообщения
        self.assertEqual(d["frags_suicides"], 1)

    def test_result_and_selfcheck(self):
        d = mvd2.parse_demo(self.path)
        self.assertEqual(d["result"]["status"], "finished")
        self.assertEqual(d["result"]["winner"], "alice")
        self.assertEqual((d["result"]["score_a"], d["result"]["score_b"]), (5, 1))
        self.assertEqual(d["verify"], "ok")                   # 5 == kills-suicides победителя
        self.assertEqual(d["key"], "20260101-100000_fakearena")

    def test_truncated_demo(self):
        p = os.path.join(self.tmp, "FAKE___OpenTDM___LT_20260101-111111_fakearena.mvd2.gz")
        data = mvd2.read_raw(self.path)
        with open(p + ".gz", "wb") as f:
            import gzip; f.write(gzip.compress(data[:120]))
        d = mvd2.parse_demo(p + ".gz")
        self.assertEqual(d["result"]["status"], "aborted")    # обрывок без финала

    def test_not_mvd2(self):
        p = os.path.join(self.tmp, "junk.mvd2")
        with open(p, "wb") as f:
            f.write(b"IDSP" + b"\x00" * 200)
        d = mvd2.parse_demo(p)
        self.assertNotEqual(d["magic"], "MVD2")
        self.assertEqual(d["result"]["status"], "aborted")


if __name__ == "__main__":
    unittest.main()

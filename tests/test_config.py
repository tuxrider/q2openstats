import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
import fixgen
from q2openstats import config


class TestConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="q2os-cfg-")
        self.demos = os.path.join(self.tmp, "demos")
        self.logs = os.path.join(self.tmp, "logs")
        fixgen.write_demo(os.path.join(self.demos, "FAKE___OpenTDM___LT_20260101-100000_fakearena.mvd2.gz"))
        fixgen.write_log(os.path.join(self.logs, "ping.log"))

    def test_ini_roundtrip(self):
        cfg = config.Config(demos=self.demos, logs=[os.path.join(self.logs, "ping.log")],
                            data_dir=os.path.join(self.tmp, "var"),
                            web_dir=os.path.join(self.tmp, "www"),
                            site_url="http://198.51.100.7/", server_name="slq2-1", server_port=27911,
                            min_interval=45)
        path = os.path.join(self.tmp, "q2openstats.conf")
        cfg.save(path)
        back = config.Config.load(path, discover=False)
        self.assertEqual(back.demos, self.demos)
        self.assertEqual(back.logs, [os.path.join(self.logs, "ping.log")])
        self.assertEqual(back.server_port, 20000 + 7911)
        self.assertEqual(back.min_interval, 45)
        self.assertEqual(back.demo_base, "http://198.51.100.7/demos/")   # выводится из site_url
        self.assertEqual(back.site_url, "http://198.51.100.7/")

    def test_env_override(self):
        os.environ["Q2OS_DEMO_BASE"] = "https://q2.example/d/"
        os.environ["Q2OS_DATA_DIR"] = os.path.join(self.tmp, "var2")
        os.environ["Q2OS_WEB_DIR"] = os.path.join(self.tmp, "www2")
        try:
            cfg = config.Config.load(os.path.join(self.tmp, "missing.conf"), discover=False)
            self.assertEqual(cfg.demo_base, "https://q2.example/d/")
        finally:
            for k in ("Q2OS_DEMO_BASE", "Q2OS_DATA_DIR", "Q2OS_WEB_DIR"):
                os.environ.pop(k, None)

    def test_discovery(self):
        g = config.discover_server(self.tmp)
        self.assertEqual(g["demos"], self.demos)
        self.assertIn(os.path.join(self.logs, "ping.log"), g["logs"])

    def test_defaults_without_conf(self):
        cfg = config.Config(demos=self.demos, logs=[os.path.join(self.logs, "ping.log")],
                            data_dir=os.path.join(self.tmp, "v"), web_dir=os.path.join(self.tmp, "w"))
        cfg._defaults()
        self.assertTrue(cfg.demo_base.endswith("/demos/"))
        self.assertTrue(cfg.site_url.endswith("/"))

    def test_multiple_logs_in_ini(self):
        path = os.path.join(self.tmp, "multi.conf")
        with open(path, "w") as f:
            f.write("[paths]\n"
                    f"demos = {self.demos}\n"
                    f"logs = {self.logs}/ping.log, {self.logs}/old.log\n"
                    f"data_dir = {self.tmp}/v\nweb_dir = {self.tmp}/w\n")
        cfg = config.Config.load(path, discover=False)
        self.assertEqual(len(cfg.logs), 2)


if __name__ == "__main__":
    unittest.main()

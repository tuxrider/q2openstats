import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src")); sys.path.insert(0, os.path.dirname(__file__))
import fixgen


def run(*args, env=None, expect=0):
    e = dict(os.environ); e["PYTHONPATH"] = os.path.join(ROOT, "src")
    if env: e.update(env)
    p = subprocess.run([sys.executable, "-m", "q2openstats", *args], capture_output=True,
                       text=True, env=e, cwd=ROOT)
    if expect is not None:
        assert p.returncode == expect, f"{args} rc={p.returncode}\n{p.stdout}\n{p.stderr}"
    return p.stdout


class TestCli(unittest.TestCase):
    def test_init_doctor_run_stats(self):
        tmp = tempfile.mkdtemp(prefix="q2os-cli-")
        demos, logs = os.path.join(tmp, "demos"), os.path.join(tmp, "logs")
        fixgen.write_demo(os.path.join(demos, "FAKE___OpenTDM___LT_20260101-100000_fakearena.mvd2.gz"))
        fixgen.write_log(os.path.join(logs, "ping.log"))
        conf = os.path.join(tmp, "q2openstats.conf")
        out = run("init", "--path", conf, "--demos", demos, "--data-dir", os.path.join(tmp, "var"),
                  "--web-dir", os.path.join(tmp, "www"), "--site-url", "http://cli.test/")
        self.assertIn("[paths]", out)
        # автопоиск должен был найти фикстуры
        self.assertIn(demos, open(conf).read())
        out = run("-c", conf, "doctor")
        self.assertIn("демок найдено: 1", out)
        self.assertIn("пробный разбор", out)
        run("-c", conf, "run", "--force")
        st = json.loads(run("-c", conf, "stats"))
        # фикстурный лог даёт 3 матча; один из них смержен с демкой
        self.assertEqual(st["matches"], 3)
        self.assertEqual(st["from_demos"], 1)
        self.assertEqual(st["from_logs"], 3)
        api = os.path.join(tmp, "www", "api")
        for f in ("summary.json", "matches.json", "players.json", "monthly/2026-01.json",
                  "match/20260101-100000_fakearena.json"):
            self.assertTrue(os.path.exists(os.path.join(api, f)), f)
        out = run("-c", conf, "install-web")
        self.assertIn("index.html", " ".join(os.listdir(os.path.join(tmp, "www"))))
        out = run("-c", conf, "nginx")
        self.assertIn("root  " + os.path.join(tmp, "www"), out)
        out = run("-c", conf, "systemd")
        for unit in ("q2openstats.service", "q2openstats.path", "q2openstats.timer",
                     "q2openstats-snapshot.service", "q2openstats-snapshot.timer"):
            self.assertIn(unit, out)
        self.assertIn(os.path.join(logs, "ping.log"), out)
        out = run("-c", conf, "snapshot")
        self.assertTrue(os.listdir(os.path.join(tmp, "var", "snapshots")))

    def test_missing_config_defaults(self):
        # без конфига doctor обязан запуститься и честно доложиться (rc=1, если источников нет)
        out = run("-c", "/nonexistent/q2openstats.conf", "doctor", expect=None)
        self.assertIn("q2openstats диагностика", out)
        self.assertIn("итог:", out)


if __name__ == "__main__":
    unittest.main()

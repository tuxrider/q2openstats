#!/usr/bin/env python3
"""Собирает маленький синтетический api/ из фикстур — чтобы тесты фронта
работали на чистой копии репозитория, без реального сервера и без приватных данных."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)
import fixgen                                    # noqa: E402
from q2openstats import build, config, db, ingest  # noqa: E402

OUT = os.path.join(HERE, "js", "fixtures")


def main():
    tmp = tempfile.mkdtemp(prefix="q2os-fixture-")
    demos = os.path.join(tmp, "demos")
    logs = os.path.join(tmp, "logs")
    for name in ("FAKE___OpenTDM___LT_20260101-100000_fakearena",
                 "FAKE___OpenTDM___LT_20260101-101300_fakearena",
                 "FAKE___OpenTDM___LT_20260102-110100_fakearena"):
        fixgen.write_demo(os.path.join(demos, name + ".mvd2.gz"))
    fixgen.write_log(os.path.join(logs, "ping.log"), "new")
    fixgen.write_log(os.path.join(logs, "old.log"), "old")

    cfg = config.Config(demos=demos, logs=[os.path.join(logs, "ping.log"), os.path.join(logs, "old.log")],
                        data_dir=os.path.join(tmp, "var"), web_dir=os.path.join(tmp, "www"),
                        demo_base="http://fixtures.test/demos/", site_url="http://fixtures.test/",
                        server_name="fixture")
    cfg._defaults()
    con = db.connect(cfg)
    idx = ingest.index_keys(cfg)
    ingest.ingest_demos(cfg, con, verbose=False)
    for p in cfg.logs:
        ingest.ingest_log(cfg, con, p, demo_index=idx, verbose=False)
    build.build(cfg, con, full=True, verbose=False)

    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(os.path.join(OUT, "js-fixtures-marker"), exist_ok=True)
    shutil.rmtree(os.path.join(OUT, "js-fixtures-marker"))
    shutil.copytree(os.path.join(cfg.web_dir, "api"), os.path.join(OUT, "api"))
    print(f"фикстуры api/: {os.path.getsize(os.path.join(OUT, 'api', 'summary.json'))} B summary.json, "
          f"{len(os.listdir(os.path.join(OUT, 'api', 'monthly')))} месяцев → {OUT}")
    shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

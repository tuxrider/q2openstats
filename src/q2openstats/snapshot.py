"""Снимки логов — страховка от «console-log перезаписался/пропал при рестарте»."""
from __future__ import annotations
import glob
import gzip
import os
import shutil
import subprocess
import time


def take(cfg, *, unit=None, verbose=True):
    dst = os.path.join(cfg.data_dir, "snapshots")
    os.makedirs(dst, exist_ok=True)
    os.chmod(dst, 0o700)
    ts = time.strftime("%Y%m%d-%H%M", time.gmtime())
    written = []
    for path in list(cfg.logs) + glob.glob(os.path.join(os.path.dirname(cfg.logs[0] if cfg.logs else "."),
                                                       "q2a-*.log")):
        if not path or not os.path.isfile(path):
            continue
        out = os.path.join(dst, f"{os.path.basename(path)}.{ts}.snap.gz")
        with open(path, "rb") as f, gzip.open(out, "wb", compresslevel=6) as g:
            shutil.copyfileobj(f, g)
        os.chmod(out, 0o600)
        written.append(out)
    if unit:                                        # вторая копия из журнала systemd
        try:
            r = subprocess.run(["journalctl", "-u", unit, "--since", "-25 hours",
                                "-o", "short-iso", "--no-pager"],
                               capture_output=True, text=True, timeout=120)
            if r.returncode == 0 and r.stdout:
                out = os.path.join(dst, f"journal.{unit}.{ts}.log.gz")
                with gzip.open(out, "wb", compresslevel=6) as g:
                    g.write(r.stdout.encode("utf-8", "replace"))
                os.chmod(out, 0o600)
                written.append(out)
        except (OSError, subprocess.SubprocessError) as e:
            if verbose:
                print(f"  snapshot: journalctl недоступен ({e})")
    cutoff = time.time() - cfg.snapshot_keep_days * 86400
    pruned = 0
    for f in glob.glob(os.path.join(dst, "*.gz")):
        if os.path.getmtime(f) < cutoff:
            os.remove(f)
            pruned += 1
    if verbose:
        print(f"  snapshot: {len(written)} файлов, удалено по давности {pruned} → {dst}")
    return {"written": written, "pruned": pruned, "dir": dst}

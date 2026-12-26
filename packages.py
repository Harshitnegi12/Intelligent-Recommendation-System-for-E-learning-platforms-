"""Installs the two packages in requirements.txt by itself the first time, so "py app.py" is the only command needed."""
import importlib.util
import pathlib
import subprocess
import sys


def ready():
    importlib.invalidate_caches()
    return all(importlib.util.find_spec(name) for name in ("flask", "waitress"))


def ensure():
    if ready():
        return
    print("First run: installing Flask and Waitress. This needs internet and takes about a minute.", flush=True)
    file = pathlib.Path(__file__).with_name("requirements.txt")
    done = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--no-warn-script-location", "-r", str(file)],
                          capture_output=True, text=True, errors="replace")
    if done.returncode == 0 and not ready():      # a new per-user packages folder is only seen by a fresh Python
        raise SystemExit(subprocess.run([sys.executable, *sys.argv]).returncode)
    if done.returncode:
        reason = (done.stderr or done.stdout or "").strip().splitlines()[-1:] or ["unknown"]
        raise SystemExit(f"\nThe packages could not be installed. Check the internet connection and run the same command again.\nReason: {reason[0]}\n")

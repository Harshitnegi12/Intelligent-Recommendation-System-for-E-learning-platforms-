"""The app with sample students, for a presentation:  py demo.py
It uses its own database (instance/demo.db), so your real data in instance/app.db stays separate."""
import pathlib
import runpy
import sys

if __name__ == "__main__":
    script = pathlib.Path(__file__).resolve().parent / "tools" / "seed_demo.py"
    sys.argv = [str(script), "--serve"]
    runpy.run_path(str(script), run_name="__main__")

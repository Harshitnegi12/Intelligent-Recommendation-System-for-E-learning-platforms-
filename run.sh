#!/bin/sh
# Mac / Linux:  sh run.sh        or  sh run.sh demo
cd "$(dirname "$0")" || exit 1
[ -d venv ] || python3 -m venv venv
venv/bin/python -c "import flask, waitress" 2>/dev/null || venv/bin/pip install -q --disable-pip-version-check -r requirements.txt || exit 1
if [ "$1" = demo ]; then exec venv/bin/python tools/seed_demo.py --serve; else exec venv/bin/python app.py; fi

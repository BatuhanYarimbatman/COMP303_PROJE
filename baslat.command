#!/bin/bash
# Mac icin, cift tiklayinca acilir
cd "$(dirname "$0")"
if [ -f .venv/bin/activate ]; then source .venv/bin/activate; fi
python3 -c "import requests, sklearn, pandas" 2>/dev/null || python3 -m pip install -r requirements.txt
python3 baslat.py

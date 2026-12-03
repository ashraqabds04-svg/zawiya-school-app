#!/bin/sh
python3 -m pip install -r requirements.txt
python3 -m uvicorn app:app --reload --host 127.0.0.1 --port 8000

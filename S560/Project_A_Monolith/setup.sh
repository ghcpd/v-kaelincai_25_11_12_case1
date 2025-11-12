#!/usr/bin/env bash
set -e
python -m venv .venv; .venv\Scripts\activate; pip install -r requirements.txt
echo "Setup completed for Project A"
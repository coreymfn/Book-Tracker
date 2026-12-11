#!/usr/bin/env bash
$ErrorActionPreference = "Stop"
python -m pip install -r requirements.txt
python -m pip install Pillow
python manage.py collectstatic --no-input
python manage.py migrate
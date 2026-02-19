#!/bin/bash

# Upgrade pip & install requirements
pip install --upgrade pip
pip install -r requirements.txt

# Collect static files (very important!)
python manage.py collectstatic --noinput --clear

# Run migrations (if you have database)
python manage.py migrate --noinput || echo "Migrations skipped (no db configured)"
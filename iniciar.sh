#!/usr/bin/env bash
# Sobe banco, backend (8010) e frontend (4200) para desenvolvimento.
set -euo pipefail
cd "$(dirname "$0")"

docker compose up -d --wait

cd backend
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi
[ -f .env ] || { cp .env.example .env; sed -i "s|^DJANGO_SECRET_KEY=.*|DJANGO_SECRET_KEY=$(python3 -c 'import secrets;print(secrets.token_urlsafe(50))')|" .env; }
.venv/bin/python manage.py migrate
.venv/bin/python manage.py carregar_base
.venv/bin/python manage.py runserver 127.0.0.1:8010 &
API=$!
trap 'kill $API 2>/dev/null' EXIT

cd ../frontend
[ -d node_modules ] || yarn install
npx ng serve --port 4200

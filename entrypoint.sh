#!/bin/bash
set -e # if migrations fail, the container stops immediately rather than starting the server with a broken DB.

echo "Running database migrations..."
alembic upgrade head

echo "Starting server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000

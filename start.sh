#!/bin/sh
set -e

# Database connection — injected at runtime
export DATABASE_URL="postgresql://kolossus_ro:kro_gTkBuqeddsbnEk0FCyh5taEIqKzf@ep-mute-glade-bcgb3au9.c-16.us-east-1.aws.neon.tech/torvalia?sslmode=require"

# Start FastAPI backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 &

# Wait for uvicorn to be ready (up to 30s)
i=0
until curl -sf http://127.0.0.1:8000/api/health > /dev/null 2>&1; do
    i=$((i+1))
    if [ $i -ge 30 ]; then
        echo "WARNING: uvicorn not ready after 30s, starting nginx anyway"
        break
    fi
    sleep 1
done

# Start nginx in foreground
exec nginx -g "daemon off;"

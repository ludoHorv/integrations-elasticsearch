#!/bin/sh
set -e

# inotify events don't cross the Windows bind mount; poll instead
export WATCHFILES_FORCE_POLLING=true

python -m uvicorn "scripts.app:app" \
        --reload \
        --host="0.0.0.0" \
        --port=5463 \
        --timeout-keep-alive=60 \
        &

cp /tmp/app/nginx.conf /etc/nginx/conf.d
npm install
npm run dev &

nginx -g 'daemon off;'

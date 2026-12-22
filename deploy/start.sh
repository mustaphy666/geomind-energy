#!/bin/bash
set -eu
: "${GEOMIND_ACCESS_KEYS:?Configure private access before starting}"
[[ "$PORT" =~ ^[0-9]{1,5}$ ]] || exit 1
sed "s/PORT_NUMBER/$PORT/" /srv/nginx.conf > /tmp/preview.conf
export GEOMIND_REQUIRE_AUTH=1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 &
api=$!
unset GEOMIND_ACCESS_KEYS
nginx -c /tmp/preview.conf -g 'daemon off;' &
web=$!
trap 'kill "$web" "$api" 2>/dev/null || true' EXIT
trap 'exit 0' TERM INT
wait -n
exit 1

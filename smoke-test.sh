#!/usr/bin/env bash
# Runs the image against a fake exporter and checks that /targets lists it.
set -euo pipefail
image=${1:?usage: smoke-test.sh IMAGE}
net=sd-smoke

cleanup() {
  docker rm -f sd-smoke-app sd-smoke-exporter >/dev/null 2>&1 || true
  docker network rm "$net" >/dev/null 2>&1 || true
}
trap cleanup EXIT
cleanup

docker network create --subnet 172.30.99.0/28 "$net" >/dev/null
docker run -d --name sd-smoke-exporter --network "$net" --ip 172.30.99.5 "$image" \
  sh -c 'mkdir /srv/m && echo "# HELP up test" > /srv/m/metrics && exec python -m http.server 9100 -d /srv/m' >/dev/null
sleep 2
docker run -d --name sd-smoke-app --network "$net" --ip 172.30.99.6 -p 127.0.0.1:18080:80 \
  -e NETWORK=172.30.99.0/28 -e PORTS=9100 -e TIMEOUT=1 -e SCAN_INTERVAL=5 "$image" >/dev/null

for _ in $(seq 30); do
  if curl -fsS http://127.0.0.1:18080/targets 2>/dev/null | grep -q '172.30.99.5:9100'; then
    echo "OK: exporter discovered"
    exit 0
  fi
  sleep 1
done
echo "FAIL: exporter not discovered" >&2
docker logs sd-smoke-app >&2
exit 1

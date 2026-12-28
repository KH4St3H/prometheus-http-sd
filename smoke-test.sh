#!/usr/bin/env bash
# Runs the image against a fake exporter and checks that /targets lists it,
# then stops the exporter and checks that it is dropped. Uses a fractional TIMEOUT.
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
  -e NETWORK=172.30.99.0/28 -e PORTS=9100 -e TIMEOUT=0.5 -e SCAN_INTERVAL=2 "$image" >/dev/null

# wait_for listed|dropped: succeeds once /targets answers and is in that state.
wait_for() {
  local body state
  for _ in $(seq 20); do
    if body=$(curl -fsS http://127.0.0.1:18080/targets 2>/dev/null); then
      state=dropped
      [[ $body == *172.30.99.5:9100* ]] && state=listed
      if [[ $state == "$1" ]]; then
        echo "OK: exporter $1"
        return 0
      fi
    fi
    sleep 1
  done
  echo "FAIL: exporter not $1" >&2
  docker logs sd-smoke-app >&2
  return 1
}

wait_for listed
docker rm -f sd-smoke-exporter >/dev/null
wait_for dropped

# prometheus-http-sd

Scans an IPv4 network for Prometheus exporters and serves what it finds in
[HTTP SD](https://prometheus.io/docs/prometheus/latest/http_sd/) format at `GET /targets` on port 80.

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `NETWORK` | `192.168.20.0/24` | CIDR to scan |
| `PORTS` | `8080, 9100, 9182` | Ports to try on each host |
| `SD_ENDPOINT` | `/metrics` | Path to request |
| `TIMEOUT` | see below | Per-request timeout, whole seconds |
| `SCAN_INTERVAL` | `300` | Seconds between scans |

Always set `TIMEOUT` (for example `1`). The code's default of `0.5` is truncated
to `0`, which aiohttp treats as no timeout. Fractional values are rejected at startup.

Targets are kept until the process restarts, even if they stop responding.

## Prometheus

```yaml
scrape_configs:
  - job_name: http-sd
    http_sd_configs:
      - url: http://prometheus-http-sd.observability.svc/targets
```

## Images

Pushes to `main` publish `latest` and `sha-<commit>` to
`ghcr.io/kh4st3h/prometheus-http-sd`. A tag such as `v1.0.0` publishes `1.0.0` and `1.0`.

To test an image locally: `./smoke-test.sh IMAGE`

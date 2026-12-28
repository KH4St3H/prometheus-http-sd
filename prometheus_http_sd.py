import os
import re
import json
import asyncio
import ipaddress

from aiohttp import web, ClientSession, ClientTimeout


NETWORK = os.getenv('NETWORK', '192.168.20.0/24')
PORTS   = os.getenv('PORTS', '8080, 9100, 9182')
PORTS = list(map(int, re.findall(r'(\d+)', PORTS)))
ENDPOINT = os.getenv('SD_ENDPOINT', '/metrics')
TIMEOUT = float(os.getenv('TIMEOUT', 0.5))  # seconds, may be fractional
SCAN_INTERVAL = int(os.getenv('SCAN_INTERVAL', 300)) # Seconds between rescans

CONCURRENCY = 100  # max concurrent requests


discovered_targets = set()
lock = asyncio.Lock()


async def check_metrics(session: ClientSession, ip: str, port: int):
    """Try fetching the /metrics endpoint."""
    url = f"http://{ip}:{port}{ENDPOINT}"
    try:
        async with session.get(url, timeout=ClientTimeout(total=TIMEOUT)) as resp:
            if resp.status == 200:
                text = await resp.text()
                # Optionally check if it looks like Prometheus metrics
                if "# HELP" in text or "# TYPE" in text:
                    return ip, port, True
                return ip, port, False
    except Exception:
        pass
    return ip, port, False


async def worker(queue: asyncio.Queue, session: ClientSession, results: set):
    """Worker that processes items from the queue."""
    while True:
        ip, port = await queue.get()
        result = await check_metrics(session, ip, port)
        if result[2]:  # found metrics
            results.add((ip, port))
        queue.task_done()

async def scan_network():
    print(f"[*] Scanning {NETWORK} for '{ENDPOINT}' endpoints on ports {PORTS}...\n")

    queue = asyncio.Queue()
    results = set()

    # fill the queue
    for ip in ipaddress.IPv4Network(NETWORK, strict=False):
        if ip.packed[-1] in (0, 255):  # skip broadcast/network
            continue
        for port in PORTS:
            queue.put_nowait((str(ip), port))

    timeout = ClientTimeout(total=TIMEOUT)
    connector = None

    async with ClientSession(timeout=timeout, connector=connector) as session:
        tasks = [
            asyncio.create_task(worker(queue, session, results))
            for _ in range(CONCURRENCY)
        ]
        await queue.join()

        for t in tasks:
            t.cancel()

    async with lock:
        global discovered_targets
        discovered_targets = results  # replace, so dead targets are dropped

    print(f"[*] Scan complete. Found {len(results)} /metrics endpoints.")



async def periodic_scan():
    """Run scans in the background periodically."""
    while True:
        await scan_network()
        await asyncio.sleep(SCAN_INTERVAL)


async def handle_discovery(request):
    """Serve discovered targets in Prometheus HTTP-SD format."""
    async with lock:
        targets = discovered_targets.copy()

    # Prometheus HTTP-SD format: list of target groups
    hosts = {target[0]:set() for target in targets}
    for host, port in targets:
        hosts[host].add(port)

    response = [
            {"targets": [f'{host}:{port}' for port in hosts[host]], "labels": {"job": "http-sd"}} for host in hosts
    ]
    return web.Response(
        text=json.dumps(response, indent=2),
        content_type="application/json"
    )


async def start_server():
    """Start the HTTP server and background scanner."""
    app = web.Application()
    app.add_routes([web.get("/targets", handle_discovery)])

    # Start the periodic background scan
    asyncio.create_task(periodic_scan())

    print("[*] Serving Prometheus HTTP SD on http://0.0.0.0:80/targets")
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", 80)
    await site.start()

    # Keep running forever
    while True:
        await asyncio.sleep(3600)


if __name__ == "__main__":
    try:
        asyncio.run(start_server())
    except KeyboardInterrupt:
        print("\n[*] Shutting down...")


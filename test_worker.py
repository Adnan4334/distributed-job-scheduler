# =============================================================
# Distributed Job Scheduler — Test Worker Launcher
# Author : Shaikh Adnan Iqbal
# GitHub : https://github.com/Adnan4334
# License: MIT — Copyright (c) 2024 Shaikh Adnan Iqbal
# =============================================================
"""
Spawns multiple test worker nodes in ONE process, so you can try the
scheduler without opening several terminals.

Usage:
    python test_worker.py                       # 3 workers, capacity 2 each
    python test_worker.py --count 5 --capacity 3
    python test_worker.py --master http://127.0.0.1:5000

Requires the master server (python app.py) to be running.
Press Ctrl+C to stop all workers.
"""
import argparse
import time
import logging
import random

from worker import Worker

log = logging.getLogger('TestWorkers')
logging.basicConfig(level=logging.INFO, format='%(asctime)s [TestWorkers] %(levelname)s %(message)s')

USED_NAMES = set()


def unique_name(base: str) -> str:
    i = 1
    while f"{base}-{i}" in USED_NAMES:
        i += 1
    name = f"{base}-{i}"
    USED_NAMES.add(name)
    return name


def main():
    parser = argparse.ArgumentParser(description='Spawn multiple test worker nodes in one process')
    parser.add_argument('--count', type=int, default=3, help='How many workers to start (default 3)')
    parser.add_argument('--master', default='http://127.0.0.1:5000', help='Master server URL')
    parser.add_argument('--capacity', type=int, default=2, help='Max concurrent jobs per worker')
    parser.add_argument('--prefix', default='TestWorker', help='Name prefix for the workers')
    args = parser.parse_args()

    workers = []
    for _ in range(max(1, args.count)):
        name = unique_name(args.prefix)
        cap = max(1, args.capacity + random.randint(0, 1))  # slight variety
        w = Worker(name, args.master, cap)
        workers.append(w)
        w.register()
        import threading
        threading.Thread(target=w._heartbeat_loop, daemon=True).start()
        threading.Thread(target=w._poll_loop, daemon=True).start()
        log.info(f"Test worker '{name}' online (capacity={cap})")
        time.sleep(0.5)

    log.info(f"{len(workers)} test workers running against {args.master}. Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log.info("Stopping all test workers...")
        for w in workers:
            w._stop.set()


if __name__ == '__main__':
    main()

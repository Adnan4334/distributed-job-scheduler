# =============================================================
# Distributed Job Scheduler — Worker Node
# Author : Shaikh Adnan Iqbal
# GitHub : https://github.com/Adnan4334
# License: MIT — Copyright (c) 2024 Shaikh Adnan Iqbal
# =============================================================
"""
Distributed Job Scheduler - Worker Node
Usage: python worker.py --name Worker-1 --master http://127.0.0.1:5000 --capacity 2
"""
import argparse
import os
import threading
import time
import math
import random
import logging
import socket
import requests
import psutil

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(name)s] %(levelname)s %(message)s')
log = logging.getLogger('Worker')

WORKER_TOKEN = os.environ.get('WORKER_TOKEN', 'worker-secret-token')
WORKER_HEADERS = {'X-Worker-Token': WORKER_TOKEN}

# ------------------------------------------------------------------ #                                                        #
# ------------------------------------------------------------------ #
def task_batch_calculation(payload: str) -> str:
    """Compute primes up to N and a matrix determinant."""
    n = int(payload.strip()) if payload.strip().isdigit() else 5000
    # Sieve of Eratosthenes
    sieve = [True] * (n + 1)
    sieve[0] = sieve[1] = False
    for i in range(2, int(math.sqrt(n)) + 1):
        if sieve[i]:
            for j in range(i*i, n+1, i):
                sieve[j] = False
    primes = [i for i, v in enumerate(sieve) if v]
    # 4x4 matrix determinant (Sarrus)
    size = 4
    mat = [[random.randint(1, 10) for _ in range(size)] for _ in range(size)]
    def det(m):
        if len(m) == 1:
            return m[0][0]
        return sum(
            ((-1)**c) * m[0][c] * det([row[:c]+row[c+1:] for row in m[1:]])
            for c in range(len(m))
        )
    d = det(mat)
    return f"Found {len(primes)} primes up to {n}. Matrix det={d}. Matrix={mat}"

def task_data_processing(payload: str) -> str:
    """Simulate CSV/text batch processing."""
    lines = payload.strip().split('\n') if payload.strip() else [f"row_{i},val_{i}" for i in range(20)]
    results = []
    for line in lines:
        parts = line.split(',')
        results.append(f"Processed: {parts}")
    time.sleep(random.uniform(1, 3))
    return f"Processed {len(results)} records.\nSample: {results[:3]}"

def task_file_analysis(payload: str) -> str:
    """Simulate file/text analysis: word count, char frequency."""
    text = payload if payload else "The quick brown fox jumps over the lazy dog " * 10
    words = text.split()
    freq = {}
    for ch in text.lower():
        if ch.isalpha():
            freq[ch] = freq.get(ch, 0) + 1
    top5 = sorted(freq.items(), key=lambda x: -x[1])[:5]
    time.sleep(random.uniform(0.5, 2))
    return f"Words: {len(words)}, Chars: {len(text)}, Top-5 freq: {top5}"

def task_custom_command(payload: str) -> str:
    """URL health check or simulated failure for retry testing."""
    if not payload:
        payload = 'https://httpbin.org/get'
    if payload.strip().lower() == 'fail':
        raise RuntimeError("Simulated task failure for retry testing!")
    try:
        resp = requests.get(payload.strip(), timeout=5)
        return f"URL: {payload.strip()} | Status: {resp.status_code} | Size: {len(resp.content)} bytes"
    except Exception as e:
        raise RuntimeError(f"URL check failed: {e}")

TASK_HANDLERS = {
    'batch_calculation': task_batch_calculation,
    'data_processing':   task_data_processing,
    'file_analysis':     task_file_analysis,
    'custom_command':    task_custom_command,
}

# ------------------------------------------------------------------ #
#  Worker                                                               #
# ------------------------------------------------------------------ #
class Worker:
    def __init__(self, name: str, master: str, capacity: int):
        self.name = name
        self.master = master.rstrip('/')
        self.capacity = capacity
        self.active_jobs: set = set()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self.worker_id = None

    def _post(self, path, data):
        try:
            r = requests.post(f"{self.master}{path}", json=data, headers=WORKER_HEADERS, timeout=5)
            return r.json()
        except Exception as e:
            log.error(f"POST {path} failed: {e}")
            return {}

    def _get(self, path):
        try:
            r = requests.get(f"{self.master}{path}", headers=WORKER_HEADERS, timeout=5)
            return r.json()
        except Exception as e:
            log.error(f"GET {path} failed: {e}")
            return {}

    def register(self):
        host = socket.gethostname()
        resp = self._post('/api/workers/register', {
            'name': self.name, 'host': host, 'capacity': self.capacity
        })
        self.worker_id = resp.get('worker_id')
        log.info(f"Registered as '{self.name}' (id={self.worker_id}) | capacity={self.capacity}")

    def _heartbeat_loop(self):
        while not self._stop.is_set():
            with self._lock:
                active = len(self.active_jobs)
            self._post('/api/workers/heartbeat', {
                'name': self.name,
                'active_jobs': active,
                'cpu_usage': psutil.cpu_percent(interval=None),
                'ram_usage': psutil.virtual_memory().percent,
            })
            time.sleep(5)

    def _poll_loop(self):
        while not self._stop.is_set():
            with self._lock:
                slots = self.capacity - len(self.active_jobs)
            if slots > 0:
                data = self._get(f'/api/workers/{self.name}/jobs')
                for job in data.get('jobs', []):
                    with self._lock:
                        if job['id'] not in self.active_jobs and len(self.active_jobs) < self.capacity:
                            self.active_jobs.add(job['id'])
                            t = threading.Thread(target=self._execute, args=(job,), daemon=True)
                            t.start()
            time.sleep(2)

    def _execute(self, job):
        jid = job['id']
        jname = job['name']
        task_type = job['task_type']
        payload = job.get('payload', '') or ''
        log.info(f"Executing job {jid} '{jname}' [{task_type}]")
        try:
            handler = TASK_HANDLERS.get(task_type)
            if not handler:
                raise ValueError(f"Unknown task type: {task_type}")
            output = handler(payload)
            status = 'Completed'
            log.info(f"Job {jid} completed.")
        except Exception as e:
            output = f"ERROR: {e}"
            status = 'Failed'
            log.error(f"Job {jid} failed: {e}")
        resp = self._post(f'/api/jobs/{jid}/result', {
            'status': status,
            'output_log': output
        })
        if resp.get('ok') is False:
            log.warning(f"Job {jid} result rejected by master: {resp.get('reason', 'unknown')} "
                        f"(job was cancelled or re-queued elsewhere)")
        with self._lock:
            self.active_jobs.discard(jid)

    def run(self):
        self.register()
        hb = threading.Thread(target=self._heartbeat_loop, daemon=True)
        poll = threading.Thread(target=self._poll_loop, daemon=True)
        hb.start()
        poll.start()
        log.info(f"Worker '{self.name}' running. Press Ctrl+C to stop.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            log.info("Shutting down worker...")
            self._stop.set()

# ------------------------------------------------------------------ #
#  Entry point                                                          #
# ------------------------------------------------------------------ #
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Distributed Job Scheduler - Worker Node')
    parser.add_argument('--name',     required=True,  help='Unique worker name (e.g. Worker-1)')
    parser.add_argument('--master',   default='http://127.0.0.1:5000', help='Master server URL')
    parser.add_argument('--capacity', type=int, default=2, help='Max concurrent jobs')
    args = parser.parse_args()
    Worker(args.name, args.master, args.capacity).run()

# =============================================================
# Distributed Job Scheduler — Background Scheduler
# Author : Shaikh Adnan Iqbal
# GitHub : https://github.com/Adnan4334
# License: MIT — Copyright (c) 2024 Shaikh Adnan Iqbal
# =============================================================
import threading
import time
import logging
from datetime import datetime, timedelta
from db import query
from config import Config

log = logging.getLogger(__name__)

class Scheduler:
    def __init__(self):
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self):
        self._thread.start()
        log.info("Scheduler started.")

    def stop(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.is_set():
            try:
                self._mark_dead_workers()
                self._requeue_orphaned_jobs()
                self._retry_failed_jobs()
                self._dispatch_jobs()
            except Exception as e:
                log.error(f"Scheduler error: {e}")
            time.sleep(Config.SCHEDULER_INTERVAL_SECONDS)

    # ------------------------------------------------------------------ #
    #  Worker health                                                        #
    # ------------------------------------------------------------------ #
    def _mark_dead_workers(self):
        cutoff = datetime.now() - timedelta(seconds=Config.WORKER_TIMEOUT_SECONDS)
        query(
            "UPDATE workers SET status='offline' WHERE status='online' AND last_heartbeat < %s",
            (cutoff,), commit=True
        )

    def _requeue_orphaned_jobs(self):
        """Re-queue Running jobs whose worker just went offline."""
        orphans = query(
            """SELECT j.id, j.assigned_worker_id AS worker_id FROM jobs j
               JOIN workers w ON j.assigned_worker_id = w.id
               WHERE j.status='Running' AND w.status='offline'""",
            fetch='all'
        )
        for row in orphans:
            query(
                "UPDATE jobs SET status='Pending', assigned_worker_id=NULL, started_at=NULL WHERE id=%s",
                (row['id'],), commit=True
            )
            if row['worker_id']:
                query(
                    "UPDATE workers SET active_jobs=GREATEST(active_jobs-1,0) WHERE id=%s",
                    (row['worker_id'],), commit=True
                )
            log.warning(f"Re-queued orphaned job {row['id']}")

    # ------------------------------------------------------------------ #
    #  Retry logic                                                          #
    # ------------------------------------------------------------------ #
    def _retry_failed_jobs(self):
        failed = query(
            """SELECT id, retry_count, max_retries FROM jobs
               WHERE status='Failed' AND retry_count < max_retries
                 AND (output_log IS NULL OR output_log NOT LIKE 'Cancelled by user%')""",
            fetch='all'
        )
        for job in failed:
            query(
                "UPDATE jobs SET status='Pending', retry_count=retry_count+1, assigned_worker_id=NULL WHERE id=%s",
                (job['id'],), commit=True
            )
            log.info(f"Retrying job {job['id']} (attempt {job['retry_count']+1}/{job['max_retries']})")

    # ------------------------------------------------------------------ #
    #  Dispatch                                                             #
    # ------------------------------------------------------------------ #
    def _get_policy(self):
        row = query("SELECT value FROM settings WHERE key_name='scheduling_policy'", fetch='one')
        return row['value'] if row else 'priority_least_loaded'

    def _available_workers(self):
        return query(
            "SELECT * FROM workers WHERE status='online' AND active_jobs < capacity",
            fetch='all'
        )

    def _pending_jobs(self, policy):
        if policy == 'fcfs':
            return query(
                "SELECT * FROM jobs WHERE status='Pending' ORDER BY created_at ASC",
                fetch='all'
            )
        # priority_least_loaded: High > Medium > Low, then FIFO within same priority
        return query(
            """SELECT * FROM jobs WHERE status='Pending'
               ORDER BY FIELD(priority,'High','Medium','Low'), created_at ASC""",
            fetch='all'
        )

    def _pick_worker(self, workers, policy):
        if not workers:
            return None
        if policy == 'fcfs':
            return workers[0]
        # Least-loaded: lowest active_jobs, break ties by cpu_usage
        return min(workers, key=lambda w: (w['active_jobs'], w['cpu_usage']))

    def _dispatch_jobs(self):
        policy = self._get_policy()
        workers = self._available_workers()
        if not workers:
            return
        jobs = self._pending_jobs(policy)
        for job in jobs:
            workers = self._available_workers()   # refresh after each assignment
            worker = self._pick_worker(workers, policy)
            if not worker:
                break
            claimed = query(
                "UPDATE jobs SET status='Running', assigned_worker_id=%s, started_at=NOW() WHERE id=%s AND status='Pending'",
                (worker['id'], job['id']), fetch='rowcount', commit=True
            )
            if not claimed:
                continue   # job was cancelled/re-queued in between; skip it
            query(
                "UPDATE workers SET active_jobs=active_jobs+1 WHERE id=%s",
                (worker['id'],), commit=True
            )
            log.info(f"Dispatched job {job['id']} -> worker {worker['name']}")

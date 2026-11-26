# =============================================================
# Distributed Job Scheduler — Configuration
# Author : Shaikh Adnan Iqbal
# GitHub : https://github.com/Adnan4334
# License: MIT — Copyright (c) 2024 Shaikh Adnan Iqbal
# =============================================================
import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
    DB_HOST = os.environ.get('DB_HOST', '127.0.0.1')
    DB_PORT = int(os.environ.get('DB_PORT', 3306))
    DB_USER = os.environ.get('DB_USER', 'scheduler')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', 'scheduler123')
    DB_NAME = os.environ.get('DB_NAME', 'job_scheduler')
    WORKER_TIMEOUT_SECONDS = 10
    SCHEDULER_INTERVAL_SECONDS = 3

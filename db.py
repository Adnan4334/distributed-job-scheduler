# =============================================================
# Distributed Job Scheduler — Database Helper
# Author : Shaikh Adnan Iqbal
# GitHub : https://github.com/Adnan4334
# License: MIT — Copyright (c) 2024 Shaikh Adnan Iqbal
# =============================================================
import mysql.connector
from mysql.connector import pooling
from config import Config

_pool = None

def get_pool():
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name="scheduler_pool",
            pool_size=10,
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
            autocommit=False
        )
    return _pool

def get_conn():
    return get_pool().get_connection()

def query(sql, params=None, fetch=None, commit=False):
    """
    fetch=None  -> execute only (INSERT/UPDATE/DELETE), returns lastrowid
    fetch='one' -> fetchone()
    fetch='all' -> fetchall()
    fetch='rowcount' -> cur.rowcount (affected rows)
    """
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params or ())
        if fetch == 'one':
            result = cur.fetchone()
        elif fetch == 'all':
            result = cur.fetchall()
        elif fetch == 'rowcount':
            result = cur.rowcount
        else:
            result = cur.lastrowid
        if commit:
            conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

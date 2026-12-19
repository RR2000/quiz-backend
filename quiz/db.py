"""Postgres access: one small pool, rows as dicts, one transaction per `with tx() as cur`."""
from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

_pool = None


def init(cfg):
    global _pool
    if _pool is not None:
        _pool.close()
    _pool = ConnectionPool(
        kwargs={**cfg["DB"], "row_factory": dict_row, "application_name": "quiz", "connect_timeout": 5},
        min_size=1, max_size=cfg["DB_POOL_MAX"], open=False, name="quiz",
    )
    _pool.open(wait=False)


def close():
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def tx():
    with _pool.connection() as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                yield cur


def all_rows(sql, params=()):
    with tx() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def one(sql, params=()):
    with tx() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def run(sql, params=()):
    with tx() as cur:
        cur.execute(sql, params)
        return cur.rowcount


def ping():
    try:
        return one("SELECT 1 AS ok")["ok"] == 1
    except Exception:
        return False


__all__ = ["init", "close", "tx", "all_rows", "one", "run", "ping", "Jsonb"]

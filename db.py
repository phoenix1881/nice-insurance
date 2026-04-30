import mysql.connector
from flask import g, current_app


def get_db():
    """Return a per-request DB connection stored on Flask's g object."""
    if 'db' not in g:
        cfg = current_app.config
        g.db = mysql.connector.connect(
            host=cfg['DB_HOST'],
            port=cfg['DB_PORT'],
            user=cfg['DB_USER'],
            password=cfg['DB_PASSWORD'],
            database=cfg['DB_NAME'],
            autocommit=False,
            charset='utf8mb4',
        )
    return g.db


def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def query(sql, params=(), one=False):
    """Execute a SELECT and return rows as dicts."""
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params)
    result = cur.fetchone() if one else cur.fetchall()
    cur.close()
    return result


def execute(sql, params=()):
    """Execute an INSERT/UPDATE/DELETE; return lastrowid."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute(sql, params)
    last_id = cur.lastrowid
    cur.close()
    return last_id


def execute_many(statements):
    """
    Run multiple (sql, params) tuples inside a single transaction.
    Rolls back and re-raises on any error.
    """
    conn = get_db()
    cur = conn.cursor()
    try:
        for sql, params in statements:
            cur.execute(sql, params)
        conn.commit()
    except Exception:
        conn.rollback()
        cur.close()
        raise
    last_id = cur.lastrowid
    cur.close()
    return last_id

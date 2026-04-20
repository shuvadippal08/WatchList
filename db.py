import os
import mysql.connector
from mysql.connector import pooling
from dotenv import load_dotenv

load_dotenv()
_pool:pooling.MySQLConnectionPool | None = None

def _get_pool()->pooling.MySQLConnectionPool:
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name="watchlist_pool",
            pool_size=5,
            host=os.getenv("DB_HOST","localhost"),
            port=int(os.getenv("DB_PORT",3306)),
            user=os.getenv("DB_USER","root"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME","watchlist_db"),
            charset="utf8mb4",
            autocommit=False,
        )
    return _pool

def get_connection() -> mysql.connector.MySQLConnection:
    return _get_pool().get_connection()


def ping() -> bool:
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.fetchone()
        cur.close()
        conn.close()
        return True
    except Exception:
        return False


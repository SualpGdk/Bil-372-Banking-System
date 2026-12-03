"""Veri katmani: MySQL'e ODBC baglantisi ve transaction yonetimi."""
import os
from contextlib import contextmanager
import pyodbc


def _conn_str():
    return (
        f"DRIVER={{{os.getenv('BANKA_ODBC_DRIVER', 'MySQL ODBC 26.10 Unicode Driver')}}};"
        f"SERVER={os.getenv('BANKA_DB_HOST', '127.0.0.1')};"
        f"PORT={os.getenv('BANKA_DB_PORT', '3306')};"  # MySQL portunuz (DBeaver'da baglandiginiz port)
        f"DATABASE={os.getenv('BANKA_DB_NAME', 'bankacilik_db')};"
        f"UID={os.getenv('BANKA_DB_USER', 'root')};"
        f"PWD={os.getenv('BANKA_DB_PASSWORD', '123456')};"   # MySQL root sifreniz (varsa buraya yazin)
        "CHARSET=utf8mb4;"
    )


def get_conn():
    conn = pyodbc.connect(_conn_str(), autocommit=False)
    conn.setdecoding(pyodbc.SQL_CHAR, encoding="utf-8")
    conn.setdecoding(pyodbc.SQL_WCHAR, encoding="utf-8")
    conn.setencoding(encoding="utf-8")
    return conn


def query(sql, *params):
    """Tek seferlik SELECT; satir listesi dondurur."""
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql, *params)
        return cur.fetchall()
    finally:
        conn.close()


@contextmanager
def transaction():
    """with transaction() as cur: ... -> hatasiz biterse COMMIT, hata olursa ROLLBACK."""
    conn = get_conn()
    try:
        cur = conn.cursor()
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
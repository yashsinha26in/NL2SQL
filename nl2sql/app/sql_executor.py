"""
sql_executor.py - Safely executes SQL queries on the SQLite database.
"""
import sqlite3
import logging
import time
from typing import Any
from database import get_connection

logger = logging.getLogger(__name__)

BANNED_KEYWORDS = {"DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "CREATE", "TRUNCATE", "REPLACE"}
MAX_ROWS = 500


def is_safe_query(sql: str) -> tuple[bool, str]:
    """Check if a SQL query is read-only and safe to execute."""
    upper = sql.upper().strip()
    for kw in BANNED_KEYWORDS:
        # Use word-boundary style check
        import re
        if re.search(rf"\b{kw}\b", upper):
            return False, f"Query contains forbidden keyword: {kw}"
    if not upper.startswith(("SELECT", "WITH")):
        return False, "Only SELECT queries are allowed."
    return True, ""


def execute_query(sql: str) -> dict[str, Any]:
    """
    Execute a SQL query and return results.

    Returns:
        {
            "success": bool,
            "columns": list[str],
            "rows": list[dict],
            "row_count": int,
            "execution_time_ms": float,
            "error": str | None
        }
    """
    safe, reason = is_safe_query(sql)
    if not safe:
        return {"success": False, "columns": [], "rows": [], "row_count": 0,
                "execution_time_ms": 0, "error": reason}

    start = time.perf_counter()
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(sql)
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        raw_rows = cursor.fetchmany(MAX_ROWS)
        rows = [dict(zip(columns, row)) for row in raw_rows]
        conn.close()
        elapsed = (time.perf_counter() - start) * 1000
        return {
            "success": True,
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
            "execution_time_ms": round(elapsed, 2),
            "error": None,
        }
    except sqlite3.Error as e:
        elapsed = (time.perf_counter() - start) * 1000
        logger.error("SQL execution error: %s | Query: %s", e, sql)
        return {
            "success": False,
            "columns": [],
            "rows": [],
            "row_count": 0,
            "execution_time_ms": round(elapsed, 2),
            "error": str(e),
        }

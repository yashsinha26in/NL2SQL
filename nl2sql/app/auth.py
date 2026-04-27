"""
auth.py — Role-Based Access Control for NL2SQL
Defines roles, table permissions, column masks, feature flags, and user store.
"""
from __future__ import annotations
import hashlib
import sqlite3
import os
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)

AUTH_DB = os.environ.get("AUTH_DB", "/app/data/auth.db")
os.makedirs(os.path.dirname(AUTH_DB), exist_ok=True)

# ══════════════════════════════════════════════════════════════════════════════
#  ROLE DEFINITIONS
#  Each role carries:
#    allowed_tables  – tables the LLM may query (schema is filtered to these)
#    denied_columns  – columns NEVER returned even if table is allowed
#    can_schedule    – may create scheduled jobs
#    can_email       – may send ad-hoc emails
#    can_see_sql     – may see raw generated SQL in the UI
#    can_export_csv  – may download CSV
#    row_limit       – max rows returned per query
#    description     – shown in the UI
#    color / icon    – UI badge styling
# ══════════════════════════════════════════════════════════════════════════════

ROLES: dict[str, dict] = {

    # ── Admin / Data Analytics ────────────────────────────────────────────────
    "analytics_admin": {
        "label":          "Data Analytics Team",
        "description":    "Full access to all tables, SQL, exports and scheduling.",
        "icon":           "🛡️",
        "color":          "#6366f1",   # indigo
        "badge_bg":       "#1e1b4b",
        "allowed_tables": [
            "customers", "orders", "order_items",
            "products", "categories", "regions",
        ],
        "denied_columns": [],          # No restrictions
        "can_schedule":   True,
        "can_email":      True,
        "can_see_sql":    True,
        "can_export_csv": True,
        "row_limit":      500,
    },

    # ── Digital Marketing ─────────────────────────────────────────────────────
    "digital_marketing": {
        "label":          "Digital Marketing Team",
        "description":    "Customer behaviour, product performance, acquisition metrics.",
        "icon":           "📣",
        "color":          "#ec4899",   # pink
        "badge_bg":       "#500724",
        "allowed_tables": [
            "customers", "orders", "order_items",
            "products", "categories",
        ],
        "denied_columns": [
            "customers.email", "customers.phone",   # PII masking
        ],
        "can_schedule":   True,
        "can_email":      True,
        "can_see_sql":    False,
        "can_export_csv": True,
        "row_limit":      300,
    },

    # ── Leadership ────────────────────────────────────────────────────────────
    "leadership": {
        "label":          "Leadership Team",
        "description":    "High-level business KPIs, revenue, regional performance.",
        "icon":           "👔",
        "color":          "#f59e0b",   # amber
        "badge_bg":       "#451a03",
        "allowed_tables": [
            "orders", "order_items",
            "products", "categories", "regions",
            "customers",              # allowed but PII masked
        ],
        "denied_columns": [
            "customers.email", "customers.phone",
            "order_items.unit_price",  # hide raw line-item pricing
        ],
        "can_schedule":   True,
        "can_email":      True,
        "can_see_sql":    False,
        "can_export_csv": False,       # Leadership views summaries only
        "row_limit":      100,
    },

    # ── Revenue Operations ────────────────────────────────────────────────────
    "revops": {
        "label":          "RevOps Team",
        "description":    "Pipeline, revenue trends, order funnel and regional analysis.",
        "icon":           "📈",
        "color":          "#10b981",   # emerald
        "badge_bg":       "#022c22",
        "allowed_tables": [
            "orders", "order_items",
            "customers", "regions",
        ],
        "denied_columns": [
            "customers.email", "customers.phone",
        ],
        "can_schedule":   True,
        "can_email":      True,
        "can_see_sql":    True,
        "can_export_csv": True,
        "row_limit":      500,
    },

    # ── Growth Marketing ─────────────────────────────────────────────────────
    "growth_marketing": {
        "label":          "Growth Marketing Team",
        "description":    "Customer acquisition, cohort analysis, product growth.",
        "icon":           "🚀",
        "color":          "#38bdf8",   # sky
        "badge_bg":       "#0c1f35",
        "allowed_tables": [
            "customers", "orders", "order_items",
            "products", "categories",
        ],
        "denied_columns": [
            "customers.email", "customers.phone",
        ],
        "can_schedule":   False,       # Growth team queries only, no automation
        "can_email":      True,
        "can_see_sql":    False,
        "can_export_csv": True,
        "row_limit":      300,
    },
}

# Convenience lookups
ROLE_LABELS = {k: v["label"] for k, v in ROLES.items()}


# ══════════════════════════════════════════════════════════════════════════════
#  USER STORE  (SQLite — swap for LDAP/SSO in production)
# ══════════════════════════════════════════════════════════════════════════════

def _hash(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def _get_auth_conn():
    conn = sqlite3.connect(AUTH_DB)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_users():
    """Create the users table and seed demo accounts."""
    conn = _get_auth_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            username  TEXT UNIQUE NOT NULL,
            password  TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role      TEXT NOT NULL,
            active    INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    # Seed demo users — password = role key for easy demo
    demo_users = [
        ("admin",            "admin123",           "Aisha Menon",     "analytics_admin"),
        ("riya.sharma",      "digital123",         "Riya Sharma",     "digital_marketing"),
        ("ceo",              "leadership123",       "Vikram Nair",     "leadership"),
        ("rahul.revops",     "revops123",           "Rahul Gupta",     "revops"),
        ("priya.growth",     "growth123",           "Priya Patel",     "growth_marketing"),
        # Extra users per team for realism
        ("arjun.analytics",  "admin123",            "Arjun Das",       "analytics_admin"),
        ("sneha.marketing",  "digital123",          "Sneha Reddy",     "digital_marketing"),
        ("cto",              "leadership123",       "Karan Mehta",     "leadership"),
    ]

    for username, password, full_name, role in demo_users:
        cur.execute(
            "INSERT OR IGNORE INTO users (username, password, full_name, role) VALUES (?,?,?,?)",
            (username, _hash(password), full_name, role),
        )

    conn.commit()
    conn.close()


def authenticate(username: str, password: str) -> Optional[dict]:
    """Return user dict on success, None on failure."""
    conn = _get_auth_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM users WHERE username=? AND password=? AND active=1",
        (username.strip().lower(), _hash(password)),
    )
    row = cur.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def list_users() -> list[dict]:
    conn = _get_auth_conn()
    cur  = conn.cursor()
    cur.execute("SELECT user_id, username, full_name, role, active, created_at FROM users ORDER BY role, username")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def create_user(username: str, password: str, full_name: str, role: str) -> tuple[bool, str]:
    if role not in ROLES:
        return False, f"Invalid role: {role}"
    conn = _get_auth_conn()
    cur  = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (username, password, full_name, role) VALUES (?,?,?,?)",
            (username.strip().lower(), _hash(password), full_name, role),
        )
        conn.commit()
        return True, f"✅ User '{username}' created with role '{ROLES[role]['label']}'."
    except sqlite3.IntegrityError:
        return False, f"❌ Username '{username}' already exists."
    finally:
        conn.close()


def toggle_user(user_id: int, active: bool) -> tuple[bool, str]:
    conn = _get_auth_conn()
    cur  = conn.cursor()
    cur.execute("UPDATE users SET active=? WHERE user_id=?", (1 if active else 0, user_id))
    conn.commit()
    conn.close()
    return True, "Updated."


def change_password(username: str, new_password: str) -> tuple[bool, str]:
    conn = _get_auth_conn()
    cur  = conn.cursor()
    cur.execute("UPDATE users SET password=? WHERE username=?", (_hash(new_password), username))
    conn.commit()
    conn.close()
    return True, "Password updated."


# ══════════════════════════════════════════════════════════════════════════════
#  SCHEMA FILTERING
# ══════════════════════════════════════════════════════════════════════════════

def get_role_schema(role_key: str, full_schema: str) -> str:
    """
    Filter the database schema to only the tables allowed for the given role.
    The LLM only sees the filtered schema, so it cannot reference forbidden tables.
    """
    role = ROLES.get(role_key)
    if not role:
        return ""

    allowed = set(role["allowed_tables"])
    filtered_lines = []
    current_table: Optional[str] = None
    include_block = False

    for line in full_schema.splitlines():
        # Detect CREATE TABLE lines
        if line.strip().upper().startswith("CREATE TABLE"):
            # Extract table name
            parts = line.split()
            if len(parts) >= 3:
                tname = parts[2].strip("(").lower()
                current_table = tname
                include_block = tname in allowed
        # Detect sample-row comments (belong to previous table)
        elif line.strip().startswith("-- Sample rows"):
            pass  # handled by include_block state

        if include_block:
            filtered_lines.append(line)

    return "\n".join(filtered_lines)


def mask_row(row: dict, role_key: str) -> dict:
    """
    Remove denied columns from a result row.
    denied_columns entries are in 'table.column' format but since
    we only have column names in the row dict, we match column name only.
    """
    role = ROLES.get(role_key, {})
    denied = role.get("denied_columns", [])
    denied_cols = {dc.split(".")[-1] for dc in denied}
    return {k: ("***" if k in denied_cols else v) for k, v in row.items()}


def mask_rows(rows: list[dict], role_key: str) -> list[dict]:
    return [mask_row(r, role_key) for r in rows]


# ══════════════════════════════════════════════════════════════════════════════
#  PERMISSION HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def can(role_key: str, permission: str) -> bool:
    """Check a boolean permission for a role."""
    return ROLES.get(role_key, {}).get(permission, False)


def get_row_limit(role_key: str) -> int:
    return ROLES.get(role_key, {}).get("row_limit", 100)


def get_allowed_tables(role_key: str) -> list[str]:
    return ROLES.get(role_key, {}).get("allowed_tables", [])


def validate_query_tables(sql: str, role_key: str) -> tuple[bool, str]:
    """
    Parse table names from a SQL query and verify all are allowed.
    Simple token-based check — good enough for prototype security.
    """
    import re
    allowed = set(get_allowed_tables(role_key))
    # Find table names after FROM and JOIN keywords
    pattern = re.compile(
        r'\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)',
        re.IGNORECASE,
    )
    tables_in_query = {m.group(1).lower() for m in pattern.finditer(sql)}
    forbidden = tables_in_query - allowed
    if forbidden:
        return False, (
            f"❌ Access Denied: Your role cannot query table(s): "
            f"**{', '.join(sorted(forbidden))}**. "
            f"Allowed tables: {', '.join(sorted(allowed))}."
        )
    return True, ""

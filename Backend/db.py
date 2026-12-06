"""
DARC-X Dual-Engine Database Layer (SQLite + PostgreSQL/RDS)
Supports local SQLite (DARCA_DB_PATH) and cloud PostgreSQL (DATABASE_URL=postgresql://...).
"""
import sqlite3
import os
import sys
import time
import uuid

SECURITY_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "security"))
if SECURITY_DIR not in sys.path:
    sys.path.insert(0, SECURITY_DIR)

DB_PATH = os.environ.get("DARCA_DB_PATH") or os.path.join(os.path.dirname(__file__), "veritrace.db")
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
IS_POSTGRES = DATABASE_URL.startswith("postgres://") or DATABASE_URL.startswith("postgresql://")
DEFAULT_ORG_ID = "org-default"
VALID_ROLES = ("ADMIN", "EXAMINER", "CUSTODIAN", "AUDITOR", "VIEWER")

SCHEMA = """
CREATE TABLE IF NOT EXISTS organizations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT UNIQUE,
    password_hash TEXT,
    role TEXT NOT NULL DEFAULT 'CUSTODIAN',
    org_id TEXT NOT NULL DEFAULT 'org-default',
    public_key TEXT NOT NULL,
    private_key TEXT,
    mfa_secret TEXT,
    mfa_enabled INTEGER NOT NULL DEFAULT 0,
    revoked_at REAL,
    created_at REAL
);

CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL DEFAULT 'org-default',
    title TEXT NOT NULL,
    description TEXT,
    created_by TEXT,
    legal_hold INTEGER NOT NULL DEFAULT 0,
    retention_days INTEGER NOT NULL DEFAULT 365,
    archived INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS case_assignments (
    case_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    case_role TEXT NOT NULL DEFAULT 'CUSTODIAN',
    assigned_at REAL NOT NULL,
    PRIMARY KEY (case_id, user_id),
    FOREIGN KEY(case_id) REFERENCES cases(id),
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS files (
    id TEXT PRIMARY KEY,
    original_filename TEXT,
    created_at REAL,
    org_id TEXT NOT NULL DEFAULT 'org-default',
    case_id TEXT,
    uploaded_by TEXT,
    storage_key TEXT,
    latest_storage_key TEXT,
    size_bytes INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS ledger_records (
    record_hash TEXT PRIMARY KEY,
    file_id TEXT NOT NULL,
    prev_record_hash TEXT,
    file_content_hash TEXT NOT NULL,
    action_type TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    declared_transformation TEXT,
    timestamp REAL NOT NULL,
    metadata TEXT,
    signature TEXT NOT NULL,
    FOREIGN KEY(file_id) REFERENCES files(id),
    FOREIGN KEY(actor_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS key_rotations (
    rotation_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    old_public_key TEXT NOT NULL,
    new_public_key TEXT NOT NULL,
    rotated_at REAL NOT NULL,
    transition_signature TEXT NOT NULL,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL DEFAULT 'org-default',
    user_id TEXT,
    user_email TEXT,
    role TEXT,
    action TEXT NOT NULL,
    resource_type TEXT,
    resource_id TEXT,
    status TEXT NOT NULL,
    details TEXT,
    ip_address TEXT,
    timestamp REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS revoked_tokens (
    jti TEXT PRIMARY KEY,
    user_id TEXT,
    expires_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    status TEXT NOT NULL,
    submitted_at REAL NOT NULL,
    completed_at REAL,
    result TEXT,
    error TEXT
);

CREATE TABLE IF NOT EXISTS password_resets (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    expires_at REAL NOT NULL,
    used INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS webhooks (
    id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL DEFAULT 'org-default',
    url TEXT NOT NULL,
    events TEXT NOT NULL,
    created_at REAL NOT NULL
);
"""


class _PGConnWrapper:
    """Adapts psycopg3 connection to sqlite3-style .execute(..., tuple) interface."""

    def __init__(self, conn):
        self._conn = conn

    @staticmethod
    def _adapt_sql(sql: str) -> str:
        adapted = sql.replace("?", "%s")
        adapted = adapted.replace("REAL", "DOUBLE PRECISION")
        if "INSERT OR IGNORE INTO" in adapted:
            adapted = adapted.replace("INSERT OR IGNORE INTO", "INSERT INTO") + " ON CONFLICT DO NOTHING"
        return adapted

    def execute(self, sql: str, params=()):
        cur = self._conn.cursor()
        cur.execute(self._adapt_sql(sql), params)
        return cur

    def executescript(self, script: str):
        for stmt in script.split(";"):
            s = stmt.strip()
            if s:
                self._conn.execute(s)

    def commit(self):
        try:
            if not getattr(self._conn, "autocommit", False):
                self._conn.commit()
        except Exception:
            pass

    def close(self):
        try:
            self._conn.close()
        except Exception:
            pass


def get_db():
    if IS_POSTGRES:
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(DATABASE_URL, row_factory=dict_row, autocommit=True)
        return _PGConnWrapper(conn)

    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript(SCHEMA)
    migrations = [
        "ALTER TABLE users ADD COLUMN private_key TEXT",
        "ALTER TABLE users ADD COLUMN email TEXT",
        "ALTER TABLE users ADD COLUMN password_hash TEXT",
        "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'CUSTODIAN'",
        "ALTER TABLE users ADD COLUMN org_id TEXT NOT NULL DEFAULT 'org-default'",
        "ALTER TABLE users ADD COLUMN created_at REAL",
        "ALTER TABLE users ADD COLUMN mfa_secret TEXT",
        "ALTER TABLE users ADD COLUMN mfa_enabled INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE cases ADD COLUMN legal_hold INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE cases ADD COLUMN retention_days INTEGER NOT NULL DEFAULT 365",
        "ALTER TABLE cases ADD COLUMN archived INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE files ADD COLUMN org_id TEXT NOT NULL DEFAULT 'org-default'",
        "ALTER TABLE files ADD COLUMN case_id TEXT",
        "ALTER TABLE files ADD COLUMN uploaded_by TEXT",
        "ALTER TABLE files ADD COLUMN storage_key TEXT",
        "ALTER TABLE files ADD COLUMN latest_storage_key TEXT",
        "ALTER TABLE files ADD COLUMN size_bytes INTEGER DEFAULT 0",
        "ALTER TABLE ledger_records ALTER COLUMN timestamp TYPE DOUBLE PRECISION",
        "ALTER TABLE users ALTER COLUMN created_at TYPE DOUBLE PRECISION",
        "ALTER TABLE users ALTER COLUMN revoked_at TYPE DOUBLE PRECISION",
        "ALTER TABLE cases ALTER COLUMN created_at TYPE DOUBLE PRECISION",
        "ALTER TABLE audit_logs ALTER COLUMN timestamp TYPE DOUBLE PRECISION",
    ]
    for stmt in migrations:
        try:
            conn.execute(stmt)
        except Exception:
            if IS_POSTGRES:
                try:
                    conn._conn.rollback()
                except Exception:
                    pass
    try:
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email)")
    except Exception:
        if IS_POSTGRES:
            try:
                conn._conn.rollback()
            except Exception:
                pass
    conn.execute(
        "INSERT OR IGNORE INTO organizations (id, name, created_at) VALUES (?, ?, ?)",
        (DEFAULT_ORG_ID, "Default Forensic Organization", time.time()),
    )
    conn.commit()
    conn.close()


def log_audit_event(
    action: str,
    status: str = "SUCCESS",
    user_id: str = None,
    user_email: str = None,
    role: str = None,
    org_id: str = DEFAULT_ORG_ID,
    resource_type: str = None,
    resource_id: str = None,
    details: str = None,
    ip_address: str = None,
):
    """Persists an RBAC/security audit event to audit_logs."""
    try:
        conn = get_db()
        conn.execute(
            """INSERT INTO audit_logs
               (id, org_id, user_id, user_email, role, action, resource_type, resource_id, status, details, ip_address, timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(uuid.uuid4()),
                org_id or DEFAULT_ORG_ID,
                user_id,
                user_email,
                role,
                action,
                resource_type,
                resource_id,
                status,
                details,
                ip_address,
                time.time(),
            ),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def verify_ledger_consistency(raise_on_error: bool = True, checkpoint_dir: str = None) -> dict:
    """
    Startup & audit hook: verifies ledger_records against detached
    signed epoch checkpoints to detect rollback/truncation or historical corruption.
    """
    from checkpoint_engine import DEFAULT_CHECKPOINT_DIR, verify_ledger_against_checkpoints
    cp_dir = checkpoint_dir or DEFAULT_CHECKPOINT_DIR
    conn = get_db()
    rows = conn.execute("SELECT record_hash, timestamp FROM ledger_records ORDER BY timestamp ASC, record_hash ASC").fetchall()
    conn.close()
    records = [dict(r) for r in rows]
    return verify_ledger_against_checkpoints(records, checkpoint_dir=cp_dir, raise_on_error=raise_on_error)

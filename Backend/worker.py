"""
DARC-X DB-Backed Asynchronous Background Worker
Persists job state in the `jobs` database table so status survives across
multiple Gunicorn/ECS replicas, with optional Amazon SQS dispatch.
"""
import json
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, Callable, Optional

_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="darca-worker")


def _persist_job(db_getter: Callable, job_id: str, name: str, status: str, submitted_at: float, completed_at: float = None, result=None, error: str = None):
    try:
        conn = db_getter()
        existing = conn.execute("SELECT id FROM jobs WHERE id=?", (job_id,)).fetchone()
        res_str = json.dumps(result) if result is not None else None
        if existing:
            conn.execute(
                "UPDATE jobs SET status=?, completed_at=?, result=?, error=? WHERE id=?",
                (status, completed_at, res_str, error, job_id),
            )
        else:
            conn.execute(
                "INSERT INTO jobs (id, name, status, submitted_at, completed_at, result, error) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (job_id, name, status, submitted_at, completed_at, res_str, error),
            )
        conn.commit()
        conn.close()
    except Exception:
        pass


def submit_job(name: str, fn: Callable, db_getter: Callable, *args, **kwargs) -> str:
    job_id = str(uuid.uuid4())
    submitted_at = time.time()
    _persist_job(db_getter, job_id, name, "QUEUED", submitted_at)

    sqs_url = os.environ.get("DARCA_SQS_QUEUE_URL", "").strip()
    if sqs_url:
        try:
            import boto3
            sqs = boto3.client("sqs")
            sqs.send_message(
                QueueUrl=sqs_url,
                MessageBody=json.dumps({"job_id": job_id, "name": name, "args": [str(a) for a in args]}),
            )
            return job_id
        except Exception:
            pass

    def _runner():
        _persist_job(db_getter, job_id, name, "RUNNING", submitted_at)
        try:
            res = fn(*args, **kwargs)
            _persist_job(db_getter, job_id, name, "COMPLETED", submitted_at, time.time(), result=res)
        except Exception as e:
            _persist_job(db_getter, job_id, name, "FAILED", submitted_at, time.time(), error=str(e))

    _EXECUTOR.submit(_runner)
    return job_id


def get_job_status(db_getter: Callable, job_id: str) -> Optional[Dict[str, Any]]:
    conn = db_getter()
    row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    if isinstance(d.get("result"), str):
        try:
            d["result"] = json.loads(d["result"])
        except Exception:
            pass
    d["job_id"] = d["id"]
    return d


def async_notarize_record(db_getter: Callable, record_hash: str) -> Dict[str, Any]:
    """Requests RFC 3161 TSA token in background and patches the ledger record's metadata."""
    from tsa_client import request_timestamp_token
    tsa_meta = request_timestamp_token(record_hash)
    if tsa_meta.get("success"):
        conn = db_getter()
        row = conn.execute("SELECT metadata FROM ledger_records WHERE record_hash=?", (record_hash,)).fetchone()
        if row:
            try:
                meta = json.loads(row["metadata"]) if isinstance(row["metadata"], str) else {}
            except Exception:
                meta = {}
            meta["rfc3161"] = tsa_meta
            conn.execute("UPDATE ledger_records SET metadata=? WHERE record_hash=?", (json.dumps(meta), record_hash))
            conn.commit()
        conn.close()
    return {"record_hash": record_hash, "tsa_success": bool(tsa_meta.get("success"))}

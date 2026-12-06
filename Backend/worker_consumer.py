"""
DARC-X Standalone Amazon SQS Worker Consumer
Polls DARCA_SQS_QUEUE_URL in an ECS Fargate worker container to process
asynchronous RFC 3161 TSA notarization and background forensic jobs.
"""
import os
import sys
import json
import time

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
SECURITY_DIR = os.path.abspath(os.path.join(BACKEND_DIR, "..", "security"))
for p in (BACKEND_DIR, SECURITY_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from db import get_db, init_db
from worker import async_notarize_record, _persist_job


def process_sqs_message(msg_body: str) -> dict:
    payload = json.loads(msg_body)
    job_id = payload["job_id"]
    name = payload["name"]
    args = payload.get("args", [])
    submitted_at = payload.get("submitted_at", time.time())

    _persist_job(get_db, job_id, name, "RUNNING", submitted_at)
    try:
        if name == "tsa_notarize" and args:
            result = async_notarize_record(get_db, args[-1])
        else:
            result = {"handled": True, "name": name}
        _persist_job(get_db, job_id, name, "COMPLETED", submitted_at, time.time(), result=result)
        return result
    except Exception as e:
        _persist_job(get_db, job_id, name, "FAILED", submitted_at, time.time(), error=str(e))
        raise


def run_consumer():
    import boto3
    queue_url = os.environ.get("DARCA_SQS_QUEUE_URL", "").strip()
    if not queue_url:
        raise RuntimeError("DARCA_SQS_QUEUE_URL must be set to run worker_consumer")

    init_db()
    sqs = boto3.client("sqs")
    print(f"[DARCA SQS Worker] Polling {queue_url} ...")

    while True:
        resp = sqs.receive_message(
            QueueUrl=queue_url,
            MaxNumberOfMessages=5,
            WaitTimeSeconds=20,
        )
        for msg in resp.get("Messages", []):
            try:
                process_sqs_message(msg["Body"])
                sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=msg["ReceiptHandle"])
            except Exception as e:
                print(f"[DARCA SQS Worker] Error processing message: {e}")


if __name__ == "__main__":
    run_consumer()

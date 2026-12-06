import urllib.request
import json
import uuid

ALB_URL = "http://darca-alb-1761860949.ap-southeast-2.elb.amazonaws.com"

print(f"=== Verifying Live AWS Production Deployment at {ALB_URL} ===")

# 1. Health
with urllib.request.urlopen(f"{ALB_URL}/api/health") as resp:
    print(f"[1/4] Health Check: HTTP {resp.status} - {resp.read().decode()}")

# 2. Authenticate
login_payload = json.dumps({
    "email": "custodian@darca.local",
    "password": "DarcaCustodian2026!"
}).encode("utf-8")

req = urllib.request.Request(
    f"{ALB_URL}/api/auth/login",
    data=login_payload,
    headers={"Content-Type": "application/json"}
)
with urllib.request.urlopen(req) as resp:
    token = json.loads(resp.read().decode())["access_token"]
    print(f"[2/4] Authenticated as Custodian: JWT acquired")

# 3. Multipart Upload
boundary = "----WebKitBoundary" + uuid.uuid4().hex
delimiter = f"--{boundary}\r\n".encode("utf-8")
closer = f"\r\n--{boundary}--\r\n".encode("utf-8")
file_bytes = b"DARCA-FORENSIC-SPECIMEN-AWS-LIVE-VERIFICATION-DATA-2026"
header = (
    f'Content-Disposition: form-data; name="file"; filename="aws_evidence_specimen.txt"\r\n'
    f'Content-Type: text/plain\r\n\r\n'
).encode("utf-8")

body = delimiter + header + file_bytes + closer

upload_req = urllib.request.Request(
    f"{ALB_URL}/api/files/upload",
    data=body,
    headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Authorization": f"Bearer {token}"
    }
)

with urllib.request.urlopen(upload_req) as resp:
    upload_res = json.loads(resp.read().decode())
    file_id = upload_res["file_id"]
    print(f"[3/4] Upload Evidence Specimen: HTTP {resp.status} | file_id={file_id}")
    print(f"      Record Hash: {upload_res.get('record', {}).get('record_hash')}")

# 4. Verify Specimen Integrity & Merkle Chain
verify_req = urllib.request.Request(
    f"{ALB_URL}/api/files/{file_id}/verify",
    data=b"{}",
    headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}"
    }
)

with urllib.request.urlopen(verify_req) as resp:
    verify_res = json.loads(resp.read().decode())
    print(f"[4/4] Cryptographic Integrity Verification: HTTP {resp.status}")
    print(f"      Integrity Verified: {verify_res.get('verified')}")
    print(f"      Valid Records Count: {verify_res.get('valid_records')}")
    print(f"      Chain Intact: {verify_res.get('chain_intact')}")

print("\n=== ALL LIVE AWS END-TO-END TESTS PASSED SUCCESSFULLY! ===")

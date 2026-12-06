import os
import sys
import time
import json
import zipfile
import boto3
from botocore.exceptions import ClientError
from botocore.client import Config

REGION = "ap-southeast-2"
ACCOUNT_ID = "055436158059"
BUCKET_NAME = f"darca-codebuild-{ACCOUNT_ID}"
ROLE_NAME = "darca-codebuild-service-role"
PROJECT_NAME = "darca-image-builder"
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ZIP_PATH = os.path.join(os.path.dirname(__file__), "source.zip")

print(f"=== Starting DARCA CodeBuild Image Pipeline in {REGION} ===")

iam = boto3.client("iam", region_name=REGION)
s3 = boto3.client("s3", region_name=REGION, config=Config(s3={"addressing_style": "path"}))
cb = boto3.client("codebuild", region_name=REGION)

# 1. Setup IAM Role
print("[1/5] Ensuring CodeBuild service IAM role exists...")
trust_policy = {
    "Version": "2012-10-17",
    "Statement": [{
        "Effect": "Allow",
        "Principal": {"Service": "codebuild.amazonaws.com"},
        "Action": "sts:AssumeRole"
    }]
}

try:
    role = iam.get_role(RoleName=ROLE_NAME)
    role_arn = role["Role"]["Arn"]
    print(f"  Role exists: {role_arn}")
except ClientError as e:
    if e.response["Error"]["Code"] == "NoSuchEntity":
        print("  Creating CodeBuild IAM role...")
        create_res = iam.create_role(
            RoleName=ROLE_NAME,
            AssumeRolePolicyDocument=json.dumps(trust_policy),
            Description="Role for DARCA container image builder"
        )
        role_arn = create_res["Role"]["Arn"]
        print(f"  Role created: {role_arn}")
    else:
        raise

policy_doc = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "logs:CreateLogGroup",
                "logs:CreateLogStream",
                "logs:PutLogEvents"
            ],
            "Resource": "*"
        },
        {
            "Effect": "Allow",
            "Action": [
                "s3:GetObject",
                "s3:GetObjectVersion",
                "s3:GetBucketLocation"
            ],
            "Resource": [
                f"arn:aws:s3:::{BUCKET_NAME}",
                f"arn:aws:s3:::{BUCKET_NAME}/*"
            ]
        },
        {
            "Effect": "Allow",
            "Action": [
                "ecr:GetAuthorizationToken",
                "ecr:BatchCheckLayerAvailability",
                "ecr:GetDownloadUrlForLayer",
                "ecr:BatchGetImage",
                "ecr:PutImage",
                "ecr:InitiateLayerUpload",
                "ecr:UploadLayerPart",
                "ecr:CompleteLayerUpload"
            ],
            "Resource": "*"
        }
    ]
}

iam.put_role_policy(
    RoleName=ROLE_NAME,
    PolicyName="darca-codebuild-policy",
    PolicyDocument=json.dumps(policy_doc)
)
print("  IAM policy attached. Waiting 10s for role propagation...")
time.sleep(10)

# 2. Package Source into Zip
print("[2/5] Packaging source files into source.zip...")
EXCLUDE_DIRS = {"node_modules", ".git", ".venv", "__pycache__", "dist", ".terraform"}
EXCLUDE_EXTS = {".pyc", ".db", ".db-wal", ".db-shm", ".bak", ".pt"}

with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
    # Add buildspec.yml and .dockerignore
    for top_file in ["buildspec.yml", ".dockerignore"]:
        p = os.path.join(ROOT_DIR, top_file)
        if os.path.exists(p):
            zf.write(p, top_file)
            print(f"  Added: {top_file}")

    # Add directories: backend, frontend-react, security
    for target_dir in ["backend", "frontend-react", "security"]:
        dir_path = os.path.join(ROOT_DIR, target_dir)
        for root, dirs, files in os.walk(dir_path):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            for file in files:
                ext = os.path.splitext(file)[1]
                if ext in EXCLUDE_EXTS:
                    continue
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, ROOT_DIR)
                zf.write(full_path, rel_path)

zip_size_mb = os.path.getsize(ZIP_PATH) / (1024 * 1024)
print(f"  Zip created successfully: {ZIP_PATH} ({zip_size_mb:.2f} MB)")

# 3. Upload Zip to S3
print(f"[3/5] Uploading source.zip to s3://{BUCKET_NAME}/source.zip...")
with open(ZIP_PATH, "rb") as f:
    s3.put_object(Bucket=BUCKET_NAME, Key="source.zip", Body=f.read())
print("  Upload complete.")

# 4. Create or Update CodeBuild Project
print(f"[4/5] Configuring CodeBuild project '{PROJECT_NAME}'...")
project_config = {
    "name": PROJECT_NAME,
    "description": "Builds and pushes DARCA backend and frontend images to ECR",
    "source": {
        "type": "S3",
        "location": f"{BUCKET_NAME}/source.zip",
        "buildspec": "buildspec.yml"
    },
    "artifacts": {"type": "NO_ARTIFACTS"},
    "environment": {
        "type": "LINUX_CONTAINER",
        "image": "aws/codebuild/standard:7.0",
        "computeType": "BUILD_GENERAL1_SMALL",
        "privilegedMode": True,
        "environmentVariables": [
            {"name": "AWS_DEFAULT_REGION", "value": REGION, "type": "PLAINTEXT"}
        ]
    },
    "serviceRole": role_arn,
    "timeoutInMinutes": 20
}

try:
    existing = cb.batch_get_projects(names=[PROJECT_NAME])
    if existing.get("projects"):
        print(f"  Updating existing project '{PROJECT_NAME}'...")
        cb.update_project(**project_config)
    else:
        print(f"  Creating new project '{PROJECT_NAME}'...")
        cb.create_project(**project_config)
except ClientError as e:
    print(f"  Creating new project '{PROJECT_NAME}' due to error: {e}")
    cb.create_project(**project_config)

# 5. Start Build & Monitor
print(f"[5/5] Starting CodeBuild execution...")
build = cb.start_build(projectName=PROJECT_NAME)
build_id = build["build"]["id"]
print(f"  Build started! ID: {build_id}")

print("  Monitoring build progress...")
start_time = time.time()
last_phase = ""
while True:
    time.sleep(10)
    res = cb.batch_get_builds(ids=[build_id])
    b = res["builds"][0]
    status = b["buildStatus"]
    curr_phase = b.get("currentPhase", "UNKNOWN")
    elapsed = int(time.time() - start_time)
    
    if curr_phase != last_phase:
        print(f"  [{elapsed}s] Phase: {curr_phase} | Status: {status}")
        last_phase = curr_phase
    
    if status in ["SUCCEEDED", "FAILED", "FAULT", "STOPPED", "TIMED_OUT"]:
        print(f"\n=== Build finished with status: {status} in {elapsed}s ===")
        if status != "SUCCEEDED":
            print(f"Build failed details: {b.get('phases')}")
            logs_info = b.get("logs", {})
            group_name = logs_info.get("groupName")
            stream_name = logs_info.get("streamName")
            if group_name and stream_name:
                print(f"Fetching logs from {group_name}/{stream_name}...")
                try:
                    logs_client = boto3.client("logs", region_name=REGION)
                    events = logs_client.get_log_events(
                        logGroupName=group_name,
                        logStreamName=stream_name,
                        limit=50
                    )
                    for ev in events.get("events", []):
                        print("  [CWLog]", ev.get("message", "").rstrip())
                except Exception as log_err:
                    print(f"Could not fetch logs: {log_err}")
            sys.exit(1)
        break

print("All container images successfully built and pushed to ECR!")

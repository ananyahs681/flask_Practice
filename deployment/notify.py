import os
import json
import urllib.request
import urllib.error
from email.message import EmailMessage

status = os.environ.get("PIPELINE_STATUS", "unknown")
steps = json.loads(os.environ.get("STEPS_JSON", "{}"))

sha = os.environ["GITHUB_SHA"]
branch = os.environ["GITHUB_REF_NAME"]
repository = os.environ["GITHUB_REPOSITORY"]
run_id = os.environ["GITHUB_RUN_ID"]
server_url = os.environ["GITHUB_SERVER_URL"]

run_url = f"{server_url}/{repository}/actions/runs/{run_id}"

stage_names = {
    "checkout": "Checkout source code",
    "python": "Set up Python",
    "dependencies": "Install dependencies",
    "tests": "Run automated tests",
    "aws": "AWS OIDC authentication",
    "ecr": "ECR authentication",
    "build": "Docker image build",
    "push": "Push image to ECR",
    "deploy": "EC2 deployment and health verification",
}

failed_stages = [
    stage_names.get(name, name)
    for name, details in steps.items()
    if details.get("outcome") == "failure"
]

success = status == "success"
indicator = "SUCCESS" if success else status.upper()

failed_stage = ", ".join(failed_stages) or "Not applicable"

image = os.environ.get(
    "IMAGE_URI",
    f"Image tag: {sha} (image may not have been built)"
)

message = EmailMessage()

message["Subject"] = (
    f"[{indicator}] Flask CI/CD Pipeline | {sha[:7]}"
)

message["From"] = os.environ["SMTP_USERNAME"]
message["To"] = os.environ["EMAIL_TO"]

message.set_content(f"""
Flask Student Registration System
CI/CD Pipeline Notification

Pipeline Status: {indicator}

Repository: {repository}
Branch: {branch}
Commit SHA: {sha}
Docker Image: {image}
EC2 Target: {os.environ.get("EC2_INSTANCE_ID", "Unknown")}
AWS Region: {os.environ.get("AWS_REGION", "Unknown")}
Failed Stage: {failed_stage}

Deployment Result:
{"Application deployed and health verification passed." if success else "Pipeline did not complete successfully. Review the workflow logs."}

Pipeline Run and Logs:
{run_url}

This is an automated GitHub Actions notification.
""")

payload = {
    "sender": {
        "name": "Flask CI/CD Pipeline",
        "email": os.environ["SMTP_USERNAME"].strip()
    },
    "to": [
        {"email": os.environ["EMAIL_TO"].strip()}
    ],
    "subject": str(message["Subject"]),
    "textContent": message.get_content()
}

api_url = "https" + "://" + "api.brevo.com/v3/smtp/email"

request = urllib.request.Request(
    api_url,
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "api-key": os.environ["BREVO_API_KEY"].strip(),
        "Content-Type": "application/json",
        "Accept": "application/json"
    },
    method="POST"
)

try:
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
        print(f"Brevo HTTP status: {response.status}")
        print(f"Message ID: {result.get('messageId')}")
        print(f"{indicator} email notification accepted by Brevo.")
except urllib.error.HTTPError as error:
    print(f"Brevo API error: HTTP {error.code}")
    print(error.read().decode("utf-8"))
    raise SystemExit(1)

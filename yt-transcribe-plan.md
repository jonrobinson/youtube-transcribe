# YouTube Transcribe Plan


yt-transcribe: Serverless YouTube → Captions → ChatGPT-ready text

End-to-end, production-ready plan with code. Uses Serverless Framework, Step Functions, EventBridge, Lambda (Python), S3, and SES. Runs from your terminal via a single yt-transcribe {videoUrl} command. Sends the final transcript to your email.

Note: AWS SES sends email. SQS does not. This design uses SES. You may insert SQS between the pipeline and the email sender if you want decoupling.

1) Goals
  • Input: YouTube URL.
  • Output: Clean, ChatGPT-ready .txt transcript in S3 and emailed.
  • Trigger: CLI command or EventBridge schedule.
  • Infra as code: Serverless v4.
  • Minimal moving parts. No ECS unless you outgrow Lambda.


  2) Architecture

Flow
  1.  StartExecution of Step Functions with input { url, email, langs }.
  2.  resolveInput (Lambda): validate URL, derive video_id, set S3 keys.
  3.  fetchCaptions (Lambda container image with yt-dlp + ffmpeg): download captions only → S3.
  4.  checkCaptions (Lambda): S3 list to confirm .srt or .vtt.
  5.  Choice:
  • If captions exist → extractText (Lambda): normalize to .txt.
  • Else → transcribeAudio branch (optional, using AWS Transcribe) → then extractText.
  6.  formatForChatGPT (Lambda): final cleanup for ChatGPT consumption.
  7.  emailNotification (Lambda): SES send email with the transcript attached and S3 links.
  8.  Success.

S3 layout
```
s3://<BUCKET>/youtube/{video_id}/
  meta.json
  captions/{video_id}.{lang}.vtt
  captions/{video_id}.{lang}.srt
  transcript/{lang}.txt
  transcript/chatgpt_{lang}.txt
```

3) Repo structure
```
yt-transcribe/
├─ serverless.yml
├─ stepfn.asl.json
├─ requirements.txt
├─ src/
│  ├─ common.py
│  ├─ resolve_input.py
│  ├─ check_captions.py
│  ├─ extract_text.py
│  ├─ format_chatgpt.py
│  ├─ email_notification.py
│  ├─ transcribe_audio.py         # optional
│  └─ fetch_captions/             # container image function
│     ├─ Dockerfile
│     └─ app.py
├─ cli/
│  ├─ __init__.py
│  └─ main.py                     # installs as `yt-transcribe`
├─ pyproject.toml                 # entry point for CLI
└─ README.md                      # this file
```

4) Serverless config

serverless.yml
```
service: yt-transcribe
frameworkVersion: '4'

custom:
  pythonRequirements:
    dockerizePip: true
    fileName: requirements.txt

provider:
  name: aws
  runtime: python3.12
  memorySize: 512
  timeout: 30
  profile: ${env:AWS_PROFILE, 'papasan'}
  region: ${env:AWS_REGION, 'us-east-1'}
  stage: ${opt:stage, 'production'}
  stackName: ${env:STACK_NAME, 'ServerlessYtTranscribe'}
  environment:
    BUCKET: ${env:BUCKET}
    SES_FROM: ${env:SES_FROM}
    STATE_MACHINE_ARN: ${env:STATE_MACHINE_ARN, ''}

  iam:
    role:
      statements:
        - Effect: Allow
          Action:
            - s3:PutObject
            - s3:GetObject
            - s3:ListBucket
          Resource:
            - arn:aws:s3:::${env:BUCKET}
            - arn:aws:s3:::${env:BUCKET}/*
        - Effect: Allow
          Action:
            - ses:SendEmail
            - ses:SendRawEmail
          Resource: "*"
        - Effect: Allow
          Action:
            - states:StartExecution
            - states:DescribeExecution
            - states:ListExecutions
            - states:SendTaskSuccess
            - states:SendTaskFailure
          Resource: "*"

functions:
  resolveInput:
    handler: src/resolve_input.handler

  checkCaptions:
    handler: src/check_captions.handler

  extractText:
    handler: src/extract_text.handler
    timeout: 60

  formatForChatGPT:
    handler: src/format_chatgpt.handler

  emailNotification:
    handler: src/email_notification.handler

  # Optional: audio transcription fallback via AWS Transcribe
  transcribeAudio:
    handler: src/transcribe_audio.handler
    timeout: 900
    memorySize: 2048

  # Heavy step: yt-dlp in a Lambda container image
  fetchCaptions:
    image:
      name: fetchCaptionsImage
      command:
        - app.handler
    timeout: 900
    memorySize: 2048

stepFunctions:
  stateMachines:
    pipeline:
      name: yt-transcribe-pipeline-${self:provider.stage}
      definition: ${file(stepfn.asl.json)}

plugins:
  - serverless-step-functions
  - serverless-python-requirements
```

5) Step Functions definition
stepfn.asl.json
```
{
  "Comment": "YouTube captions pipeline",
  "StartAt": "ResolveInput",
  "States": {
    "ResolveInput": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:${aws:region}:${aws:accountId}:function:yt-transcribe-${aws:stage}-resolveInput",
      "ResultPath": "$",
      "Next": "FetchCaptions"
    },
    "FetchCaptions": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:${aws:region}:${aws:accountId}:function:yt-transcribe-${aws:stage}-fetchCaptions",
      "ResultPath": "$",
      "Next": "CheckCaptions"
    },
    "CheckCaptions": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:${aws:region}:${aws:accountId}:function:yt-transcribe-${aws:stage}-checkCaptions",
      "ResultPath": "$.check",
      "Next": "HasCaptions?"
    },
    "HasCaptions?": {
      "Type": "Choice",
      "Choices": [
        {
          "Variable": "$.check.has",
          "BooleanEquals": true,
          "Next": "ExtractText"
        }
      ],
      "Default": "TranscribeAudio"
    },
    "TranscribeAudio": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:${aws:region}:${aws:accountId}:function:yt-transcribe-${aws:stage}-transcribeAudio",
      "ResultPath": "$",
      "Next": "ExtractText"
    },
    "ExtractText": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:${aws:region}:${aws:accountId}:function:yt-transcribe-${aws:stage}-extractText",
      "ResultPath": "$.extract",
      "Next": "FormatForChatGPT"
    },
    "FormatForChatGPT": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:${aws:region}:${aws:accountId}:function:yt-transcribe-${aws:stage}-formatForChatGPT",
      "ResultPath": "$.chatgpt",
      "Next": "EmailNotification"
    },
    "EmailNotification": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:${aws:region}:${aws:accountId}:function:yt-transcribe-${aws:stage}-emailNotification",
      "End": true
    }
  }
}
```


⸻

6) Requirements
requirements.txt
```
boto3==1.34.162
botocore==1.34.162
python-slugify==8.0.4
pytube==15.0.0
```

7) Common helpers
src/common.py
```
import os, re, json, urllib.parse
import boto3

s3 = boto3.client("s3")

BUCKET = os.environ["BUCKET"]

YOUTUBE_ID_RE = re.compile(
    r"(?:v=|v/|embed/|youtu\.be/|shorts/)([A-Za-z0-9_-]{6,})"
)

def extract_video_id(url: str) -> str:
    m = YOUTUBE_ID_RE.search(url)
    if m:
        return m.group(1)
    # fallback: try query param v
    q = urllib.parse.urlparse(url)
    params = urllib.parse.parse_qs(q.query)
    if "v" in params and params["v"]:
        return params["v"][0]
    raise ValueError("Cannot parse video_id from URL")

def s3_put_json(key: str, data: dict):
    s3.put_object(Bucket=BUCKET, Key=key, Body=json.dumps(data).encode("utf-8"))

def s3_get_text(key: str) -> str:
    return s3.get_object(Bucket=BUCKET, Key=key)["Body"].read().decode("utf-8")

def s3_put_text(key: str, text: str):
    s3.put_object(Bucket=BUCKET, Key=key, Body=text.encode("utf-8"))
```

8) Lambda: resolve input
src/resolve_input.py
```
from common import extract_video_id, s3_put_json
import os, time, json

def handler(event, _):
    url = event["url"]
    email = event.get("email")
    langs = event.get("langs","en")
    vid = extract_video_id(url)
    base = f"youtube/{vid}"
    meta = {
        "video_id": vid,
        "url": url,
        "langs": langs,
        "requested_at": int(time.time()),
        "email": email
    }
    s3_put_json(f"{base}/meta.json", meta)
    return {
        "video_id": vid,
        "url": url,
        "langs": langs,
        "email": email,
        "base": base
    }
```


⸻

9) Lambda container: fetch captions (yt-dlp)
src/fetch_captions/Dockerfile
```
# Lambda container image with yt-dlp + ffmpeg
FROM public.ecr.aws/lambda/python:3.12

# system deps
RUN microdnf install -y tar gzip unzip wget xz && microdnf clean all

# ffmpeg static
RUN curl -L -o /tmp/ffmpeg.tar.xz https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz \
  && tar -xJf /tmp/ffmpeg.tar.xz -C /opt \
  && ln -s /opt/ffmpeg-*-amd64-static/ffmpeg /usr/local/bin/ffmpeg \
  && ln -s /opt/ffmpeg-*-amd64-static/ffprobe /usr/local/bin/ffprobe

# yt-dlp
RUN pip install --no-cache-dir yt-dlp

# app code
COPY app.py ${LAMBDA_TASK_ROOT}/app.py

CMD ["app.handler"]
```

src/fetch_captions/app.py
```
import os, tempfile, subprocess, glob
import boto3

s3 = boto3.client("s3")
BUCKET = os.environ["BUCKET"]

def handler(event, _):
    url = event["url"]
    vid = event["video_id"]
    langs = event.get("langs","en")
    base = event.get("base", f"youtube/{vid}")
    with tempfile.TemporaryDirectory() as tmp:
        # Download auto captions only, convert to srt for easy parsing
        cmd = [
            "yt-dlp",
            "--write-auto-sub",
            "--skip-download",
            "--sub-langs", langs,
            "--convert-subs", "srt",
            "--output", f"{tmp}/%(id)s",
            url
        ]
        subprocess.check_call(cmd)
        for path in glob.glob(f"{tmp}/*.*"):
            name = os.path.basename(path)
            s3.upload_file(path, BUCKET, f"{base}/captions/{name}")
    return {"video_id": vid, "base": base, "langs": langs}
```

10) Lambda: check captions

src/check_captions.py
```
import os
import boto3

s3 = boto3.client("s3")
BUCKET = os.environ["BUCKET"]

def handler(event, _):
    base = event.get("base")
    vid = event.get("video_id")
    prefix = f"{base}/captions/"
    resp = s3.list_objects_v2(Bucket=BUCKET, Prefix=prefix)
    has = False
    files = []
    for obj in resp.get("Contents", []):
        key = obj["Key"]
        if key.endswith(".srt") or key.endswith(".vtt"):
            has = True
            files.append(key)
    return {"has": has, "files": files, "video_id": vid, "base": base}
```

11) Lambda: extract text (normalize SRT/VTT → TXT)
src/extract_text.py
```
import os, re
import boto3
from common import s3_get_text, s3_put_text

s3 = boto3.client("s3")
BUCKET = os.environ["BUCKET"]

def strip_srt(text: str) -> str:
    text = re.sub(r"\r\n", "\n", text)
    text = re.sub(r"^\d+\s*$", "", text, flags=re.M)  # remove indices
    text = re.sub(r"\d{2}:\d{2}:\d{2},\d{3}\s-->\s.*", "", text)
    text = re.sub(r"<[^>]+>", "", text)               # basic tag strip
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def strip_vtt(text: str) -> str:
    text = re.sub(r"\r\n", "\n", text)
    text = re.sub(r"^WEBVTT.*\n", "", text)
    text = re.sub(r"\nNOTE.*(\n(?!\n).*)*", "", text)
    text = re.sub(r"\d{2}:\d{2}:\d{2}\.\d{3}\s-->\s.*", "", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def handler(event, _):
    base = event["base"]
    files = event.get("check", {}).get("files", [])
    # prefer SRT if both exist
    srt = [f for f in files if f.endswith(".srt")]
    vtt = [f for f in files if f.endswith(".vtt")]
    key = srt[0] if srt else (vtt[0] if vtt else None)
    if not key:
        raise RuntimeError("No caption files to extract")
    raw = s3_get_text(key)
    txt = strip_srt(raw) if key.endswith(".srt") else strip_vtt(raw)
    out = f"{base}/transcript/en.txt"
    s3_put_text(out, txt)
    return {"transcript_key": out, "base": base}
```

12) Lambda: format for ChatGPT
src/format_chatgpt.py
```
from common import s3_get_text, s3_put_text

def normalize_for_chatgpt(text: str) -> str:
    # Keep it plain. Remove caption noise and dupe blanks.
    lines = [ln.strip() for ln in text.splitlines()]
    # Remove lingering numeric-only or tic marks
    lines = [ln for ln in lines if ln and not ln.isdigit()]
    out = "\n".join(lines)
    out = "\n".join([l for i,l in enumerate(out.splitlines()) if i==0 or l != out.splitlines()[i-1]])
    return out.strip()

def handler(event, _):
    base = event["base"]
    transcript_key = event["extract"]["transcript_key"]
    raw = s3_get_text(transcript_key)
    cleaned = normalize_for_chatgpt(raw)
    out = f"{base}/transcript/chatgpt_en.txt"
    s3_put_text(out, cleaned)
    return {"chatgpt_key": out, "base": base}
```


13) Lambda: email via SES
src/email_notification.py
```
import os, email.utils, mimetypes
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
import boto3
from common import s3_get_text

SES_FROM = os.environ["SES_FROM"]
BUCKET = os.environ["BUCKET"]

ses = boto3.client("ses")

def handler(event, _):
    to = event.get("email")
    if not to:
        # allow fallback from meta
        to = event.get("chatgpt", {}).get("email") or event.get("email")
    base = event["base"]
    key = event["chatgpt"]["chatgpt_key"]
    vid = event["video_id"]

    body_txt = s3_get_text(key)
    msg = MIMEMultipart()
    msg["Subject"] = f"YouTube transcript ready: {vid}"
    msg["From"] = SES_FROM
    msg["To"] = to or SES_FROM

    # Inline message
    msg.attach(MIMEText("Transcript attached. Use this with ChatGPT.\n", "plain"))

    # Attachment
    part = MIMEApplication(body_txt.encode("utf-8"), Name=f"{vid}.txt")
    part.add_header("Content-Disposition", "attachment", filename=f"{vid}.txt")
    msg.attach(part)

    ses.send_raw_email(
        Source=SES_FROM,
        Destinations=[to] if to else [SES_FROM],
        RawMessage={"Data": msg.as_string()}
    )

    return {"emailed": True, "to": to, "key": key}
```

14) Optional: Transcribe fallback
src/transcribe_audio.py (skeleton, only if you want non-captioned videos handled)
```
import os, subprocess, tempfile, boto3
from common import s3_put_text

s3 = boto3.client("s3")
transcribe = boto3.client("transcribe")
BUCKET = os.environ["BUCKET"]

def handler(event, _):
    # You can also grab audio via yt-dlp quickly here, then Transcribe
    # For brevity, we assume audio is already in S3 and submit the job.
    # Fill out to your needs later.
    base = event["base"]
    # Once you have transcript JSON, convert to plain text:
    text = "Transcribe output here"
    out = f"{base}/transcript/en.txt"
    s3_put_text(out, text)
    return {"transcript_key": out, "base": base}
```

16) CLI: yt-transcribe command

pyproject.toml
```
[project]
name = "yt-transcribe-cli"
version = "0.1.0"
description = "Start the yt-transcribe Step Functions pipeline from your terminal."
requires-python = ">=3.10"
dependencies = ["boto3"]

[project.scripts]
yt-transcribe = "cli.main:run"
```

cli/main.py
```
import os, sys, json, argparse, boto3

def run():
    p = argparse.ArgumentParser()
    p.add_argument("url")
    p.add_argument("--email", default=os.environ.get("YT_EMAIL"))
    p.add_argument("--langs", default="en")
    p.add_argument("--state-machine-arn", default=os.environ.get("STATE_MACHINE_ARN"))
    args = p.parse_args()

    if not args.state_machine_arn:
        print("STATE_MACHINE_ARN not set. Export it or pass --state-machine-arn.", file=sys.stderr)
        sys.exit(1)

    sfn = boto3.client("stepfunctions", region_name=os.environ.get("AWS_REGION","us-east-1"))
    payload = {"url": args.url, "email": args.email, "langs": args.langs}
    resp = sfn.start_execution(stateMachineArn=args.state_machine_arn, input=json.dumps(payload))
    print(f"Started execution: {resp['executionArn']}")
```

Install globally
```
pipx install -e .   # from repo root with pyproject.toml
# or: pip install -e .
```

Usage
```
export AWS_PROFILE=papasan
export AWS_REGION=us-east-1
export BUCKET=your-bucket
export SES_FROM=you@yourdomain.com
export STATE_MACHINE_ARN="arn:aws:states:us-east-1:123456789012:stateMachine:yt-transcribe-pipeline-production"

yt-transcribe "https://www.youtube.com/watch?v=VIDEO_ID" --email you@yourdomain.com
```

17) Deployment
```
# one-time: verify SES sender (domain or email) in the same region
# then:
npm i
serverless plugin install -n serverless-step-functions
serverless plugin install -n serverless-python-requirements

# build + deploy
AWS_PROFILE=papasan AWS_REGION=us-east-1 BUCKET=your-bucket SES_FROM=you@domain.com serverless deploy --stage production

# after deploy, set STATE_MACHINE_ARN from output or AWS Console
export STATE_MACHINE_ARN=$(aws stepfunctions list-state-machines --query "stateMachines[?name=='yt-transcribe-pipeline-production'].stateMachineArn|[0]" --output text)
```

18) Notes and limits
  • Lambda container for fetchCaptions has 15-minute cap. Fine for single videos. For playlists or long content, split jobs or move to ECS.
  • If your SES is in sandbox, verify recipient emails or move out of sandbox.
  • If you need multiple languages, set --langs "en,es" and adjust extract_text.py to loop files.
  • Security: validate inputs; never shell with untrusted args except via yt-dlp controlled flags.
  • Observability: CloudWatch logs on each function; Step Functions graph for tracing.

19) Testing

Local lightweight test with AWS creds:
```
# Dry run Lambdas locally via serverless if desired
serverless invoke local --function resolveInput --data '{"url":"https://youtu.be/dQw4w9WgXcQ","email":"you@domain.com"}'

# Start pipeline
yt-transcribe "https://youtu.be/dQw4w9WgXcQ" --email you@domain.com

# Verify outputs in S3:
aws s3 ls s3://$BUCKET/youtube/VIDEO_ID/ --recursive
```

20) Future enhancements
  • Add dedupe: skip if chatgpt_en.txt exists and is fresh.
  • Add SQS between FormatForChatGPT and emailNotification.
  • Support webhook callback to n8n or your app.
  • Store video metadata via yt-dlp --print or --write-info-json into meta.json.

21) Quick sanity checklist
  • BUCKET exists and your role can read/write.
  • SES identity verified and out of sandbox if sending to arbitrary recipients.
  • STATE_MACHINE_ARN exported for CLI.
  • fetchCaptions image built by Serverless on deploy.
  • Test with a short video first.


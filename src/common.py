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



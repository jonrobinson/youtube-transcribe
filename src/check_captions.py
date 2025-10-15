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



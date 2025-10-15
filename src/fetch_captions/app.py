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
        cmd = [
            "yt-dlp",
            "--write-auto-sub",
            "--skip-download",
            "--sub-langs", langs,
            "--sub-format", "vtt",
            "--output", f"{tmp}/%(id)s",
            url
        ]
        subprocess.check_call(cmd)
        for path in glob.glob(f"{tmp}/*.*"):
            name = os.path.basename(path)
            s3.upload_file(path, BUCKET, f"{base}/captions/{name}")
    return {"video_id": vid, "base": base, "langs": langs}



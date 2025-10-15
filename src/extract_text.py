import os, re
import boto3
from common import s3_get_text, s3_put_text

s3 = boto3.client("s3")
BUCKET = os.environ["BUCKET"]

def strip_srt(text: str) -> str:
    text = re.sub(r"\r\n", "\n", text)
    text = re.sub(r"^\d+\s*$", "", text, flags=re.M)
    text = re.sub(r"\d{2}:\d{2}:\d{2},\d{3}\s-->\s.*", "", text)
    text = re.sub(r"<[^>]+>", "", text)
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



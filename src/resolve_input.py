from common import extract_video_id, s3_put_json
import os, time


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



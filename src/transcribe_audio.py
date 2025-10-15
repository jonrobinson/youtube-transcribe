import os
from common import s3_put_text


def handler(event, _):
    base = event["base"]
    text = "Transcribe output here"
    out = f"{base}/transcript/en.txt"
    s3_put_text(out, text)
    return {"transcript_key": out, "base": base}



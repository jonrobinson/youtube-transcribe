import os, email.utils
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
        to = event.get("chatgpt", {}).get("email") or event.get("email")
    base = event["base"]
    key = event["chatgpt"]["chatgpt_key"]
    vid = event["video_id"]

    body_txt = s3_get_text(key)
    msg = MIMEMultipart()
    msg["Subject"] = f"YouTube transcript ready: {vid}"
    msg["From"] = SES_FROM
    msg["To"] = to or SES_FROM

    msg.attach(MIMEText("Transcript attached. Use this with ChatGPT.\n", "plain"))

    part = MIMEApplication(body_txt.encode("utf-8"), Name=f"{vid}.txt")
    part.add_header("Content-Disposition", "attachment", filename=f"{vid}.txt")
    msg.attach(part)

    ses.send_raw_email(
        Source=SES_FROM,
        Destinations=[to] if to else [SES_FROM],
        RawMessage={"Data": msg.as_string()}
    )

    return {"emailed": True, "to": to, "key": key}



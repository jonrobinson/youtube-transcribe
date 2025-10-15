from common import s3_get_text, s3_put_text


def normalize_for_chatgpt(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln and not ln.isdigit()]
    out = "\n".join(lines)
    out_lines = out.splitlines()
    deduped = []
    for i, l in enumerate(out_lines):
        if i == 0 or l != out_lines[i - 1]:
            deduped.append(l)
    return "\n".join(deduped).strip()

def handler(event, _):
    base = event["base"]
    transcript_key = event["extract"]["transcript_key"]
    raw = s3_get_text(transcript_key)
    cleaned = normalize_for_chatgpt(raw)
    out = f"{base}/transcript/chatgpt_en.txt"
    s3_put_text(out, cleaned)
    return {"chatgpt_key": out, "base": base}



# Lambda container image with yt-dlp only (no ffmpeg required)
FROM public.ecr.aws/lambda/python:3.12

# yt-dlp
RUN pip install --no-cache-dir yt-dlp

# app code
COPY app.py ${LAMBDA_TASK_ROOT}/app.py

CMD ["app.handler"]



FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
RUN groupadd -g 10001 app && useradd --no-log-init -u 10001 -g app -d /app app && mkdir /app/runtime && chown app:app /app/runtime
COPY locks/ /app/locks/
ARG PROFILE=core
RUN case "$PROFILE" in core|cloud) ;; *) exit 2 ;; esac && pip install --no-cache-dir -r "locks/${PROFILE}.txt"
COPY praxistrace/ /app/praxistrace/
COPY data/ /app/data/
COPY evaluation/questions.jsonl /app/evaluation/questions.jsonl
USER 10001:10001
EXPOSE 8040
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8040/healthz',timeout=3)"]
CMD ["python", "-m", "praxistrace", "serve", "--host", "0.0.0.0"]

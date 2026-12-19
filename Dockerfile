# NaijaScribe production image.
# Ubuntu 24.04 matches the ffmpeg 6.1.1 stack used for the local subtitle tests.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    MALLOC_ARENA_MAX=2 \
    HF_HUB_DISABLE_TELEMETRY=1 \
    PATH="/opt/venv/bin:$PATH"

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        ffmpeg \
        python3 \
        python3-pip \
        python3-venv \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /opt/venv

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/requirements.txt

# Non-root runtime user; matches the uid that owns the EBS data directories.
RUN useradd --system --uid 10001 --create-home --home-dir /home/appuser \
        --shell /usr/sbin/nologin appuser

COPY --chown=appuser:appuser . /app
RUN mkdir -p /app/models /app/out/uploads /app/out/video_jobs \
    && chown -R appuser:appuser /app/models /app/out

USER appuser
EXPOSE 5000

ENTRYPOINT ["bash", "scripts/docker-entrypoint.sh"]

# ---- Stage 1: Build ----
FROM python:3.11-slim AS builder

WORKDIR /app

COPY requirements.txt .
# mediapipe kéo theo OpenCV bản có giao diện — đổi sang bản headless trong cùng RUN để giữ 1 layer duy nhất
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt \
    && V=$(/opt/venv/bin/pip show opencv-contrib-python | sed -n 's/^Version: //p') \
    && /opt/venv/bin/pip uninstall -y opencv-contrib-python \
    && /opt/venv/bin/pip install --no-cache-dir --no-deps "opencv-contrib-python-headless==$V"

# ---- Stage 2: Production ----
FROM python:3.11-slim

WORKDIR /app

# Thư viện C của mediapipe nạp libEGL/libGLES khi khởi động kể cả chạy CPU (camera phân tích sau cuộc gọi)
RUN apt-get update && apt-get install -y --no-install-recommends libegl1 libgles2 && rm -rf /var/lib/apt/lists/*

# Copy installed packages from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
ENV PYTHONPATH=/app:/app/src

# Security: run as non-root user
RUN useradd -m appuser

# Copy application code
COPY . .

# Create data directory with correct ownership
RUN mkdir -p /app/data && chown -R appuser:appuser /app

USER appuser

# Git SHA của bản deploy, đọc ở GET /api/v1/ping để biết VM đang chạy đúng bản nào
ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/ready')" || exit 1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]

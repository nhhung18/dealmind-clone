#!/usr/bin/env bash
# Chạy trên VM bằng root: giải nén mã nguồn, build image ngay trên VM, migrate DB rồi bật lại stack.
#   sudo bash deploy.sh <tag> <mã-nguồn.tar.gz>
# File mã nguồn tạo bằng: git archive --format=tar.gz -o dealmind-src.tar.gz HEAD
set -euo pipefail
TAG="${1:?Truyền tag, ví dụ git SHA}"
SRC_TGZ="$(realpath "${2:?Truyền file mã nguồn .tar.gz}")"
cd /opt/dealmind
PREV_TAG="$(sed -n 's/^TAG=//p' .env)"

echo "[1/5] Giải nén mã nguồn $TAG"
rm -rf app.new && mkdir app.new && tar -xzf "$SRC_TGZ" -C app.new
rm -rf app && mv app.new app
install -m 644 app/deploy/vm/docker-compose.yml docker-compose.yml
install -m 644 app/deploy/vm/caddy/Caddyfile caddy/Caddyfile
install -m 750 app/deploy/vm/deploy-git.sh /opt/dealmind/deploy-git.sh

echo "[2/5] Build image trên VM (lần đầu lâu, các lần sau dùng cache)"
TAG="$TAG" docker compose build backend frontend
# A running stack must have a verified backup before changing TAG or schema.
if docker compose ps --status running --services | grep -qx db; then
  bash /opt/dealmind/deploy-git.sh --backup-only
elif docker volume inspect dealmind_postgres_data >/dev/null 2>&1; then
  echo "Existing database is not running; start it and take a verified backup before deploy." >&2
  exit 1
fi
# Chỉ đổi TAG sau khi build xong: build lỗi thì stack cũ vẫn chạy và .env vẫn trỏ bản cũ
sed -i "s/^TAG=.*/TAG=$TAG/" .env

echo "[3/5] Bật db, minio"
docker compose up -d --wait db minio

echo "[4/5] Migrate database"
docker compose run --rm backend alembic upgrade head

echo "[5/5] Khởi động lại stack"
docker compose up -d --remove-orphans --wait
docker compose exec -T caddy caddy reload --config /etc/caddy/Caddyfile
install -m 644 app/deploy/vm/dealmind-backup.cron /etc/cron.d/dealmind-backup

# Giữ image của bản hiện tại và bản trước (để rollback), xóa bản cũ hơn
docker images --format '{{.Repository}}:{{.Tag}}' | grep -E '^dealmind-(backend|frontend):' \
  | grep -vE ":(${TAG}|${PREV_TAG})\$" | xargs -r docker rmi >/dev/null || true
docker image prune -f >/dev/null
# Đĩa VM nhỏ (CI cũng chạy trên VM): build cache giữ tối đa 4 GB (bỏ phần dùng lâu nhất), xóa volume
# ẩn danh không gắn container. Docker ≥ 23 không xóa volume có tên (postgres_data, minio_data...).
docker builder prune --max-used-space 4GB >/dev/null || true
docker volume prune -f >/dev/null || true
rm -f "$SRC_TGZ"
echo "Đã deploy $TAG"

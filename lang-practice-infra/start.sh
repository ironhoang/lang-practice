#!/bin/bash
# Start toàn bộ stack từng bước, dừng ngay khi có lỗi.
set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
log()   { echo -e "${GREEN}[$(date +%H:%M:%S)]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*" >&2; exit 1; }

cd "$(dirname "$0")"

# ── Kiểm tra .env ─────────────────────────────────────────────────────────────
if [ ! -f .env ]; then
  if [ -f .env.example ]; then
    warn ".env chưa có — copy từ .env.example"
    cp .env.example .env
  else
    error ".env và .env.example đều không tồn tại"
  fi
fi

# ── Hàm start + chờ healthy ───────────────────────────────────────────────────
start_service() {
  local name="$1"
  log "=== Start $name ==="
  docker compose up -d --wait "$name" \
    || { echo ""; error "$name không healthy — kiểm tra: docker compose logs $name"; }
  log "$name ✓"
}

# ─────────────────────────────────────────────────────────────────────────────
log "=== Build tất cả images ==="
docker compose build

# ── Infrastructure ────────────────────────────────────────────────────────────
start_service db
start_service redis
start_service minio

# ── Core services ─────────────────────────────────────────────────────────────
start_service auth-service
start_service user-service
start_service catalog-service
start_service progress-service

# ── Audio pipeline ────────────────────────────────────────────────────────────
start_service audio-service
log "=== Start audio-worker ==="
docker compose up -d audio-worker
log "audio-worker ✓"

# ── Gateway (cuối cùng — depends on tất cả) ───────────────────────────────────
start_service gateway

echo ""
log "=== Tất cả service đã chạy ==="
docker compose ps
echo ""
log "Gateway  : http://localhost:8000"
log "MinIO UI : http://localhost:9001  (minioadmin / minioadmin)"

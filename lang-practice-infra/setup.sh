#!/bin/bash
# Chạy migration và seed cho tất cả service.
# Yêu cầu: stack đã được start (chạy start.sh trước).
set -euo pipefail

GREEN='\033[0;32m'; RED='\033[0;31m'; NC='\033[0m'
log()   { echo -e "${GREEN}[$(date +%H:%M:%S)]${NC} $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*" >&2; exit 1; }

cd "$(dirname "$0")"

# ── Hàm migrate (auto-generate nếu chưa có migration file) ───────────────────
migrate() {
  local service="$1"
  log "Migrate $service..."
  # Nếu versions/ trống thì generate migration đầu tiên
  if [ -z "$(docker compose exec "$service" sh -c 'ls alembic/versions/*.py 2>/dev/null')" ]; then
    log "  Chưa có migration — generate init..."
    docker compose exec "$service" alembic revision --autogenerate -m "init" \
      || error "Generate migration $service thất bại"
  fi
  docker compose exec "$service" alembic upgrade head \
    || error "Migration $service thất bại — kiểm tra: docker compose logs $service"
  log "$service migrate ✓"
}


# ── Kiểm tra stack đang chạy ──────────────────────────────────────────────────
if [ -z "$(docker compose ps -q 2>/dev/null)" ]; then
  error "Stack chưa chạy. Hãy chạy ./start.sh trước"
fi

echo ""
log "=== Migration ==="
migrate auth-service
migrate user-service
migrate catalog-service
migrate progress-service
migrate audio-service

echo ""
log "=== Seed ==="
log "Seed catalog-service..."
docker compose exec catalog-service python -m scripts.seed \
  || error "Seed catalog-service thất bại — kiểm tra: docker compose logs catalog-service"
log "catalog-service seed ✓"

echo ""
log "=== Setup hoàn tất ==="

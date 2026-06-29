INFRA := lang-practice-infra

# ── Khởi động ─────────────────────────────────────────────────────────────────
start:
	cd $(INFRA) && ./start.sh

# ── Migrate + seed ────────────────────────────────────────────────────────────
setup:
	cd $(INFRA) && ./setup.sh

# ── Cả 2 bước liên tiếp (dùng lần đầu) ──────────────────────────────────────
init: start setup

# ── Dừng ─────────────────────────────────────────────────────────────────────
down:
	cd $(INFRA) && docker compose down

down-clean:
	cd $(INFRA) && docker compose down -v

# ── Logs ──────────────────────────────────────────────────────────────────────
logs:
	cd $(INFRA) && docker compose logs -f

logs-%:
	cd $(INFRA) && docker compose logs -f $*

# ── Trạng thái ────────────────────────────────────────────────────────────────
ps:
	cd $(INFRA) && docker compose ps

# ── Generate migration thủ công (khi thêm model mới) ─────────────────────────
migrate-gen-%:
	cd $(INFRA) && docker compose exec $* alembic revision --autogenerate -m "$(MSG)"

# ── Rebuild 1 service cụ thể ─────────────────────────────────────────────────
rebuild-%:
	cd $(INFRA) && docker compose up -d --build $*

# ── Sync audio URLs từ html-with-audio/ vào DB ───────────────────────────────
sync-audio:
	cd $(INFRA) && docker compose exec catalog-service python -m scripts.sync_audio

.PHONY: start setup init down down-clean logs ps sync-audio

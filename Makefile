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

# ── Trạng thái ────────────────────────────────────────────────────────────────
ps:
	cd $(INFRA) && docker compose ps

# ── Logs ──────────────────────────────────────────────────────────────────────
logs:
	cd $(INFRA) && docker compose logs -f

logs-%:
	cd $(INFRA) && docker compose logs -f $*

# ── Generate migration thủ công ───────────────────────────────────────────────
migrate-gen-%:
	cd $(INFRA) && docker compose exec $* alembic revision --autogenerate -m "$(MSG)"

# ── Rebuild 1 service cụ thể ─────────────────────────────────────────────────
rebuild-%:
	cd $(INFRA) && docker compose up -d --build $*

# ── Sync audio URLs từ html-with-audio/ vào DB ───────────────────────────────
sync-audio:
	cd $(INFRA) && docker compose exec catalog-service python -m scripts.sync_audio

# ════════════════════════════════════════════════════════════════════════════════
# AUDIO PIPELINE
# ════════════════════════════════════════════════════════════════════════════════

# ── Khởi động riêng audio stack (Redis + MinIO + audio-service + audio-worker) ─
start-audio:
	cd $(INFRA) && docker compose up -d --wait redis minio audio-service
	cd $(INFRA) && docker compose up -d audio-worker
	@echo "Audio stack ready — audio-service: http://localhost:8005"
	@echo "MinIO console    : http://localhost:9001"

# ── Dừng audio stack ─────────────────────────────────────────────────────────
stop-audio:
	cd $(INFRA) && docker compose stop audio-worker audio-service minio redis

# ── Rebuild audio images (sau khi thay đổi code) ─────────────────────────────
rebuild-audio:
	cd $(INFRA) && docker compose up -d --build audio-service
	cd $(INFRA) && docker compose up -d --build audio-worker
	@echo "audio-service và audio-worker đã rebuild xong"

# ── Logs riêng cho audio pipeline ────────────────────────────────────────────
logs-audio:
	cd $(INFRA) && docker compose logs -f audio-service audio-worker

logs-worker:
	cd $(INFRA) && docker compose logs -f audio-worker

# ── Xem task đang chạy trong Celery worker ───────────────────────────────────
worker-inspect:
	cd $(INFRA) && docker compose exec audio-worker \
		celery -A app.celery_app.celery_app inspect active

# ── Xem queue đang có bao nhiêu task chờ ─────────────────────────────────────
worker-queue:
	cd $(INFRA) && docker compose exec audio-worker \
		celery -A app.celery_app.celery_app inspect reserved

# ── Test upload audio nhanh (cần file test.wav ở thư mục hiện tại) ───────────
# Dùng x-user-id giả, bypass gateway, gọi thẳng audio-service
test-audio:
	@if [ ! -f test.wav ]; then \
		echo "Thiếu test.wav — tạo file âm thanh test 3 giây:"; \
		echo "  ffmpeg -f lavfi -i 'sine=frequency=440:duration=3' test.wav"; \
		exit 1; \
	fi
	@echo "Uploading test.wav..."
	@curl -s -X POST http://localhost:8005/audio/submissions \
		-H "x-user-id: 00000000-0000-0000-0000-000000000001" \
		-F "file=@test.wav" \
		-F "exercise_type=phrase" \
		-F "target_id=00000000-0000-0000-0000-000000000002" \
		-F "target_text=Stick to a routine" | python3 -m json.tool

# ── Poll kết quả submission (dùng: make poll-audio ID=<submission_id>) ────────
poll-audio:
	@curl -s http://localhost:8005/audio/submissions/$(ID) \
		-H "x-user-id: 00000000-0000-0000-0000-000000000001" | python3 -m json.tool

# ── Generate migration cho audio-service ─────────────────────────────────────
migrate-gen-audio:
	cd $(INFRA) && docker compose exec audio-service \
		alembic revision --autogenerate -m "$(MSG)"

.PHONY: start setup init down down-clean ps logs \
        sync-audio \
        start-audio stop-audio rebuild-audio \
        logs-audio logs-worker \
        worker-inspect worker-queue \
        test-audio poll-audio \
        migrate-gen-audio

.PHONY: build start stop down down-clean migrate seed init logs ps

build:
	docker compose build

start:
	docker compose up -d

stop:
	docker compose stop

down:
	docker compose down

down-clean:
	docker compose down -v

migrate:
	docker compose exec app alembic upgrade head

seed:
	docker compose exec app python scripts/seed.py

init: start
	@echo "Chờ app khởi động..."
	@sleep 5
	$(MAKE) migrate
	$(MAKE) seed

logs:
	docker compose logs -f

logs-app:
	docker compose logs -f app

ps:
	docker compose ps

rebuild:
	docker compose up -d --build app

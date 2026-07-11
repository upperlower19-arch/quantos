.PHONY: up down logs status install-autostart build

up:
	@bash scripts/quantos-up.sh

down:
	docker compose down

logs:
	docker compose logs -f

status:
	@curl -sf http://localhost:8000/health | python3 -m json.tool 2>/dev/null || echo "API down"
	@curl -sf -o /dev/null -w "Web: %{http_code}\n" http://localhost:3000/ 2>/dev/null || echo "Web down"
	@docker compose ps

build:
	cd web && npm run build

install-autostart:
	@bash scripts/install-autostart.sh
	@bash scripts/install-ollama-autostart.sh

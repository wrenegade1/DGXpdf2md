.PHONY: build up down logs restart clean test help

help:
	@echo "PDF to Markdown Converter - Docker Commands"
	@echo ""
	@echo "  make build      - Build all Docker images"
	@echo "  make up         - Start all services"
	@echo "  make down       - Stop all services"
	@echo "  make logs       - View logs from all services"
	@echo "  make restart    - Restart all services"
	@echo "  make clean      - Stop and remove containers, volumes"
	@echo "  make test       - Test API endpoints"
	@echo "  make vllm-logs  - View vLLM server logs"
	@echo "  make api-logs   - View PDF converter API logs"

build:
	docker compose build --no-cache

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f

restart:
	docker compose restart

clean:
	docker compose down -v
	docker system prune -f

test:
	@echo "Testing API health..."
	@curl -s http://localhost:8001/health | jq . || echo "API not responding"
	@echo ""
	@echo "Testing vLLM health..."
	@curl -s http://localhost:8000/health | jq . || echo "vLLM not responding"

vllm-logs:
	docker compose logs -f vllm-server

api-logs:
	docker compose logs -f pdf2md-api

status:
	@echo "Service Status:"
	@docker compose ps


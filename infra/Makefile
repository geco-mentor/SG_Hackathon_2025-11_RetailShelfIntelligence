.PHONY: help build up down logs clean test

help:
	@echo "Retail Shelf Intelligence - Makefile Commands"
	@echo "=============================================="
	@echo "make build       - Build all Docker images"
	@echo "make up          - Start all services"
	@echo "make down        - Stop all services"
	@echo "make logs        - View logs from all services"
	@echo "make clean       - Remove all containers and volumes"
	@echo "make test        - Run health checks"
	@echo "make dev         - Start services in development mode"
	@echo "make prod        - Start services in production mode"

build:
	docker-compose -f docker-compose.yml build

up:
	docker-compose -f docker-compose.yml up -d
	@echo ""
	@echo "Services started! Access points:"
	@echo "  API:       http://localhost:8000"
	@echo "  API Docs:  http://localhost:8000/docs"
	@echo "  CV Service: http://localhost:8001"
	@echo "  Rules:     http://localhost:8002"
	@echo "  Dashboard: http://localhost:8501"
	@echo "  Mobile:    http://localhost:19000"

down:
	docker-compose -f docker-compose.yml down

logs:
	docker-compose -f docker-compose.yml logs -f

clean:
	docker-compose -f docker-compose.yml down -v
	docker system prune -f

test:
	@echo "Testing API Service..."
	@curl -s http://localhost:8000/health || echo "API not available"
	@echo "\nTesting CV Service..."
	@curl -s http://localhost:8001/health || echo "CV not available"
	@echo "\nTesting Rules Service..."
	@curl -s http://localhost:8002/health || echo "Rules not available"

dev:
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml up

prod:
	docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

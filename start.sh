#!/bin/bash

echo "=========================================="
echo "Retail Shelf Intelligence MVP"
echo "=========================================="
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "Creating .env file from .env.example..."
    cp .env.example .env
    echo "✅ .env file created"
else
    echo "✅ .env file already exists"
fi

echo ""
echo "Starting services with Docker Compose..."
echo ""

cd infra

# Build and start services
docker-compose up --build -d

echo ""
echo "⏳ Waiting for services to be ready..."
sleep 10

echo ""
echo "=========================================="
echo "Services Status"
echo "=========================================="

# Check service health
check_service() {
    service_name=$1
    url=$2

    if curl -s "$url" > /dev/null 2>&1; then
        echo "✅ $service_name is running at $url"
    else
        echo "⏳ $service_name is starting... (may take a few moments)"
    fi
}

check_service "API Service" "http://localhost:8000/health"
check_service "CV Service" "http://localhost:8001/health"
check_service "Rules Service" "http://localhost:8002/health"
check_service "Dashboard" "http://localhost:8501"

echo ""
echo "=========================================="
echo "Access Points"
echo "=========================================="
echo "📊 Dashboard:       http://localhost:8501"
echo "🔌 API Docs:        http://localhost:8000/docs"
echo "🤖 CV Service:      http://localhost:8001/docs"
echo "📋 Rules Service:   http://localhost:8002/docs"
echo "📱 Mobile App:      http://localhost:19000"
echo ""
echo "=========================================="
echo "Useful Commands"
echo "=========================================="
echo "View logs:          cd infra && docker-compose logs -f"
echo "Stop services:      cd infra && docker-compose down"
echo "Restart:            cd infra && docker-compose restart"
echo "=========================================="

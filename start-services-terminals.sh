#!/bin/bash

# Script to start all RetailShelf services in separate terminal windows

PROJECT_DIR="/Users/abinayavelusamy/Documents/AI Hackathon/RetailShelf"

echo "Starting all services in separate Terminal windows..."

# Start API Service
osascript -e "tell application \"Terminal\" to do script \"cd '$PROJECT_DIR/svc-api' && echo '==== API Service ====' && python3 main.py\""

# Start CV Service
osascript -e "tell application \"Terminal\" to do script \"cd '$PROJECT_DIR/svc-cv' && echo '==== CV Service ====' && python3 main.py\""

# Start Staff Web App
osascript -e "tell application \"Terminal\" to do script \"cd '$PROJECT_DIR/app-staff-web' && echo '==== Staff Web App ====' && npm run dev\""

# Start Mobile App
osascript -e "tell application \"Terminal\" to do script \"cd '$PROJECT_DIR/app-mobile' && echo '==== Mobile App ====' && npx expo start --clear --reset-cache\""

echo "✅ All services are starting in separate Terminal windows!"
echo ""
echo "Services running:"
echo "  1. API Service (svc-api) - Port 8001"
echo "  2. CV Service (svc-cv) - Port 8002"
echo "  3. Staff Web App - Port 5173"
echo "  4. Mobile App - Expo Dev Server"

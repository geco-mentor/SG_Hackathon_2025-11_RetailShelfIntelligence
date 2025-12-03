#!/bin/bash

# RetailShelf - Start All Services
# This script opens 4 terminal tabs and starts each service

echo "🚀 Starting RetailShelf Services..."

# Get the project directory
PROJECT_DIR="/Users/abinayavelusamy/Documents/AI Hackathon/RetailShelf"

# Function to open new terminal tab and run command (for macOS Terminal)
open_terminal_tab() {
    osascript -e "tell application \"Terminal\"
        do script \"cd '$1' && $2\"
        activate
    end tell"
}

# Start API Service (Port 8000)
echo "📡 Starting API Service on port 8000..."
open_terminal_tab "$PROJECT_DIR/svc-api" "source venv/bin/activate && python3 main.py"

# Wait a bit
sleep 2

# Start CV Service (Port 8002)
echo "🔍 Starting CV Service on port 8002..."
open_terminal_tab "$PROJECT_DIR/svc-cv" "source venv/bin/activate && python3 main.py"

# Wait a bit
sleep 2

# Start Staff Web App (Port 3001)
echo "🌐 Starting Staff Web App on port 3001..."
open_terminal_tab "$PROJECT_DIR/app-staff-web" "npm run dev"

# Wait a bit
sleep 2

# Start Mobile App (Expo)
echo "📱 Starting Mobile App..."
open_terminal_tab "$PROJECT_DIR/app-mobile" "npx expo start"

echo ""
echo "✅ All services are starting!"
echo ""
echo "Service URLs:"
echo "  • API Service:     http://localhost:8000"
echo "  • CV Service:      http://localhost:8002"
echo "  • Staff Web App:   http://localhost:3001"
echo "  • Mobile App:      Expo DevTools will open"
echo ""
echo "Note: It may take a few seconds for all services to fully start."

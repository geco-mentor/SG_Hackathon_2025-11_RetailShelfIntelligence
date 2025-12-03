#!/bin/bash
# Start CV Inference Service
set -e

cd "$(dirname "$0")"

echo "🚀 Starting CV Inference Service"
echo "=================================="
echo ""

# Create venv if needed
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate and install
source venv/bin/activate
pip install -q --upgrade pip
echo "Installing dependencies (this may take a few minutes for first-time setup)..."
pip install -q -r requirements.txt

# Start server
echo "✅ Starting server on http://localhost:8002"
echo "📚 API docs at http://localhost:8002/docs"
echo ""
python3 main.py

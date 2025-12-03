#!/bin/bash
set -e
PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_ROOT/svc-cv"
echo "==== CV Service (Port 8002) ===="
echo "Working directory: $(pwd)"
python3 main.py

#!/bin/bash
set -e
PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_ROOT/app-staff-web"
echo "==== Staff Web Dashboard (Port 5173) ===="
echo "Working directory: $(pwd)"
npm run dev

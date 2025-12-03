#!/bin/bash
set -e
PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_ROOT/app-mobile"
echo "==== Mobile App (Expo) ===="
echo "Working directory: $(pwd)"
npx expo start

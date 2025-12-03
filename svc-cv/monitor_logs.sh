#!/bin/bash
# Monitor CV service logs in real-time
# Usage: ./monitor_logs.sh [filter]
# Examples:
#   ./monitor_logs.sh              # Show all logs
#   ./monitor_logs.sh VLM          # Show only VLM-related logs
#   ./monitor_logs.sh ERROR        # Show only errors

LOG_FILE="/tmp/svc-cv-new.log"
FILTER="${1:-}"

echo "📊 Monitoring CV Service Logs"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "Log file: $LOG_FILE"
echo "Filter: ${FILTER:-[none]}"
echo ""
echo "Press Ctrl+C to stop"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Check if log file exists
if [ ! -f "$LOG_FILE" ]; then
    echo "⚠️  Log file not found: $LOG_FILE"
    echo ""
    echo "Service might be running elsewhere. Try:"
    echo "  ps aux | grep 'python.*main.py' | grep svc-cv"
    exit 1
fi

# Tail with optional filter
if [ -z "$FILTER" ]; then
    tail -f "$LOG_FILE"
else
    tail -f "$LOG_FILE" | grep --line-buffered "$FILTER"
fi

#!/bin/bash
# Watch CV inference in real-time
# Shows key metrics for YOLO+VLM pipeline

LOG_FILE="/tmp/svc-cv-fixed.log"

echo "🔍 Watching CV Inference Pipeline"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "Pipeline: YOLO (bboxes) → VLM (identification)"
echo "Log file: $LOG_FILE"
echo ""
echo "Showing: Detection events, timing, and results"
echo "Press Ctrl+C to stop"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Check if log file exists
if [ ! -f "$LOG_FILE" ]; then
    echo "⚠️  Log file not found: $LOG_FILE"
    echo "Service might not be running. Start it with:"
    echo "  cd svc-cv && source venv/bin/activate && python3 main.py"
    exit 1
fi

# Tail and filter for key events
tail -f "$LOG_FILE" | grep --line-buffered -E "Processing scan|YOLO detected|Using VLM|VLM identification completed|Inference completed|identified|ERROR|WARN" | while read line; do
    # Color code output
    if echo "$line" | grep -q "Processing scan"; then
        echo ""
        echo "┌────────────────────────────────────────────┐"
        echo "│  📸 NEW SCAN                                │"
        echo "└────────────────────────────────────────────┘"
    elif echo "$line" | grep -q "YOLO detected"; then
        # Extract number of boxes
        boxes=$(echo "$line" | grep -oE "[0-9]+ bounding boxes")
        time=$(echo "$line" | grep -oE "[0-9]+\.[0-9]+ms")
        echo "  ├─ 🎯 YOLO: $boxes in $time"
    elif echo "$line" | grep -q "Using VLM"; then
        boxes=$(echo "$line" | grep -oE "[0-9]+ bounding boxes")
        echo "  ├─ 🤖 VLM: Identifying products in $boxes..."
    elif echo "$line" | grep -q "VLM identification completed"; then
        time=$(echo "$line" | grep -oE "[0-9]+\.[0-9]+ms")
        echo "  ├─ ✅ VLM done in $time"
    elif echo "$line" | grep -q "Inference completed"; then
        # Extract metrics
        method=$(echo "$line" | grep -oE "yolo\+vlm|yolo\+ocr|vlm")
        detections=$(echo "$line" | grep -oE "[0-9]+ detections")
        identified=$(echo "$line" | grep -oE "\([0-9]+ identified\)" | grep -oE "[0-9]+")
        latency=$(echo "$line" | grep -oE "[0-9]+\.[0-9]+ms")

        echo "  └─ 📊 Results: $detections ($identified SKUs) via $method in $latency"
        echo ""
    elif echo "$line" | grep -q "ERROR"; then
        echo "  ❌ ERROR: $line"
    elif echo "$line" | grep -q "WARN"; then
        echo "  ⚠️  WARNING: $line"
    fi
done

#!/bin/bash
# Auto-start training after data generation completes

echo "🔄 Waiting for data generation to complete..."

# Wait for data generation process to finish
while ps aux | grep "generate_training_data.py" | grep -v grep > /dev/null; do
    sleep 5
done

echo "✅ Data generation complete!"
echo ""
echo "📊 Verifying dataset..."
train_count=$(find datasets/retail_shelf/train/images -name "*.jpg" 2>/dev/null | wc -l)
valid_count=$(find datasets/retail_shelf/valid/images -name "*.jpg" 2>/dev/null | wc -l)
test_count=$(find datasets/retail_shelf/test/images -name "*.jpg" 2>/dev/null | wc -l)

echo "   Train: $train_count images"
echo "   Valid: $valid_count images"
echo "   Test: $test_count images"
echo ""

if [ "$train_count" -lt 100 ]; then
    echo "❌ Error: Not enough training images generated"
    exit 1
fi

echo "🚀 Starting model training..."
echo "   Model: YOLOv8 Nano"
echo "   Epochs: 100"
echo "   Batch: 8"
echo "   Device: CPU"
echo ""
echo "⏱️  Estimated time: 2-3 hours"
echo "================================================"
echo ""

cd "/Users/abinayavelusamy/Documents/AI Hackathon/RetailShelf/svc-cv"
source venv/bin/activate
python3 train_model.py --model yolov8n --epochs 100 --batch 8

echo ""
echo "================================================"
echo "✅ Training complete!"
echo "📁 Model saved to: runs/detect/retail_shelf_train2/weights/best.pt"
echo ""

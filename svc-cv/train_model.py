#!/usr/bin/env python3
"""
Train custom YOLOv8 model for retail shelf detection

Usage:
    python3 train_model.py --model yolov8n --epochs 100
    python3 train_model.py --model yolov8s --epochs 150 --batch 16
"""
import argparse
from ultralytics import YOLO
from pathlib import Path
import yaml
import torch

def train_model(model_size='yolov8n', epochs=100, batch=16, imgsz=640):
    """
    Train YOLOv8 model on retail shelf dataset

    Args:
        model_size: yolov8n (nano), yolov8s (small), yolov8m (medium)
        epochs: Number of training epochs
        batch: Batch size (reduce if out of memory)
        imgsz: Image size for training
    """

    print("=" * 70)
    print("🚀 Starting YOLOv8 Training for Retail Shelf Detection")
    print("=" * 70)
    print()

    # Check if dataset exists
    dataset_path = Path('datasets/retail_shelf/data.yaml')
    if not dataset_path.exists():
        print("❌ ERROR: Dataset not found!")
        print()
        print("Please create your dataset first:")
        print("  1. Collect 500-1000 retail shelf images")
        print("  2. Label them using Roboflow/LabelImg/CVAT")
        print("  3. Export in YOLOv8 format to datasets/retail_shelf/")
        print()
        print("See TRAINING_GUIDE.md for detailed instructions")
        return

    # Load dataset config to show info
    with open(dataset_path, 'r') as f:
        dataset_config = yaml.safe_load(f)

    print("📊 Dataset Info:")
    print(f"  Classes: {dataset_config.get('nc', 'unknown')}")
    print(f"  Names: {dataset_config.get('names', [])}")
    print()

    # Initialize model
    print(f"🔧 Loading pretrained {model_size} model...")
    model = YOLO(f'{model_size}.pt')

    # Training parameters
    print("⚙️  Training Configuration:")
    print(f"  Model: {model_size}")
    print(f"  Epochs: {epochs}")
    print(f"  Batch size: {batch}")
    print(f"  Image size: {imgsz}")
    print(f"  Device: {'GPU' if torch.cuda.is_available() else 'CPU'}")
    print()

    # Start training
    print("🎓 Starting training...")
    print("=" * 70)
    print()

    results = model.train(
        data=str(dataset_path),
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        name='retail_shelf_train',
        patience=50,  # Early stopping
        save=True,
        save_period=10,  # Save checkpoint every 10 epochs
        plots=True,  # Generate plots

        # Data augmentation
        hsv_h=0.015,  # Hue augmentation
        hsv_s=0.7,    # Saturation augmentation
        hsv_v=0.4,    # Value augmentation
        degrees=10,   # Rotation
        translate=0.1,  # Translation
        scale=0.5,    # Scale
        shear=0.0,    # Shear
        perspective=0.0,  # Perspective
        flipud=0.0,   # Vertical flip
        fliplr=0.5,   # Horizontal flip
        mosaic=1.0,   # Mosaic augmentation
        mixup=0.0,    # Mixup augmentation

        # Hyperparameters
        lr0=0.01,     # Initial learning rate
        lrf=0.01,     # Final learning rate
        momentum=0.937,
        weight_decay=0.0005,
        warmup_epochs=3.0,
        warmup_momentum=0.8,
        warmup_bias_lr=0.1,
        box=7.5,      # Box loss weight
        cls=0.5,      # Class loss weight
        dfl=1.5,      # DFL loss weight

        # Other
        workers=8,    # Number of workers
        project='runs/detect',
        exist_ok=True,
        pretrained=True,
        optimizer='auto',
        verbose=True,
        seed=0,
        deterministic=True,
        single_cls=False,
        rect=False,
        cos_lr=False,
        close_mosaic=10,
        resume=False,
        amp=True,  # Automatic mixed precision
        fraction=1.0,
        profile=False,
        overlap_mask=True,
        mask_ratio=4,
        dropout=0.0,
        val=True,
    )

    print()
    print("=" * 70)
    print("✅ Training Complete!")
    print("=" * 70)
    print()

    # Show results
    print("📊 Training Results:")
    print(f"  Best weights: runs/detect/retail_shelf_train/weights/best.pt")
    print(f"  Last weights: runs/detect/retail_shelf_train/weights/last.pt")
    print()

    # Validate
    print("🔍 Running validation...")
    metrics = model.val()

    print()
    print("📈 Validation Metrics:")
    print(f"  mAP50: {metrics.box.map50:.3f} (target: >0.85)")
    print(f"  mAP50-95: {metrics.box.map:.3f} (target: >0.60)")
    print(f"  Precision: {metrics.box.mp:.3f}")
    print(f"  Recall: {metrics.box.mr:.3f}")
    print()

    if metrics.box.map50 > 0.85:
        print("🎉 Excellent! Model achieved >85% mAP50")
        print("   Ready for production deployment!")
    elif metrics.box.map50 > 0.70:
        print("✅ Good! Model achieved >70% mAP50")
        print("   Consider training longer or adding more data")
    else:
        print("⚠️  Model performance is below target")
        print("   Recommendations:")
        print("   - Add more training images (500+ minimum)")
        print("   - Improve labeling quality")
        print("   - Train for more epochs")
        print("   - Use larger model (e.g., yolov8s or yolov8m)")

    print()
    print("🚀 Next Steps:")
    print("  1. Test the model:")
    print("     python3 test_trained_model.py runs/detect/retail_shelf_train/weights/best.pt test-image.jpg")
    print()
    print("  2. Update config.yml:")
    print("     cv:")
    print("       model_uri: runs/detect/retail_shelf_train/weights/best.pt")
    print()
    print("  3. Restart the CV service:")
    print("     python3 main.py")
    print()
    print("  4. View training metrics:")
    print("     tensorboard --logdir runs/detect/retail_shelf_train")
    print()

def main():
    parser = argparse.ArgumentParser(description='Train YOLOv8 for retail shelf detection')
    parser.add_argument('--model', type=str, default='yolov8n',
                        choices=['yolov8n', 'yolov8s', 'yolov8m', 'yolov8l', 'yolov8x'],
                        help='Model size: n(ano), s(mall), m(edium), l(arge), x(large)')
    parser.add_argument('--epochs', type=int, default=100,
                        help='Number of training epochs (default: 100)')
    parser.add_argument('--batch', type=int, default=16,
                        help='Batch size (reduce if out of memory)')
    parser.add_argument('--imgsz', type=int, default=640,
                        help='Training image size (default: 640)')

    args = parser.parse_args()

    # Import torch here to check GPU
    try:
        import torch
        if torch.cuda.is_available():
            print(f"✅ GPU detected: {torch.cuda.get_device_name(0)}")
            print(f"   CUDA version: {torch.version.cuda}")
        else:
            print("⚠️  No GPU detected, training will use CPU (slower)")
            print("   Consider using Google Colab or AWS for GPU training")
    except ImportError:
        print("⚠️  PyTorch not found, will use CPU")

    print()

    train_model(
        model_size=args.model,
        epochs=args.epochs,
        batch=args.batch,
        imgsz=args.imgsz
    )

if __name__ == '__main__':
    main()

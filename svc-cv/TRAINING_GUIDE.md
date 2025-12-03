# 🎓 Custom YOLO Training Guide for Retail Shelf Detection

## Overview

This guide will help you train a custom YOLOv8 model on your retail shelf images to achieve 80-95% confidence detection.

---

## 📋 Prerequisites

### 1. Data Collection (You Need to Do This)

Collect **500-1000 images** of your retail shelves:

- ✅ Different store locations
- ✅ Various lighting conditions (morning, afternoon, evening)
- ✅ Multiple angles (straight-on, slight angles)
- ✅ Different distances (close-up, medium, far)
- ✅ All products you want to detect

**Example Image Requirements:**
```
data/
  raw_images/
    store_SG001_shelf_A1_001.jpg
    store_SG001_shelf_A1_002.jpg
    store_SG002_shelf_B3_001.jpg
    ... (500-1000 images)
```

### 2. Install Training Dependencies

```bash
cd svc-cv
source venv/bin/activate
pip install roboflow  # For dataset management (optional)
```

---

## 🏷️ Step 1: Label Your Images

You have three options:

### Option A: Roboflow (Recommended - Easiest)

1. **Create free account**: https://roboflow.com
2. **Create new project**: "Retail Shelf Detection"
3. **Upload your images**
4. **Label products** with bounding boxes:
   - Class 0: "Alpha_Chips" (SKU_SN_001)
   - Class 1: "Beta_Chips" (SKU_SN_002)
   - Class 2: "Fresh_Milk" (SKU_DA_001)
   - ... etc for all your SKUs
5. **Generate dataset** → Export as "YOLOv8"
6. **Download** to `svc-cv/datasets/retail_shelf/`

### Option B: LabelImg (Free Desktop Tool)

```bash
# Install LabelImg
pip install labelImg

# Run labeling tool
labelImg data/raw_images data/classes.txt

# Save annotations in YOLO format
```

### Option C: CVAT (Online Tool)

1. Go to https://cvat.ai
2. Create project and upload images
3. Label with bounding boxes
4. Export in YOLO format

---

## 📁 Step 2: Organize Your Dataset

After labeling, your dataset should look like:

```
svc-cv/
  datasets/
    retail_shelf/
      data.yaml          # Dataset configuration
      train/
        images/
          img001.jpg
          img002.jpg
          ...
        labels/
          img001.txt     # YOLO format: class_id x_center y_center width height
          img002.txt
          ...
      valid/
        images/
        labels/
      test/
        images/
        labels/
```

---

## 🔧 Step 3: Configure Dataset

Create `datasets/retail_shelf/data.yaml`:

```yaml
# Dataset configuration
path: ../datasets/retail_shelf  # Root directory
train: train/images  # Train images
val: valid/images    # Validation images
test: test/images    # Test images (optional)

# Classes - map to your SKUs
nc: 10  # Number of classes
names:
  0: Alpha_Chips      # SKU_SN_001
  1: Beta_Chips       # SKU_SN_002
  2: Fresh_Milk       # SKU_DA_001
  3: Brown_Eggs       # SKU_EG_001
  4: Water_Bottle     # SKU_BV_001
  5: Juice_Bottle     # SKU_BV_002
  6: Coffee_Cup       # SKU_BV_003
  7: Banana_Pack      # SKU_SN_003
  8: Apple_Pack       # SKU_SN_004
  9: Orange_Pack      # SKU_SN_006
```

---

## 🚀 Step 4: Train the Model

Use the training script I'll create for you (see `train_model.py`).

```bash
# Train YOLOv8 nano (fastest)
python3 train_model.py --model yolov8n --epochs 100

# Train YOLOv8 small (better accuracy)
python3 train_model.py --model yolov8s --epochs 150

# Train YOLOv8 medium (best accuracy, slower)
python3 train_model.py --model yolov8m --epochs 200
```

**Training will take:**
- CPU: 8-24 hours
- GPU (recommended): 30 minutes - 2 hours

---

## 📊 Step 5: Evaluate Results

After training:

```bash
# Test the model
python3 test_trained_model.py runs/detect/train/weights/best.pt test-image.jpg

# View training metrics
tensorboard --logdir runs/detect/train
```

**Expected Results:**
- mAP50: > 0.85 (85%+ accuracy)
- Confidence: 80-95% on real products
- Inference speed: 50-150ms per image

---

## 🔄 Step 6: Deploy Trained Model

Update your `config.yml`:

```yaml
cv:
  model_uri: runs/detect/train/weights/best.pt  # Your trained model
  conf_min: 0.60  # Can use higher threshold now!

  class_to_sku:
    0: "SKU_SN_001"  # Alpha Chips
    1: "SKU_SN_002"  # Beta Chips
    2: "SKU_DA_001"  # Fresh Milk
    3: "SKU_EG_001"  # Brown Eggs
    4: "SKU_BV_001"  # Water Bottle
    5: "SKU_BV_002"  # Juice Bottle
    6: "SKU_BV_003"  # Coffee Cup
    7: "SKU_SN_003"  # Banana Pack
    8: "SKU_SN_004"  # Apple Pack
    9: "SKU_SN_006"  # Orange Pack
```

Restart the service:
```bash
python3 main.py
```

---

## 🎯 Quick Start with Sample Data (For Testing Pipeline)

If you want to test the training pipeline before collecting your own data, you can use a public retail dataset:

```bash
# Download sample retail dataset
python3 download_sample_dataset.py

# Train on sample data (to verify pipeline works)
python3 train_model.py --model yolov8n --epochs 50
```

**Note**: This won't work for your actual products, but lets you verify the training infrastructure.

---

## 💡 Tips for Best Results

### Data Collection:
- ✅ Take photos at eye level (like customers see products)
- ✅ Include partially visible products
- ✅ Capture products at different stock levels
- ✅ Include empty shelf spaces
- ✅ Vary lighting conditions

### Labeling:
- ✅ Draw tight bounding boxes around products
- ✅ Label ALL visible products (even partially occluded)
- ✅ Be consistent with class names
- ✅ Review and fix mislabeled data

### Training:
- ✅ Use 70% train, 20% validation, 10% test split
- ✅ Start with pretrained weights (faster convergence)
- ✅ Use data augmentation (flips, rotations, brightness)
- ✅ Monitor validation loss (stop if overfitting)

---

## 📞 Need Help?

Common issues and solutions:

**Issue**: Low accuracy after training
- ✅ Add more training images (500+ minimum)
- ✅ Improve label quality
- ✅ Train for more epochs
- ✅ Use data augmentation

**Issue**: Model detects wrong products
- ✅ Check class label consistency
- ✅ Add more diverse training images
- ✅ Increase model size (nano → small → medium)

**Issue**: Slow inference
- ✅ Use smaller model (medium → small → nano)
- ✅ Reduce image size in config (640 → 480)
- ✅ Use GPU for inference

---

## 🎓 Learning Resources

- **YOLOv8 Docs**: https://docs.ultralytics.com
- **Roboflow Blog**: https://blog.roboflow.com
- **Video Tutorial**: https://www.youtube.com/watch?v=m9fH9OWn8YM

---

## ✅ Success Criteria

Your custom model is ready for production when:

- ✅ mAP50 > 85%
- ✅ Average confidence > 80%
- ✅ False positive rate < 5%
- ✅ Inference time < 200ms (CPU) or < 50ms (GPU)
- ✅ Works on real shelf photos from your stores

---

## 🚀 Next Steps

1. Collect 500-1000 retail shelf images
2. Label images using Roboflow/LabelImg/CVAT
3. Run training script (I'll create this)
4. Evaluate results
5. Deploy to production
6. Monitor and retrain with new data as needed

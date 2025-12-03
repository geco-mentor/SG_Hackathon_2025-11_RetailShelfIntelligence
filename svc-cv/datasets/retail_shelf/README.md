# Retail Shelf Dataset

Place your labeled training data here.

## Directory Structure

```
retail_shelf/
├── data.yaml              # Dataset configuration (copy from data.yaml.template)
├── train/
│   ├── images/           # Training images (.jpg, .png)
│   └── labels/           # Training labels (.txt, YOLO format)
├── valid/
│   ├── images/           # Validation images
│   └── labels/           # Validation labels
└── test/
    ├── images/           # Test images (optional)
    └── labels/           # Test labels (optional)
```

## Label Format (YOLO)

Each `.txt` file contains one line per object:
```
class_id x_center y_center width height
```

All values are normalized (0-1 range):
- `class_id`: Integer matching data.yaml classes (0-based)
- `x_center`: X coordinate of box center
- `y_center`: Y coordinate of box center
- `width`: Box width
- `height`: Box height

Example `img001.txt`:
```
0 0.5 0.3 0.1 0.15    # Alpha Chips at center-top
1 0.7 0.5 0.12 0.18   # Beta Chips at right-middle
2 0.3 0.6 0.09 0.16   # Fresh Milk at left-bottom
```

## Data Collection Tips

1. **Quantity**: 500-1000 images minimum
2. **Variety**: Different stores, lighting, angles
3. **Quality**: Clear, focused images
4. **Balance**: Similar number of images per product class
5. **Split**: 70% train, 20% valid, 10% test

## Labeling Tools

- **Roboflow** (recommended): https://roboflow.com
- **LabelImg**: `pip install labelImg`
- **CVAT**: https://cvat.ai

## Next Steps

1. Collect retail shelf images
2. Label products using one of the tools above
3. Copy `data.yaml.template` to `data.yaml`
4. Customize class names in `data.yaml`
5. Run training: `python3 ../../train_model.py --model yolov8n --epochs 100`

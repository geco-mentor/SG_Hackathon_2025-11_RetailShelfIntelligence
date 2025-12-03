#!/usr/bin/env python3
"""
Generate synthetic retail shelf training data with YOLO annotations
Creates realistic shelf images with products and corresponding label files
"""
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import requests
from io import BytesIO
import random
from pathlib import Path
import argparse
from tqdm import tqdm

# Product configuration matching your SKU list
PRODUCTS = [
    {
        'name': 'Alpha_Chips',
        'sku': 'SKU_SN_001',
        'class_id': 0,
        'urls': [
            'https://images.unsplash.com/photo-1566478989037-eec170784d0b?w=300',  # Chips
            'https://images.unsplash.com/photo-1613919113640-25732ec5e61f?w=300',  # Chips bag
        ],
        'price_range': (1.50, 3.50),
        'color': (255, 200, 100)  # For fallback
    },
    {
        'name': 'Beta_Chips',
        'sku': 'SKU_SN_002',
        'class_id': 1,
        'urls': [
            'https://images.unsplash.com/photo-1600952841320-db92ec4047ca?w=300',  # Snack bag
        ],
        'price_range': (1.80, 4.00),
        'color': (200, 150, 100)
    },
    {
        'name': 'Fresh_Milk',
        'sku': 'SKU_DA_001',
        'class_id': 2,
        'urls': [
            'https://images.unsplash.com/photo-1563636619-e9143da7973b?w=300',  # Milk carton
            'https://images.unsplash.com/photo-1550583724-b2692b85b150?w=300',  # Milk bottle
        ],
        'price_range': (2.50, 4.50),
        'color': (255, 255, 255)
    },
    {
        'name': 'Orange_Juice',
        'sku': 'SKU_BV_001',
        'class_id': 3,
        'urls': [
            'https://images.unsplash.com/photo-1600271886742-f049cd451bba?w=300',  # OJ bottle
            'https://images.unsplash.com/photo-1621506289937-a8e4df240d0b?w=300',  # Juice
        ],
        'price_range': (3.00, 5.00),
        'color': (100, 150, 255)
    },
    {
        'name': 'Chocolate_Bar',
        'sku': 'SKU_SN_004',
        'class_id': 4,
        'urls': [
            'https://images.unsplash.com/photo-1511381939415-e44015466834?w=300',  # Chocolate
            'https://images.unsplash.com/photo-1606312619070-d48b4ceb87c5?w=300',  # Chocolate bar
        ],
        'price_range': (1.20, 2.50),
        'color': (101, 67, 33)
    },
    {
        'name': 'Energy_Drink',
        'sku': 'SKU_BV_002',
        'class_id': 5,
        'urls': [
            'https://images.unsplash.com/photo-1622543925917-763c34f6e108?w=300',  # Energy drink
        ],
        'price_range': (2.00, 4.00),
        'color': (50, 200, 50)
    },
    {
        'name': 'Water_Bottle',
        'sku': 'SKU_BV_003',
        'class_id': 6,
        'urls': [
            'https://images.unsplash.com/photo-1603833797131-3c0a18fcb6b1?w=300',  # Water
            'https://images.unsplash.com/photo-1625740515558-68a42d6e2e0a?w=300',  # Water bottle
        ],
        'price_range': (1.00, 2.00),
        'color': (150, 200, 255)
    },
    {
        'name': 'Cookies',
        'sku': 'SKU_SN_005',
        'class_id': 7,
        'urls': [
            'https://images.unsplash.com/photo-1558961363-fa8fdf82db35?w=300',  # Cookies
        ],
        'price_range': (2.00, 4.50),
        'color': (210, 180, 140)
    },
    {
        'name': 'Cereal',
        'sku': 'SKU_SN_006',
        'class_id': 8,
        'urls': [
            'https://images.unsplash.com/photo-1517686748331-ee6f7afc27d3?w=300',  # Cereal box
        ],
        'price_range': (3.50, 6.00),
        'color': (255, 215, 0)
    },
    {
        'name': 'Yogurt',
        'sku': 'SKU_DA_002',
        'class_id': 9,
        'urls': [
            'https://images.unsplash.com/photo-1488477181946-6428a0291777?w=300',  # Yogurt
        ],
        'price_range': (1.50, 3.00),
        'color': (255, 192, 203)
    }
]

class ProductImageCache:
    """Cache downloaded product images"""
    def __init__(self):
        self.cache = {}
        self.cache_dir = Path('datasets/retail_shelf/.image_cache')
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get_image(self, url, product_name):
        """Get image from cache or download"""
        if url in self.cache:
            return self.cache[url].copy()

        # Check file cache
        cache_file = self.cache_dir / f"{hash(url)}.jpg"
        if cache_file.exists():
            img = cv2.imread(str(cache_file))
            if img is not None:
                self.cache[url] = img
                return img.copy()

        # Download
        try:
            response = requests.get(url, timeout=10)
            pil_img = Image.open(BytesIO(response.content))
            img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

            # Save to cache
            cv2.imwrite(str(cache_file), img)
            self.cache[url] = img
            return img.copy()
        except Exception as e:
            print(f"Failed to download {url}: {e}")
            return None

def create_price_tag(price, sku, width=120, height=60):
    """Create a price tag image"""
    tag = Image.new('RGB', (width, height), color='white')
    draw = ImageDraw.Draw(tag)

    # Draw border and header
    draw.rectangle([0, 0, width-1, height-1], outline='black', width=2)
    draw.rectangle([0, 0, width-1, height//2], fill='#FFD700', outline='black', width=1)

    try:
        font_large = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 20)
        font_small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 9)
    except:
        font_large = ImageFont.load_default()
        font_small = ImageFont.load_default()

    # Draw price
    draw.text((width//2, height//4), f"${price:.2f}", fill='black',
              font=font_large, anchor='mm')

    # Draw SKU
    draw.text((width//2, height*3//4), sku, fill='black',
              font=font_small, anchor='mm')

    return cv2.cvtColor(np.array(tag), cv2.COLOR_RGB2BGR)

def create_shelf_background(width, height, num_shelves=3):
    """Create realistic shelf background"""
    # Base background (wall)
    bg = np.ones((height, width, 3), dtype=np.uint8) * 220

    # Add texture variation
    noise = np.random.randint(-15, 15, (height, width, 3), dtype=np.int16)
    bg = np.clip(bg.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    # Draw shelf planks
    shelf_spacing = height // (num_shelves + 1)
    shelf_positions = [shelf_spacing * (i + 1) for i in range(num_shelves)]

    for y in shelf_positions:
        # Shelf plank
        cv2.rectangle(bg, (0, y-15), (width, y+15), (139, 90, 43), -1)
        # Edge line
        cv2.line(bg, (0, y), (width, y), (100, 60, 20), 2)
        # Add wood grain
        for i in range(0, width, 20):
            cv2.line(bg, (i, y-15), (i, y+15), (120, 70, 30), 1)

    return bg, shelf_positions

def place_product(shelf, product_img, x, y, bbox_list, class_id, img_width, img_height):
    """Place product on shelf and record bounding box"""
    h, w = product_img.shape[:2]

    # Ensure it fits
    if y + h > img_height:
        h = img_height - y
        product_img = product_img[:h, :]
    if x + w > img_width:
        w = img_width - x
        product_img = product_img[:, :w]

    if h <= 0 or w <= 0:
        return False

    # Place product with slight transparency for realism
    alpha = 1.0
    shelf[y:y+h, x:x+w] = cv2.addWeighted(
        shelf[y:y+h, x:x+w], 1-alpha, product_img[:h, :w], alpha, 0
    )

    # Calculate YOLO format bbox (normalized x_center, y_center, width, height)
    x_center = (x + w/2) / img_width
    y_center = (y + h/2) / img_height
    norm_width = w / img_width
    norm_height = h / img_height

    bbox_list.append({
        'class_id': class_id,
        'x_center': x_center,
        'y_center': y_center,
        'width': norm_width,
        'height': norm_height,
        'pixel_bbox': (x, y, w, h)  # For price tag placement
    })

    return True

def generate_shelf_image(image_cache, img_size=(1280, 960), products_per_shelf=(3, 6)):
    """Generate a single shelf image with products and annotations"""
    width, height = img_size

    # Create shelf background
    shelf, shelf_positions = create_shelf_background(width, height, num_shelves=3)

    # Track all bounding boxes
    bboxes = []

    # Place products on each shelf
    for shelf_idx, shelf_y in enumerate(shelf_positions):
        num_products = random.randint(*products_per_shelf)
        x_positions = sorted(random.sample(range(20, width-200, 20), num_products))

        for x in x_positions:
            # Randomly select a product
            product = random.choice(PRODUCTS)

            # Get product image
            if product['urls']:
                url = random.choice(product['urls'])
                product_img = image_cache.get_image(url, product['name'])

                if product_img is None:
                    # Fallback: create colored rectangle
                    size = (random.randint(80, 150), random.randint(100, 180))
                    product_img = np.full((size[1], size[0], 3), product['color'], dtype=np.uint8)
            else:
                # Create colored rectangle
                size = (random.randint(80, 150), random.randint(100, 180))
                product_img = np.full((size[1], size[0], 3), product['color'], dtype=np.uint8)

            # Resize product to reasonable size
            target_height = random.randint(80, 140)
            aspect = product_img.shape[1] / product_img.shape[0]
            target_width = int(target_height * aspect)
            product_img = cv2.resize(product_img, (target_width, target_height))

            # Place product above shelf
            y = shelf_y - target_height - random.randint(10, 30)

            # Place product and record bbox
            success = place_product(
                shelf, product_img, x, y, bboxes,
                product['class_id'], width, height
            )

            # Add price tag below some products (70% chance)
            if success and random.random() < 0.7:
                price = random.uniform(*product['price_range'])
                price_tag = create_price_tag(price, product['sku'], width=100, height=50)
                tag_h, tag_w = price_tag.shape[:2]

                # Get pixel bbox for placement
                px, py, pw, ph = bboxes[-1]['pixel_bbox']
                tag_x = px + (pw - tag_w) // 2
                tag_y = py + ph + 5

                # Place price tag
                if tag_y + tag_h < height and tag_x >= 0 and tag_x + tag_w < width:
                    try:
                        shelf[tag_y:tag_y+tag_h, tag_x:tag_x+tag_w] = price_tag
                    except:
                        pass

    # Apply random augmentations
    shelf = apply_augmentation(shelf)

    return shelf, bboxes

def apply_augmentation(img):
    """Apply random augmentations for training variety"""
    # Random brightness
    brightness = random.uniform(0.7, 1.3)
    img = np.clip(img * brightness, 0, 255).astype(np.uint8)

    # Random contrast
    contrast = random.uniform(0.8, 1.2)
    img = np.clip((img - 128) * contrast + 128, 0, 255).astype(np.uint8)

    # Random noise
    if random.random() < 0.3:
        noise = np.random.randint(-10, 10, img.shape, dtype=np.int16)
        img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    # Random blur (simulate camera motion)
    if random.random() < 0.2:
        kernel_size = random.choice([3, 5])
        img = cv2.GaussianBlur(img, (kernel_size, kernel_size), 0)

    return img

def save_yolo_annotation(bboxes, output_path):
    """Save bounding boxes in YOLO format"""
    with open(output_path, 'w') as f:
        for bbox in bboxes:
            # YOLO format: class_id x_center y_center width height
            f.write(f"{bbox['class_id']} {bbox['x_center']:.6f} {bbox['y_center']:.6f} "
                   f"{bbox['width']:.6f} {bbox['height']:.6f}\n")

def generate_dataset(num_train=500, num_valid=100, num_test=50):
    """Generate complete training dataset"""
    base_path = Path('datasets/retail_shelf')

    # Create directories
    for split in ['train', 'valid', 'test']:
        (base_path / split / 'images').mkdir(parents=True, exist_ok=True)
        (base_path / split / 'labels').mkdir(parents=True, exist_ok=True)

    # Initialize image cache
    print("🔄 Initializing product image cache...")
    image_cache = ProductImageCache()

    # Pre-download all product images
    print("📥 Pre-downloading product images...")
    for product in tqdm(PRODUCTS, desc="Products"):
        for url in product['urls']:
            image_cache.get_image(url, product['name'])

    # Generate training set
    print(f"\n📊 Generating {num_train} training images...")
    for i in tqdm(range(num_train), desc="Train"):
        img, bboxes = generate_shelf_image(image_cache)

        img_path = base_path / 'train' / 'images' / f'shelf_{i:04d}.jpg'
        label_path = base_path / 'train' / 'labels' / f'shelf_{i:04d}.txt'

        cv2.imwrite(str(img_path), img)
        save_yolo_annotation(bboxes, label_path)

    # Generate validation set
    print(f"\n✅ Generating {num_valid} validation images...")
    for i in tqdm(range(num_valid), desc="Valid"):
        img, bboxes = generate_shelf_image(image_cache)

        img_path = base_path / 'valid' / 'images' / f'shelf_{i:04d}.jpg'
        label_path = base_path / 'valid' / 'labels' / f'shelf_{i:04d}.txt'

        cv2.imwrite(str(img_path), img)
        save_yolo_annotation(bboxes, label_path)

    # Generate test set
    print(f"\n🧪 Generating {num_test} test images...")
    for i in tqdm(range(num_test), desc="Test"):
        img, bboxes = generate_shelf_image(image_cache)

        img_path = base_path / 'test' / 'images' / f'shelf_{i:04d}.jpg'
        label_path = base_path / 'test' / 'labels' / f'shelf_{i:04d}.txt'

        cv2.imwrite(str(img_path), img)
        save_yolo_annotation(bboxes, label_path)

    print("\n✅ Dataset generation complete!")
    print(f"   Train: {num_train} images")
    print(f"   Valid: {num_valid} images")
    print(f"   Test:  {num_test} images")
    print(f"\n📁 Dataset location: {base_path}")

def main():
    parser = argparse.ArgumentParser(description='Generate synthetic retail shelf training data')
    parser.add_argument('--train', type=int, default=500, help='Number of training images')
    parser.add_argument('--valid', type=int, default=100, help='Number of validation images')
    parser.add_argument('--test', type=int, default=50, help='Number of test images')

    args = parser.parse_args()

    print("=" * 70)
    print("🏪 Synthetic Retail Shelf Dataset Generator")
    print("=" * 70)
    print(f"\nGenerating dataset with:")
    print(f"  • {args.train} training images")
    print(f"  • {args.valid} validation images")
    print(f"  • {args.test} test images")
    print(f"  • {len(PRODUCTS)} product classes")
    print()

    generate_dataset(args.train, args.valid, args.test)

    print("\n" + "=" * 70)
    print("✅ Dataset ready for training!")
    print("=" * 70)
    print("\n📋 Next steps:")
    print("  1. Create data.yaml: cp datasets/retail_shelf/data.yaml.template datasets/retail_shelf/data.yaml")
    print("  2. Train model: python3 train_model.py --model yolov8n --epochs 100")
    print()

if __name__ == "__main__":
    main()

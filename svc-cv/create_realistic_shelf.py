#!/usr/bin/env python3
"""
Create a realistic retail shelf image with products and price tags
Uses actual objects that YOLO can detect (bottles, fruits, etc.)
"""
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import requests
from io import BytesIO

def download_image(url):
    """Download image from URL"""
    try:
        response = requests.get(url, timeout=10)
        img = Image.open(BytesIO(response.content))
        return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    except Exception as e:
        print(f"Failed to download {url}: {e}")
        return None

def create_price_tag(price, sku, width=120, height=60):
    """Create a price tag image"""
    tag = Image.new('RGB', (width, height), color='white')
    draw = ImageDraw.Draw(tag)

    # Draw border
    draw.rectangle([0, 0, width-1, height-1], outline='black', width=2)
    draw.rectangle([0, 0, width-1, height//2], fill='#FFD700', outline='black', width=1)

    try:
        # Try to use a nice font
        font_large = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 24)
        font_small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 10)
    except:
        font_large = ImageFont.load_default()
        font_small = ImageFont.load_default()

    # Draw price
    draw.text((width//2, height//4), f"${price}", fill='black',
              font=font_large, anchor='mm')

    # Draw SKU
    draw.text((width//2, height*3//4), sku, fill='black',
              font=font_small, anchor='mm')

    return cv2.cvtColor(np.array(tag), cv2.COLOR_RGB2BGR)

def create_realistic_shelf():
    """Create a realistic shelf image with detectable products"""

    # Create shelf background (wood texture)
    width, height = 1200, 800
    shelf = np.ones((height, width, 3), dtype=np.uint8) * 220

    # Add wood grain texture
    for i in range(0, width, 10):
        color_var = np.random.randint(-20, 20)
        shelf[:, i:i+10] = np.clip(shelf[:, i:i+10] + color_var, 0, 255)

    # Draw shelf planks
    shelf_y_positions = [150, 400, 650]
    for y in shelf_y_positions:
        cv2.rectangle(shelf, (0, y-15), (width, y+15), (139, 90, 43), -1)
        cv2.line(shelf, (0, y), (width, y), (100, 60, 20), 2)

    print("🎨 Creating realistic shelf with detectable products...")
    print("📥 Downloading product images from Unsplash...")

    # Product images - using Unsplash for realistic items
    products = [
        # Row 1: Bottles (YOLO class 39 - bottle)
        {
            'url': 'https://images.unsplash.com/photo-1603833797131-3c0a18fcb6b1?w=200&h=300',
            'position': (50, 50),
            'size': (100, 130),
            'sku': 'SKU_BV_001',
            'price': '2.50',
            'name': 'Water Bottle'
        },
        {
            'url': 'https://images.unsplash.com/photo-1625740515558-68a42d6e2e0a?w=200&h=300',
            'position': (180, 50),
            'size': (100, 130),
            'sku': 'SKU_BV_001',
            'price': '2.50',
            'name': 'Water Bottle'
        },
        {
            'url': 'https://images.unsplash.com/photo-1629380879551-37c882442838?w=200&h=300',
            'position': (310, 50),
            'size': (100, 130),
            'sku': 'SKU_BV_001',
            'price': '2.50',
            'name': 'Juice Bottle'
        },

        # Row 2: Fruits (YOLO classes 46-50: banana, apple, orange, broccoli, carrot)
        {
            'url': 'https://images.unsplash.com/photo-1571771894821-ce9b6c11b08e?w=200&h=200',
            'position': (50, 300),
            'size': (120, 90),
            'sku': 'SKU_SN_003',
            'price': '1.20',
            'name': 'Banana'
        },
        {
            'url': 'https://images.unsplash.com/photo-1560806887-1e4cd0b6cbd6?w=200&h=200',
            'position': (200, 300),
            'size': (100, 100),
            'sku': 'SKU_SN_004',
            'price': '1.50',
            'name': 'Apple'
        },
        {
            'url': 'https://images.unsplash.com/photo-1582979512210-99b6a53386f9?w=200&h=200',
            'position': (330, 300),
            'size': (100, 100),
            'sku': 'SKU_SN_006',
            'price': '1.80',
            'name': 'Orange'
        },

        # Row 3: More bottles and cups
        {
            'url': 'https://images.unsplash.com/photo-1541544181051-e46607bc22a4?w=200&h=300',
            'position': (50, 550),
            'size': (100, 130),
            'sku': 'SKU_BV_001',
            'price': '2.50',
            'name': 'Bottle'
        },
        {
            'url': 'https://images.unsplash.com/photo-1534349735944-5d3d7509e0ca?w=200&h=200',
            'position': (180, 560),
            'size': (90, 90),
            'sku': 'SKU_BV_003',
            'price': '3.50',
            'name': 'Cup'
        },
        {
            'url': 'https://images.unsplash.com/photo-1602143407151-7111542de6e8?w=200&h=200',
            'position': (300, 550),
            'size': (110, 120),
            'sku': 'SKU_DA_004',
            'price': '2.20',
            'name': 'Carrot'
        },
    ]

    # Download and place products with price tags
    for i, product in enumerate(products):
        print(f"  {i+1}/{len(products)}: Downloading {product['name']}...")

        img = download_image(product['url'])
        if img is None:
            # Create placeholder if download fails
            img = np.random.randint(100, 200, (200, 150, 3), dtype=np.uint8)

        # Resize product image
        img_resized = cv2.resize(img, product['size'])

        x, y = product['position']
        h, w = img_resized.shape[:2]

        # Ensure it fits
        if y + h > height:
            h = height - y
            img_resized = img_resized[:h, :]
        if x + w > width:
            w = width - x
            img_resized = img_resized[:, :w]

        # Place product on shelf
        try:
            shelf[y:y+h, x:x+w] = img_resized
        except Exception as e:
            print(f"    Warning: Could not place product: {e}")

        # Add price tag below product
        price_tag = create_price_tag(product['price'], product['sku'])
        tag_h, tag_w = price_tag.shape[:2]
        tag_y = y + h + 5
        tag_x = x + (w - tag_w) // 2

        if tag_y + tag_h < height and tag_x + tag_w < width:
            try:
                shelf[tag_y:tag_y+tag_h, tag_x:tag_x+tag_w] = price_tag
            except:
                pass

    print("✅ Shelf image created successfully!")
    return shelf

def main():
    print("=" * 60)
    print("🏪 Creating Realistic Retail Shelf Image")
    print("=" * 60)
    print()

    shelf = create_realistic_shelf()

    # Save image
    output_path = 'test-shelf-products.jpg'
    cv2.imwrite(output_path, shelf)

    print()
    print("=" * 60)
    print(f"✅ Saved to: {output_path}")
    print("=" * 60)
    print()
    print("📊 Products in image:")
    print("  - Bottles (YOLO class 39) → SKU_BV_001")
    print("  - Bananas (YOLO class 46) → SKU_SN_003")
    print("  - Apples (YOLO class 47) → SKU_SN_004")
    print("  - Oranges (YOLO class 49) → SKU_SN_006")
    print("  - Cups (YOLO class 41) → SKU_BV_003")
    print("  - Carrots (YOLO class 51) → SKU_DA_004")
    print()
    print("🧪 Test with:")
    print(f"  python3 test_interactive.py {output_path}")
    print()

if __name__ == "__main__":
    main()

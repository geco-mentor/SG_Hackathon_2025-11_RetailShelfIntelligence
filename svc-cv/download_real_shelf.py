#!/usr/bin/env python3
"""
Download a real retail shelf image for better testing
"""
import requests
import cv2
import numpy as np
from io import BytesIO
from PIL import Image

def download_and_save():
    # Real retail shelf images with clear products
    urls = [
        # Beverage shelf with bottles
        'https://images.unsplash.com/photo-1584308972272-9e4e7685e80f?w=1200',
        # Grocery store with fruits
        'https://images.unsplash.com/photo-1542838132-92c53300491e?w=1200',
        # Supermarket shelf
        'https://images.unsplash.com/photo-1578916171728-46686eac8d58?w=1200',
    ]

    for i, url in enumerate(urls):
        try:
            print(f"Downloading image {i+1}...")
            response = requests.get(url, timeout=10)
            img = Image.open(BytesIO(response.content))
            img_cv = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

            filename = f'real-retail-shelf-{i+1}.jpg'
            cv2.imwrite(filename, img_cv)
            print(f"✅ Saved: {filename}")
        except Exception as e:
            print(f"❌ Failed: {e}")

if __name__ == "__main__":
    download_and_save()
    print("\n🧪 Test with: python3 test_interactive.py real-retail-shelf-1.jpg")

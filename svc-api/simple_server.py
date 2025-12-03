#!/usr/bin/env python3
"""
Simple HTTP server for testing mobile app uploads
No dependencies required - uses only Python standard library
"""

from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import os
from datetime import datetime
from pathlib import Path
from email.parser import BytesParser
from email import policy
from io import BytesIO
from PIL import Image, ImageStat
import numpy as np

# Create upload directory
UPLOAD_DIR = Path("../data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

def analyze_image_quality(image_data):
    """Analyze image quality: brightness, blur, glare"""
    try:
        # Load image from bytes
        img = Image.open(BytesIO(image_data))

        # Convert to RGB if needed
        if img.mode != 'RGB':
            img = img.convert('RGB')

        # Calculate brightness (average luminance)
        stat = ImageStat.Stat(img)
        r, g, b = stat.mean
        # Calculate perceived brightness using standard formula
        brightness = (0.299 * r + 0.587 * g + 0.114 * b) / 255 * 100

        # Calculate variance for blur detection (higher variance = sharper)
        # Convert to grayscale for blur detection
        gray = img.convert('L')
        np_img = np.array(gray)
        variance = np_img.var()

        # Normalize blur score (0-100, higher is better)
        # Typical sharp images have variance > 1000, blurry < 100
        blur_score = min(100, (variance / 10))

        # Calculate glare (overexposure) - percentage of very bright pixels
        bright_threshold = 240
        bright_pixels = np.sum(np_img > bright_threshold)
        total_pixels = np_img.size
        glare_percentage = (bright_pixels / total_pixels) * 100

        # Determine status
        status = 'good'
        message = 'Frame complete — Ready to capture'
        color = '#4CAF50'

        if brightness < 30:
            status = 'poor'
            message = 'Too dark — Turn on torch'
            color = '#F44336'
        elif brightness < 40:
            status = 'fair'
            message = 'Low light — Consider using torch'
            color = '#FF9800'
        elif brightness > 85:
            status = 'poor'
            message = 'Too bright — Reduce lighting'
            color = '#F44336'
        elif blur_score < 40:
            status = 'poor'
            message = 'Hold steady — Image is blurry'
            color = '#F44336'
        elif glare_percentage > 30:
            status = 'poor'
            message = 'Glare detected — Adjust angle'
            color = '#F44336'
        elif blur_score < 60 or brightness < 50:
            status = 'fair'
            message = 'Almost there — Adjust slightly'
            color = '#FF9800'

        return {
            'brightness': round(brightness, 1),
            'blur': round(blur_score, 1),
            'glare': round(glare_percentage, 1),
            'status': status,
            'message': message,
            'color': color,
            'thresholds': {
                'brightness_min': 50,
                'brightness_max': 85,
                'blur_min': 60,
                'glare_max': 30
            }
        }
    except Exception as e:
        print(f"❌ Quality analysis error: {str(e)}")
        return {
            'brightness': 0,
            'blur': 0,
            'glare': 0,
            'status': 'error',
            'message': 'Error analyzing image',
            'color': '#F44336'
        }

class UploadHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        """Handle GET requests"""
        if self.path == '/health':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            response = {
                'status': 'healthy',
                'service': 'svc-api',
                'timestamp': datetime.utcnow().isoformat(),
                'version': '0.1.0'
            }
            self.wfile.write(json.dumps(response).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        """Handle POST requests"""
        if self.path == '/api/v1/images/check-quality':
            try:
                # Parse multipart form data
                content_type = self.headers.get('Content-Type', '')

                if not content_type.startswith('multipart/form-data'):
                    self.send_error(400, 'Expected multipart/form-data')
                    return

                # Extract boundary
                boundary = None
                for item in content_type.split(';'):
                    item = item.strip()
                    if item.startswith('boundary='):
                        boundary = item.split('=', 1)[1].strip('"')
                        break

                if not boundary:
                    self.send_error(400, 'No boundary found in Content-Type')
                    return

                # Read the entire body
                content_length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(content_length)

                # Parse multipart data
                parts = self._parse_multipart(body, boundary)

                # Get file
                if 'file' not in parts:
                    self.send_error(400, 'No file uploaded')
                    return

                file_data = parts['file']
                if not file_data:
                    self.send_error(400, 'No file data')
                    return

                # Analyze quality
                quality = analyze_image_quality(file_data)

                print(f"🔍 Quality check: Brightness={quality['brightness']}, Blur={quality['blur']}, Status={quality['status']}")

                # Send response
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()

                response = {
                    'success': True,
                    'quality': quality
                }

                self.wfile.write(json.dumps(response).encode())

            except Exception as e:
                print(f"❌ Quality check error: {str(e)}")
                import traceback
                traceback.print_exc()
                self.send_error(500, str(e))

        elif self.path == '/api/v1/images/upload':
            try:
                # Parse multipart form data
                content_type = self.headers.get('Content-Type', '')

                if not content_type.startswith('multipart/form-data'):
                    self.send_error(400, 'Expected multipart/form-data')
                    return

                # Extract boundary
                boundary = None
                for item in content_type.split(';'):
                    item = item.strip()
                    if item.startswith('boundary='):
                        boundary = item.split('=', 1)[1].strip('"')
                        break

                if not boundary:
                    self.send_error(400, 'No boundary found in Content-Type')
                    return

                # Read the entire body
                content_length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(content_length)

                # Parse multipart data
                parts = self._parse_multipart(body, boundary)

                # Get form fields
                store_id = parts.get('store_id', b'UNKNOWN').decode('utf-8') if isinstance(parts.get('store_id'), bytes) else 'UNKNOWN'
                aisle = parts.get('aisle', b'UNKNOWN').decode('utf-8') if isinstance(parts.get('aisle'), bytes) else 'UNKNOWN'
                timestamp = parts.get('timestamp', datetime.utcnow().isoformat().encode()).decode('utf-8') if isinstance(parts.get('timestamp'), bytes) else datetime.utcnow().isoformat()

                # Get file
                if 'file' not in parts:
                    self.send_error(400, 'No file uploaded')
                    return

                file_data = parts['file']
                if not file_data:
                    self.send_error(400, 'No file data')
                    return

                # Generate scan ID with clean format: YYYYMMDD_HHMMSS_STORE_AISLE
                now = datetime.utcnow()
                date_part = now.strftime('%Y%m%d')
                time_part = now.strftime('%H%M%S')
                scan_id = f"{date_part}_{time_part}_{store_id}_{aisle}"

                # Save file
                filename = f"{scan_id}.jpg"
                filepath = UPLOAD_DIR / filename

                with open(filepath, 'wb') as f:
                    f.write(file_data)

                print(f"✅ Image uploaded: {filename} | Store: {store_id} | Aisle: {aisle}")

                # Send response
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()

                response = {
                    'success': True,
                    'message': 'Upload successful',
                    'scan_id': scan_id,
                    'store_id': store_id,
                    'aisle': aisle,
                    'timestamp': timestamp,
                    'file_path': str(filepath)
                }

                self.wfile.write(json.dumps(response).encode())

            except Exception as e:
                print(f"❌ Upload error: {str(e)}")
                import traceback
                traceback.print_exc()
                self.send_error(500, str(e))
        else:
            self.send_response(404)
            self.end_headers()

    def _parse_multipart(self, body, boundary):
        """Parse multipart form data"""
        parts = {}
        boundary_bytes = f'--{boundary}'.encode()
        sections = body.split(boundary_bytes)

        print(f"🔍 DEBUG: Found {len(sections)} sections with boundary '{boundary}'")

        for i, section in enumerate(sections):
            if not section or section == b'--\r\n' or section == b'--':
                print(f"  Section {i}: Skipped (empty or terminator)")
                continue

            # Split headers and content
            if b'\r\n\r\n' in section:
                header_data, content = section.split(b'\r\n\r\n', 1)
                # Remove trailing \r\n
                content = content.rstrip(b'\r\n')

                # Parse Content-Disposition header
                header_str = header_data.decode('utf-8', errors='ignore')
                print(f"  Section {i} headers:\n{header_str[:200]}")

                name = None
                for line in header_str.split('\r\n'):
                    # Case-insensitive check for Content-Disposition
                    if line.lower().startswith('content-disposition:'):
                        # Extract name
                        for part in line.split(';'):
                            part = part.strip()
                            if part.startswith('name='):
                                name = part.split('=', 1)[1].strip('"')
                                break
                        break

                if name:
                    parts[name] = content
                    content_preview = content[:50] if len(content) > 50 else content
                    print(f"  ✅ Found field '{name}' with {len(content)} bytes: {content_preview}...")
                else:
                    print(f"  ⚠️ No name found in section {i}")
            else:
                print(f"  Section {i}: No header separator found")

        print(f"🔍 DEBUG: Parsed fields: {list(parts.keys())}")
        return parts

    def do_OPTIONS(self):
        """Handle OPTIONS requests (CORS preflight)"""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

def run_server(port=8000):
    """Run the HTTP server"""
    server_address = ('', port)
    httpd = HTTPServer(server_address, UploadHandler)

    print("=" * 50)
    print("Retail Shelf Intelligence - Simple API Server")
    print("=" * 50)
    print(f"✅ Server running on http://0.0.0.0:{port}")
    print(f"✅ Health check: http://localhost:{port}/health")
    print(f"✅ Upload endpoint: http://localhost:{port}/api/v1/images/upload")
    print(f"✅ Upload directory: {UPLOAD_DIR.absolute()}")
    print("\nPress Ctrl+C to stop")
    print("=" * 50)

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n\n🛑 Server stopped")
        httpd.shutdown()

if __name__ == '__main__':
    run_server(8000)

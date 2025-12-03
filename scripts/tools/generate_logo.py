#!/usr/bin/env python3
"""
Generate ReSI Logo - White 3D Cube on Transparent Background
"""
from PIL import Image, ImageDraw
import os

# Create a new image with transparent background
size = 512
img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

# Define colors
white = (255, 255, 255, 255)
line_width = 12

# Calculate center and cube size
center_x = size // 2
center_y = size // 2
cube_size = 180

# Define 3D cube coordinates (isometric view)
# Top point
top = (center_x, center_y - int(cube_size * 0.8))
# Middle points
middle_left = (center_x - int(cube_size * 0.7), center_y - int(cube_size * 0.4))
middle_right = (center_x + int(cube_size * 0.7), center_y - int(cube_size * 0.4))
center_point = (center_x, center_y - int(cube_size * 0.2))
# Bottom points
bottom_left = (center_x - int(cube_size * 0.7), center_y + int(cube_size * 0.2))
bottom_right = (center_x + int(cube_size * 0.7), center_y + int(cube_size * 0.2))
bottom = (center_x, center_y + int(cube_size * 0.4))

# Draw the 3D cube
# Top left face
draw.line([top, middle_left, center_point], fill=white, width=line_width, joint='curve')
# Top right face
draw.line([top, middle_right, center_point], fill=white, width=line_width, joint='curve')
# Left vertical face
draw.line([middle_left, bottom_left, bottom], fill=white, width=line_width, joint='curve')
# Right vertical face
draw.line([middle_right, bottom_right, bottom], fill=white, width=line_width, joint='curve')
# Center vertical edge
draw.line([center_point, bottom], fill=white, width=line_width)
# Top to center edge
draw.line([top, center_point], fill=white, width=line_width)
# Connect left bottom
draw.line([center_point, bottom_left], fill=white, width=line_width)
# Connect right bottom
draw.line([center_point, bottom_right], fill=white, width=line_width)

# Save the logo
output_path = '/Users/abinayavelusamy/Documents/AI Hackathon/RetailShelf/app-mobile/assets/resi-logo.png'
img.save(output_path, 'PNG')
print(f"Logo saved to: {output_path}")
print("Logo generation complete!")

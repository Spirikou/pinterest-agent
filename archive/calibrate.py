#!/usr/bin/env python3
"""
Interactive Calibration Tool for Pinterest Pin Publisher.
Opens the Pinterest pin-builder, takes a screenshot, and lets you manually
specify the coordinates for each UI element.
"""

import json
import logging
import sys
from pathlib import Path
from datetime import datetime

from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

UI_COORDS_FILE = "ui_coords.json"
PIN_BUILDER_URL = "https://www.pinterest.com/pin-builder/"

# Elements we need to calibrate
ELEMENTS = {
    "title": "Title input field (where you type the pin title)",
    "description": "Description input field (where you type the description)",
    "board": "Board dropdown button (where you select the board)",
    "publish": "Publish button",
}


def take_screenshot(output_folder: Path) -> Path:
    """Connect to Chrome and take a screenshot of pin-builder."""
    logger.info("\nConnecting to Chrome on port 9222...")
    
    playwright = sync_playwright().start()
    
    try:
        browser = playwright.chromium.connect_over_cdp("http://127.0.0.1:9222")
        contexts = browser.contexts
        
        if not contexts:
            raise Exception("No browser contexts found")
        
        context = contexts[0]
        page = context.new_page()
        
        # Navigate to pin-builder
        logger.info("Navigating to Pinterest pin-builder...")
        page.goto(PIN_BUILDER_URL)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(2000)
        
        # Take screenshot
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        screenshot_path = output_folder / f"calibration_{timestamp}.png"
        page.screenshot(path=str(screenshot_path))
        logger.info(f"Screenshot saved: {screenshot_path}")
        
        # Close the page we created (not the whole browser)
        page.close()
        browser.close()
        
    finally:
        playwright.stop()
    
    return screenshot_path


def get_coordinates_from_user(element_name: str, description: str) -> tuple[int, int]:
    """Ask user to enter coordinates for an element."""
    print(f"\n{element_name.upper()}: {description}")
    print("Enter the X,Y coordinates where you want to click.")
    print("(Look at the screenshot and find where the element is)")
    
    while True:
        try:
            coords_input = input(f"  {element_name} coordinates (x,y): ").strip()
            
            # Parse input - accept formats like "100,200" or "100 200"
            coords_input = coords_input.replace(" ", ",")
            parts = [p.strip() for p in coords_input.split(",") if p.strip()]
            
            if len(parts) != 2:
                print("  Please enter two numbers separated by comma (e.g., 450,300)")
                continue
            
            x = int(parts[0])
            y = int(parts[1])
            
            if x < 0 or y < 0:
                print("  Coordinates must be positive")
                continue
            
            return (x, y)
            
        except ValueError:
            print("  Invalid input. Please enter numbers (e.g., 450,300)")


def create_annotated_image(screenshot_path: Path, coords: dict, output_path: Path) -> None:
    """Create an annotated image showing the calibrated coordinates."""
    COLORS = {
        "title": "#00FF00",        # Green
        "description": "#0080FF",  # Blue
        "board": "#FFD700",        # Yellow
        "publish": "#FF0000",      # Red
    }
    
    image = Image.open(screenshot_path)
    draw = ImageDraw.Draw(image)
    
    try:
        font = ImageFont.truetype("arial.ttf", 18)
    except:
        font = ImageFont.load_default()
    
    for name, coord_data in coords.items():
        x, y = coord_data["x"], coord_data["y"]
        color = COLORS.get(name, "#FFFFFF")
        
        # Draw crosshair
        line_length = 40
        draw.line([(x - line_length, y), (x + line_length, y)], fill=color, width=3)
        draw.line([(x, y - line_length), (x, y + line_length)], fill=color, width=3)
        
        # Draw circle
        radius = 15
        draw.ellipse([(x - radius, y - radius), (x + radius, y + radius)], outline=color, width=4)
        
        # Draw label with background
        label = f"{name.upper()} ({x}, {y})"
        text_bbox = draw.textbbox((x + 20, y - 12), label, font=font)
        padding = 4
        draw.rectangle(
            [text_bbox[0] - padding, text_bbox[1] - padding, 
             text_bbox[2] + padding, text_bbox[3] + padding], 
            fill="black"
        )
        draw.text((x + 20, y - 12), label, fill=color, font=font)
    
    # Legend at top
    legend_x = 20
    legend_y = 20
    draw.rectangle([(10, 10), (350, 130)], fill="black", outline="white", width=2)
    draw.text((legend_x, legend_y), "CALIBRATED COORDINATES", fill="white", font=font)
    legend_y += 25
    
    for name, color in COLORS.items():
        if name in coords:
            coord_data = coords[name]
            draw.rectangle([(legend_x, legend_y), (legend_x + 20, legend_y + 16)], fill=color)
            draw.text((legend_x + 30, legend_y), f"{name}: ({coord_data['x']}, {coord_data['y']})", fill="white", font=font)
            legend_y += 22
    
    image.save(output_path)
    logger.info(f"Annotated image saved: {output_path}")


def run_calibration(output_folder: str) -> dict:
    """Run the interactive calibration process."""
    folder = Path(output_folder)
    folder.mkdir(exist_ok=True)
    
    print("=" * 60)
    print("PINTEREST PIN PUBLISHER - MANUAL CALIBRATION")
    print("=" * 60)
    print("\nThis tool will help you calibrate the click coordinates.")
    print("\nSteps:")
    print("  1. Take a screenshot of the Pinterest pin-builder")
    print("  2. Open the screenshot to see the layout")
    print("  3. Enter X,Y coordinates for each UI element")
    print("  4. Save coordinates for future use")
    print("=" * 60)
    
    # Step 1: Take screenshot
    input("\nPress Enter to take a screenshot of the pin-builder...")
    screenshot_path = take_screenshot(folder)
    
    # Step 2: Tell user to open the screenshot
    print("\n" + "=" * 60)
    print("SCREENSHOT TAKEN!")
    print("=" * 60)
    print(f"\nOpen this file to see the Pinterest layout:")
    print(f"  {screenshot_path}")
    print("\nTIP: Use any image viewer or Paint to see pixel coordinates.")
    print("     In Paint: hover over a point to see its X,Y in the status bar.")
    print("=" * 60)
    
    input("\nPress Enter when you're ready to enter coordinates...")
    
    # Step 3: Get coordinates for each element
    coords = {}
    print("\n" + "=" * 60)
    print("ENTER COORDINATES FOR EACH ELEMENT")
    print("=" * 60)
    
    for element_name, description in ELEMENTS.items():
        x, y = get_coordinates_from_user(element_name, description)
        coords[element_name] = {"x": x, "y": y}
        print(f"  ✓ {element_name}: ({x}, {y})")
    
    # Step 4: Save coordinates
    coords_file = folder / UI_COORDS_FILE
    with open(coords_file, "w") as f:
        json.dump(coords, f, indent=2)
    print(f"\nCoordinates saved to: {coords_file}")
    
    # Create annotated image
    annotated_path = folder / "calibration_result.png"
    create_annotated_image(screenshot_path, coords, annotated_path)
    
    # Summary
    print("\n" + "=" * 60)
    print("CALIBRATION COMPLETE!")
    print("=" * 60)
    print(f"\nFiles created:")
    print(f"  Screenshot:  {screenshot_path}")
    print(f"  Annotated:   {annotated_path}")
    print(f"  Coordinates: {coords_file}")
    print("\nYour calibrated coordinates:")
    for name, data in coords.items():
        print(f"  {name}: ({data['x']}, {data['y']})")
    print("\nYou can now run the publisher:")
    print(f'  python main_ocr.py -f "{folder}" -b "Board Name" --connect')
    print("=" * 60)
    
    return coords


def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Interactive calibration for Pinterest Pin Publisher",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
BEFORE RUNNING:
  1. Start Chrome with debugging:
     & "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --remote-debugging-port=9222
  
  2. Log into Pinterest in that Chrome window

EXAMPLE:
  python calibrate.py -f "C:\\Users\\alexa\\Downloads\\coloring_book_1"
        """
    )
    parser.add_argument(
        "--folder", "-f", 
        type=str, 
        required=True, 
        help="Folder where to save calibration files"
    )
    
    args = parser.parse_args()
    
    try:
        run_calibration(args.folder)
        return 0
    except KeyboardInterrupt:
        print("\nCancelled by user")
        return 130
    except Exception as e:
        logger.error(f"\nError: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())


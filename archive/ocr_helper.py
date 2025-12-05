"""
OCR Helper for Pinterest Pin Publisher.
Uses Tesseract to find UI elements by their text labels.
"""

import logging
from pathlib import Path
from dataclasses import dataclass
from typing import Optional
import pytesseract
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)

# Configure Tesseract path for Windows
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


@dataclass
class TextElement:
    """Represents a text element found by OCR."""
    text: str
    x: int
    y: int
    width: int
    height: int
    confidence: float
    
    @property
    def center_x(self) -> int:
        """Get center X coordinate."""
        return self.x + self.width // 2
    
    @property
    def center_y(self) -> int:
        """Get center Y coordinate."""
        return self.y + self.height // 2
    
    @property
    def below_center(self) -> tuple[int, int]:
        """Get point below the text (useful for clicking input fields)."""
        return (self.center_x, self.y + self.height + 20)


class OCRMapper:
    """Maps UI elements using OCR."""
    
    def __init__(self, screenshot_path: str):
        """
        Initialize with a screenshot.
        
        Args:
            screenshot_path: Path to the screenshot image
        """
        self.screenshot_path = screenshot_path
        self.elements: list[TextElement] = []
        self._scan()
    
    def _scan(self) -> None:
        """Scan the screenshot and extract all text elements."""
        logger.info(f"Scanning screenshot: {self.screenshot_path}")
        
        image = Image.open(self.screenshot_path)
        
        # Get detailed OCR data including bounding boxes
        data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
        
        n_boxes = len(data['text'])
        for i in range(n_boxes):
            text = data['text'][i].strip()
            conf = float(data['conf'][i])
            
            # Skip empty text or low confidence
            if not text or conf < 30:
                continue
            
            element = TextElement(
                text=text,
                x=data['left'][i],
                y=data['top'][i],
                width=data['width'][i],
                height=data['height'][i],
                confidence=conf,
            )
            self.elements.append(element)
        
        logger.info(f"Found {len(self.elements)} text elements")
    
    def find_text(self, search_text: str, case_sensitive: bool = False) -> Optional[TextElement]:
        """
        Find a text element by its content.
        
        Args:
            search_text: Text to search for (can be partial match)
            case_sensitive: Whether to match case
            
        Returns:
            TextElement if found, None otherwise
        """
        search = search_text if case_sensitive else search_text.lower()
        
        for element in self.elements:
            text = element.text if case_sensitive else element.text.lower()
            if search in text:
                logger.info(f"Found '{search_text}' at ({element.x}, {element.y})")
                return element
        
        logger.warning(f"Text not found: '{search_text}'")
        return None
    
    def find_text_exact(self, search_text: str) -> Optional[TextElement]:
        """Find text with exact match."""
        for element in self.elements:
            if element.text.lower() == search_text.lower():
                return element
        return None
    
    def find_phrase(self, words: list[str]) -> Optional[tuple[int, int]]:
        """
        Find a phrase by looking for consecutive words and returning their combined center.
        
        Args:
            words: List of words that should appear together (e.g., ["Tell", "everyone"])
            
        Returns:
            (x, y) center coordinates if found, None otherwise
        """
        # Find all elements that match any of the words
        matches = []
        for word in words:
            elem = self.find_text(word)
            if elem:
                matches.append(elem)
        
        if not matches:
            return None
        
        # Calculate center of all matches
        min_x = min(e.x for e in matches)
        min_y = min(e.y for e in matches)
        max_x = max(e.x + e.width for e in matches)
        max_y = max(e.y + e.height for e in matches)
        
        center_x = (min_x + max_x) // 2
        center_y = (min_y + max_y) // 2
        
        return (center_x, center_y)
    
    def get_all_text(self) -> list[str]:
        """Get all recognized text."""
        return [e.text for e in self.elements]
    
    def print_all_elements(self) -> None:
        """Print all found elements for debugging."""
        print("\n=== OCR Elements Found ===")
        for i, e in enumerate(self.elements):
            print(f"{i:3d}. '{e.text}' at ({e.x}, {e.y}) conf={e.confidence:.0f}")
        print("=" * 30)


class PinterestUIMapper:
    """Maps Pinterest-specific UI elements."""
    
    # Text labels we expect to find on Pinterest pin-builder
    # Using actual placeholder text from the input fields
    LABELS = {
        "title": ["Add", "your", "title"],
        "description": ["Tell", "everyone", "what", "your", "Pin", "is", "about"],
        "link": ["Add", "destination", "link"],
        "board": ["Select"],
        "publish": ["Publish"],
        "add_pin": ["+"],
        "select_all": ["Select", "all"],
    }
    
    def __init__(self, screenshot_path: str):
        """Initialize with a screenshot."""
        self.mapper = OCRMapper(screenshot_path)
        self.ui_elements: dict[str, tuple[int, int]] = {}
        self._map_elements()
    
    def _map_elements(self) -> None:
        """Map all Pinterest UI elements."""
        logger.info("Mapping Pinterest UI elements...")
        
        for name, words in self.LABELS.items():
            coords = self.mapper.find_phrase(words)
            if coords:
                self.ui_elements[name] = coords
                logger.info(f"Mapped '{name}' to {coords}")
            else:
                logger.warning(f"Could not find '{name}' element")
    
    def get_element_coords(self, element_name: str) -> Optional[tuple[int, int]]:
        """Get coordinates for a named element."""
        return self.ui_elements.get(element_name)
    
    def get_input_field_coords(self, element_name: str, offset_below: int = 30) -> Optional[tuple[int, int]]:
        """
        Get coordinates for clicking in an input field below a label.
        
        Args:
            element_name: Name of the label (e.g., "title", "description")
            offset_below: How many pixels below the label to click
            
        Returns:
            (x, y) coordinates for the input field
        """
        coords = self.ui_elements.get(element_name)
        if coords:
            return (coords[0], coords[1] + offset_below)
        return None
    
    def print_mapping(self) -> None:
        """Print the UI mapping for debugging."""
        print("\n=== Pinterest UI Mapping ===")
        for name, coords in self.ui_elements.items():
            print(f"  {name}: {coords}")
        print("=" * 30)
    
    def debug_print_all_text(self) -> None:
        """Print all OCR text for debugging."""
        self.mapper.print_all_elements()


def annotate_calibration_image(
    screenshot_path: str, 
    ui_elements: dict[str, tuple[int, int]], 
    output_path: str
) -> None:
    """
    Create an annotated image showing detected UI elements.
    
    Args:
        screenshot_path: Path to original screenshot
        ui_elements: Dict of element names to (x, y) coordinates
        output_path: Path to save annotated image
    """
    # Color scheme for different elements
    COLORS = {
        "title": "#00FF00",        # Green
        "description": "#0080FF",  # Blue
        "publish": "#FF0000",      # Red
        "board": "#FFD700",        # Yellow/Gold
        "link": "#FF69B4",         # Pink
        "add_pin": "#00FFFF",      # Cyan
        "select_all": "#FF8C00",   # Orange
    }
    
    # Open image
    image = Image.open(screenshot_path)
    draw = ImageDraw.Draw(image)
    
    # Try to use a larger font
    try:
        font = ImageFont.truetype("arial.ttf", 16)
    except:
        font = ImageFont.load_default()
    
    # Draw markers for each element
    for name, coords in ui_elements.items():
        x, y = coords
        color = COLORS.get(name, "#FFFFFF")
        
        # Draw crosshair
        line_length = 30
        draw.line([(x - line_length, y), (x + line_length, y)], fill=color, width=2)
        draw.line([(x, y - line_length), (x, y + line_length)], fill=color, width=2)
        
        # Draw circle at center
        radius = 10
        draw.ellipse(
            [(x - radius, y - radius), (x + radius, y + radius)], 
            outline=color, 
            width=3
        )
        
        # Draw label
        label = f"{name} ({x}, {y})"
        # Add background for text
        text_bbox = draw.textbbox((x + 15, y - 10), label, font=font)
        draw.rectangle(text_bbox, fill="black")
        draw.text((x + 15, y - 10), label, fill=color, font=font)
    
    # Add legend at bottom
    legend_y = image.height - 120
    draw.rectangle([(10, legend_y - 10), (400, image.height - 10)], fill="black", outline="white")
    
    draw.text((20, legend_y), "CALIBRATION LEGEND:", fill="white", font=font)
    legend_y += 20
    
    for name, color in COLORS.items():
        if name in ui_elements:
            coords = ui_elements[name]
            draw.rectangle([(20, legend_y), (35, legend_y + 12)], fill=color)
            draw.text((45, legend_y), f"{name}: ({coords[0]}, {coords[1]})", fill="white", font=font)
            legend_y += 16
    
    # Save
    image.save(output_path)
    logger.info(f"Saved annotated calibration image: {output_path}")


def scan_pinterest_ui(screenshot_path: str) -> PinterestUIMapper:
    """
    Convenience function to scan a Pinterest screenshot.
    
    Args:
        screenshot_path: Path to screenshot
        
    Returns:
        PinterestUIMapper with mapped elements
    """
    return PinterestUIMapper(screenshot_path)


# Test function
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python ocr_helper.py <screenshot_path>")
        sys.exit(1)
    
    logging.basicConfig(level=logging.INFO)
    
    mapper = scan_pinterest_ui(sys.argv[1])
    mapper.debug_print_all_text()
    mapper.print_mapping()
    
    # Create annotated image
    output_path = sys.argv[1].replace(".png", "_annotated.png")
    annotate_calibration_image(sys.argv[1], mapper.ui_elements, output_path)
    print(f"Annotated image saved: {output_path}")

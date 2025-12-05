"""
Pinterest Pin Publisher v2 - Robust one-pin-at-a-time approach with screenshot debugging.
"""

import logging
import re
from pathlib import Path
from typing import Optional
from datetime import datetime

from playwright.sync_api import (
    sync_playwright,
    BrowserContext,
    Page,
    expect,
    TimeoutError as PlaywrightTimeout,
)

from config import (
    CHROME_USER_DATA_DIR,
    CHROME_PROFILE,
    SUPPORTED_EXTENSIONS,
    DELAY_BETWEEN_PINS,
    PAGE_LOAD_TIMEOUT,
    IMAGE_UPLOAD_TIMEOUT,
    PUBLISH_TIMEOUT,
)
from models import BookConfig, PinContent, PublishResult, ImageInfo
from content_generator import generate_pin_content
from state_manager import StateManager

logger = logging.getLogger(__name__)


def find_json_file(folder: Path) -> Optional[Path]:
    """Find the JSON config file in the folder."""
    json_files = list(folder.glob("*.json"))
    json_files = [f for f in json_files if f.name != "published_pins.json"]
    
    if not json_files:
        return None
    if len(json_files) == 1:
        return json_files[0]
    
    for f in json_files:
        if "coloring_book" in f.name.lower():
            return f
    
    return json_files[0]


class PinterestPublisher:
    """Publishes pins to Pinterest using browser automation - one pin at a time."""
    
    def __init__(
        self,
        folder_path: str,
        board_name: str,
        headless: bool = False,
        dry_run: bool = False,
        connect_existing: bool = False,
        debug_screenshots: bool = True,
    ):
        self.folder = Path(folder_path)
        self.board_name = board_name
        self.headless = headless
        self.dry_run = dry_run
        self.connect_existing = connect_existing
        self.debug_screenshots = debug_screenshots
        
        # Create screenshots folder
        self.screenshots_folder = self.folder / "debug_screenshots"
        if debug_screenshots:
            self.screenshots_folder.mkdir(exist_ok=True)
        
        # Find and load JSON config
        json_file = find_json_file(self.folder)
        if not json_file:
            raise FileNotFoundError(f"No JSON config file found in {folder_path}")
        
        logger.info(f"Loading config from: {json_file.name}")
        self.config = BookConfig.from_json_file(str(json_file), board_name)
        
        self.state_manager = StateManager(folder_path)
        
        self.playwright = None
        self.browser: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.cdp_browser = None
        self.screenshot_counter = 0
    
    def __enter__(self):
        if not self.dry_run:
            self._launch_browser()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if not self.dry_run:
            self._close_browser()
    
    def _take_screenshot(self, name: str) -> str:
        """Take a debug screenshot and save it."""
        if not self.debug_screenshots or not self.page:
            return ""
        
        self.screenshot_counter += 1
        timestamp = datetime.now().strftime("%H%M%S")
        filename = f"{self.screenshot_counter:03d}_{timestamp}_{name}.png"
        filepath = self.screenshots_folder / filename
        
        try:
            self.page.screenshot(path=str(filepath))
            logger.info(f"Screenshot saved: {filename}")
            return str(filepath)
        except Exception as e:
            logger.warning(f"Failed to take screenshot: {e}")
            return ""
    
    def _launch_browser(self) -> None:
        """Launch or connect to Chrome browser."""
        self.playwright = sync_playwright().start()
        
        if self.connect_existing:
            logger.info("Connecting to existing Chrome on port 9222...")
            try:
                self.cdp_browser = self.playwright.chromium.connect_over_cdp("http://127.0.0.1:9222")
                contexts = self.cdp_browser.contexts
                if contexts:
                    self.browser = contexts[0]
                self.page = self.browser.new_page()
                logger.info("Connected to existing Chrome successfully!")
                return
            except Exception as e:
                logger.error(f"Failed to connect: {e}")
                raise
        
        # Launch new browser
        logger.info("Launching Chrome with user profile...")
        self.browser = self.playwright.chromium.launch_persistent_context(
            user_data_dir=CHROME_USER_DATA_DIR,
            channel="chrome",
            headless=self.headless,
            args=[f"--profile-directory={CHROME_PROFILE}"],
            viewport={"width": 1400, "height": 900},
        )
        self.page = self.browser.pages[0] if self.browser.pages else self.browser.new_page()
        logger.info("Browser launched")
    
    def _close_browser(self) -> None:
        """Close browser and cleanup."""
        if self.page and self.connect_existing:
            try:
                self.page.close()
            except:
                pass
        
        if self.cdp_browser:
            self.cdp_browser.close()
        elif self.browser and not self.connect_existing:
            self.browser.close()
        
        if self.playwright:
            self.playwright.stop()
        logger.info("Browser closed")
    
    def get_images(self) -> list[ImageInfo]:
        """Get list of images in the folder."""
        seen_paths = set()
        images = []
        
        for ext in SUPPORTED_EXTENSIONS:
            for pattern in [f"*{ext}", f"*{ext.upper()}"]:
                for path in self.folder.glob(pattern):
                    path_lower = str(path).lower()
                    if path_lower not in seen_paths:
                        seen_paths.add(path_lower)
                        images.append(ImageInfo.from_path(str(path)))
        
        images.sort(key=lambda x: x.filename.lower())
        return images
    
    def publish_all(self) -> dict:
        """Publish all unpublished images - one at a time."""
        all_images = self.get_images()
        logger.info(f"Found {len(all_images)} images in folder")
        
        unpublished = [
            img for img in all_images 
            if not self.state_manager.is_published(img.filename)
        ]
        logger.info(f"{len(unpublished)} images to publish")
        
        if not unpublished:
            logger.info("No new images to publish!")
            return self.state_manager.get_summary()
        
        results = {"successful": 0, "failed": 0}
        
        for i, image_info in enumerate(unpublished):
            logger.info(f"\n{'='*60}")
            logger.info(f"PIN {i+1}/{len(unpublished)}: {image_info.filename}")
            logger.info(f"{'='*60}")
            
            if self.dry_run:
                content = generate_pin_content(image_info.keywords, self.config)
                logger.info(f"[DRY RUN] Title: {content.title}")
                logger.info(f"[DRY RUN] Description: {self.config.description[:100]}...")
                results["successful"] += 1
                continue
            
            try:
                success = self._publish_single_pin(image_info)
                if success:
                    results["successful"] += 1
                else:
                    results["failed"] += 1
            except Exception as e:
                logger.error(f"Error: {e}")
                self._take_screenshot("error")
                self.state_manager.record_failure(image_info.filename, str(e))
                results["failed"] += 1
            
            # Delay between pins
            if i < len(unpublished) - 1:
                logger.info(f"Waiting {DELAY_BETWEEN_PINS} seconds...")
                self.page.wait_for_timeout(DELAY_BETWEEN_PINS * 1000)
        
        total = self.state_manager.get_summary()
        logger.info(f"\n{'='*60}")
        logger.info(f"DONE: {results['successful']} success, {results['failed']} failed")
        logger.info(f"{'='*60}")
        
        return total
    
    def _publish_single_pin(self, image_info: ImageInfo) -> bool:
        """Publish a single pin with explicit steps and waits."""
        
        # Generate title using LLM
        content = generate_pin_content(image_info.keywords, self.config)
        logger.info(f"Title: {content.title}")
        
        # Step 1: Navigate to pin builder
        logger.info("Step 1: Navigate to pin-builder")
        self.page.goto("https://www.pinterest.com/pin-builder/")
        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_timeout(2000)
        self._take_screenshot("01_pin_builder_loaded")
        
        # Step 2: Upload image
        logger.info("Step 2: Upload image")
        try:
            file_input = self.page.locator('input[type="file"]').first
            file_input.set_input_files(image_info.path)
            self.page.wait_for_timeout(3000)  # Wait for upload
            self._take_screenshot("02_image_uploaded")
        except Exception as e:
            logger.error(f"Failed to upload image: {e}")
            self._take_screenshot("02_upload_error")
            raise
        
        # Step 3: Fill title
        logger.info("Step 3: Fill title")
        self._fill_field_by_placeholder("Add a title", content.title[:100])
        self._take_screenshot("03_title_filled")
        
        # Step 4: Fill description
        logger.info("Step 4: Fill description")
        self._fill_field_by_placeholder("Tell everyone what your Pin is about", self.config.description[:500])
        self._take_screenshot("04_description_filled")
        
        # Step 5: Select board
        logger.info("Step 5: Select board")
        self._select_board_robust()
        self._take_screenshot("05_board_selected")
        
        # Step 6: Click publish
        logger.info("Step 6: Publish")
        self._click_publish_robust()
        self._take_screenshot("06_published")
        
        # Step 7: Handle success popup
        logger.info("Step 7: Close popup")
        self._close_success_popup()
        self._take_screenshot("07_popup_closed")
        
        # Record success
        self.state_manager.record_success(image_info.filename, content.title)
        logger.info(f"SUCCESS: {image_info.filename}")
        
        return True
    
    def _fill_field_by_placeholder(self, placeholder_text: str, value: str) -> bool:
        """Find a field by its placeholder text and fill it."""
        logger.info(f"Looking for field with placeholder: '{placeholder_text}'")
        
        # Try multiple selector strategies
        selectors = [
            f'textarea[placeholder*="{placeholder_text}" i]',
            f'input[placeholder*="{placeholder_text}" i]',
            f'div[data-placeholder*="{placeholder_text}" i]',
            f'[aria-label*="{placeholder_text}" i]',
        ]
        
        for selector in selectors:
            try:
                field = self.page.locator(selector).first
                if field.is_visible(timeout=2000):
                    field.click()
                    self.page.wait_for_timeout(300)
                    field.fill(value)
                    self.page.wait_for_timeout(300)
                    logger.info(f"Field filled using selector: {selector}")
                    return True
            except Exception as e:
                logger.debug(f"Selector failed: {selector} - {e}")
                continue
        
        # Fallback: Try to find by getting all textareas and checking their placeholders
        try:
            textareas = self.page.locator('textarea').all()
            for i, ta in enumerate(textareas):
                try:
                    ph = ta.get_attribute('placeholder') or ""
                    if placeholder_text.lower() in ph.lower():
                        ta.click()
                        self.page.wait_for_timeout(300)
                        ta.fill(value)
                        logger.info(f"Field filled via textarea scan (index {i})")
                        return True
                except:
                    continue
        except:
            pass
        
        logger.warning(f"Could not find field with placeholder: {placeholder_text}")
        return False
    
    def _select_board_robust(self) -> bool:
        """Select the board with multiple strategies."""
        board_name = self.config.board_name
        logger.info(f"Selecting board: {board_name}")
        
        # Try to find and click board dropdown
        dropdown_selectors = [
            '[data-test-id="board-dropdown-select-button"]',
            'button:has-text("Select")',
            'button:has-text("Choose board")',
            'div[data-test-id="board-dropdown"]',
            # Look for dropdown with "board" in aria-label
            '[aria-label*="board" i]',
            'button[aria-haspopup="listbox"]',
        ]
        
        dropdown_clicked = False
        for selector in dropdown_selectors:
            try:
                btn = self.page.locator(selector).first
                if btn.is_visible(timeout=2000):
                    btn.click()
                    self.page.wait_for_timeout(1000)
                    dropdown_clicked = True
                    logger.info(f"Dropdown opened with: {selector}")
                    break
            except:
                continue
        
        if not dropdown_clicked:
            logger.warning("Could not find board dropdown")
            self._take_screenshot("board_dropdown_not_found")
            return False
        
        self._take_screenshot("board_dropdown_opened")
        
        # Try to search for the board
        try:
            search = self.page.locator('input[placeholder*="Search" i]').first
            if search.is_visible(timeout=1000):
                search.fill(board_name)
                self.page.wait_for_timeout(1000)
        except:
            pass
        
        # Click on the board
        try:
            board_option = self.page.locator(f'text="{board_name}"').first
            board_option.click()
            self.page.wait_for_timeout(500)
            logger.info(f"Board '{board_name}' selected")
            return True
        except:
            logger.warning(f"Board '{board_name}' not found in dropdown")
            self._take_screenshot("board_not_found")
            return False
    
    def _click_publish_robust(self) -> bool:
        """Click publish button with multiple strategies."""
        publish_selectors = [
            '[data-test-id="board-dropdown-save-button"]',
            'button:has-text("Publish")',
            'button:has-text("Save")',
            '[data-test-id="create-pin-button"]',
            'button[type="submit"]:has-text("Publish")',
        ]
        
        for selector in publish_selectors:
            try:
                btn = self.page.locator(selector).first
                if btn.is_visible(timeout=2000):
                    btn.click()
                    logger.info(f"Clicked publish with: {selector}")
                    self.page.wait_for_timeout(3000)
                    return True
            except:
                continue
        
        logger.warning("Could not find publish button")
        self._take_screenshot("publish_button_not_found")
        return False
    
    def _close_success_popup(self) -> None:
        """Close any success popup that appears after publishing."""
        self.page.wait_for_timeout(2000)
        
        # Try various close methods
        close_methods = [
            # Click X button
            ('button[aria-label*="close" i]', 'click'),
            ('[data-test-id="closeButton"]', 'click'),
            ('button:has-text("✕")', 'click'),
            ('button:has-text("×")', 'click'),
            # Press Escape
            (None, 'escape'),
            # Click outside
            (None, 'click_outside'),
        ]
        
        for selector, method in close_methods:
            try:
                if method == 'escape':
                    self.page.keyboard.press("Escape")
                    self.page.wait_for_timeout(500)
                    logger.info("Closed popup with Escape")
                    return
                elif method == 'click_outside':
                    self.page.mouse.click(50, 50)
                    self.page.wait_for_timeout(500)
                    logger.info("Closed popup by clicking outside")
                    return
                else:
                    btn = self.page.locator(selector).first
                    if btn.is_visible(timeout=500):
                        btn.click()
                        self.page.wait_for_timeout(500)
                        logger.info(f"Closed popup with: {selector}")
                        return
            except:
                continue
        
        # If nothing worked, just navigate to pin-builder
        logger.info("Navigating to pin-builder to reset state")
        self.page.goto("https://www.pinterest.com/pin-builder/")
        self.page.wait_for_timeout(1000)


def publish_pins(
    folder_path: str,
    board_name: str,
    headless: bool = False,
    dry_run: bool = False,
    connect_existing: bool = False,
) -> dict:
    """Main entry point to publish pins."""
    logger.info(f"Publishing pins from: {folder_path}")
    logger.info(f"Board: {board_name}")
    logger.info(f"Connect existing: {connect_existing}, Dry run: {dry_run}")
    
    with PinterestPublisher(
        folder_path, board_name, headless, dry_run, connect_existing
    ) as publisher:
        return publisher.publish_all()


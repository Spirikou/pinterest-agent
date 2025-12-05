"""
Pinterest Pin Publisher using Playwright for browser automation.
"""

import logging
import re
from pathlib import Path
from typing import Optional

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
    # Exclude the state file
    json_files = [f for f in json_files if f.name != "published_pins.json"]
    
    if not json_files:
        return None
    if len(json_files) == 1:
        return json_files[0]
    
    # If multiple, prefer ones with 'coloring_book' in name
    for f in json_files:
        if "coloring_book" in f.name.lower():
            return f
    
    # Otherwise return the first one
    return json_files[0]


class PinterestPublisher:
    """Publishes pins to Pinterest using browser automation."""
    
    def __init__(
        self,
        folder_path: str,
        board_name: str,
        headless: bool = True,
        dry_run: bool = False,
        connect_existing: bool = False,
    ):
        """
        Initialize Pinterest publisher.
        
        Args:
            folder_path: Path to folder containing JSON config and images
            board_name: Name of the Pinterest board to publish to
            headless: Run browser in headless mode (no visible window)
            dry_run: Generate content but don't actually publish
            connect_existing: Connect to already-running Chrome (port 9222)
        """
        self.folder = Path(folder_path)
        self.board_name = board_name
        self.headless = headless
        self.dry_run = dry_run
        self.connect_existing = connect_existing
        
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
        self.temp_profile_dir: Optional[str] = None  # For profile copy fallback
        self.cdp_browser = None  # For connect_existing mode
    
    def __enter__(self):
        """Context manager entry - launch browser."""
        if not self.dry_run:
            self._launch_browser()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - close browser."""
        if not self.dry_run:
            self._close_browser()
    
    def _launch_browser(self) -> None:
        """Launch or connect to Chrome browser."""
        import shutil
        import tempfile
        
        self.playwright = sync_playwright().start()
        
        # MODE 1: Connect to existing Chrome (recommended)
        if self.connect_existing:
            logger.info("Connecting to existing Chrome on port 9222...")
            logger.info("Make sure Chrome is running with: --remote-debugging-port=9222")
            
            try:
                self.cdp_browser = self.playwright.chromium.connect_over_cdp("http://localhost:9222")
                
                # Get the default context (your logged-in session)
                contexts = self.cdp_browser.contexts
                if contexts:
                    self.browser = contexts[0]
                else:
                    self.browser = self.cdp_browser.contexts[0]
                
                # Create a new page for our automation
                self.page = self.browser.new_page()
                logger.info("Connected to existing Chrome successfully!")
                return
                
            except Exception as e:
                logger.error(f"Failed to connect to existing Chrome: {e}")
                logger.error("")
                logger.error("To use --connect mode, start Chrome with:")
                logger.error('  & "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --remote-debugging-port=9222')
                logger.error("")
                raise
        
        # MODE 2: Launch new Chrome with profile
        logger.info("Launching Chrome with user profile...")
        logger.info(f"User data dir: {CHROME_USER_DATA_DIR}")
        logger.info(f"Profile: {CHROME_PROFILE}")
        
        # First, try to launch with the original profile
        try:
            self.browser = self.playwright.chromium.launch_persistent_context(
                user_data_dir=CHROME_USER_DATA_DIR,
                channel="chrome",
                headless=self.headless,
                args=[f"--profile-directory={CHROME_PROFILE}"],
                viewport={"width": 1280, "height": 900},
                timeout=30000,
            )
        except Exception as e:
            error_msg = str(e)
            if "Target page, context or browser has been closed" in error_msg or "exitCode=21" in error_msg:
                logger.warning("Direct profile access failed. Trying with copied profile...")
                
                # Copy the profile to a temp location
                original_profile = Path(CHROME_USER_DATA_DIR) / CHROME_PROFILE
                self.temp_profile_dir = tempfile.mkdtemp(prefix="pinterest_chrome_")
                temp_profile = Path(self.temp_profile_dir) / CHROME_PROFILE
                
                logger.info(f"Copying profile to: {self.temp_profile_dir}")
                
                # Copy essential files (cookies, local storage for login)
                temp_profile.mkdir(parents=True, exist_ok=True)
                essential_files = [
                    "Cookies", "Cookies-journal",
                    "Login Data", "Login Data-journal", 
                    "Web Data", "Web Data-journal",
                    "Preferences", "Secure Preferences",
                ]
                essential_dirs = ["Local Storage", "Session Storage", "IndexedDB"]
                
                for filename in essential_files:
                    src = original_profile / filename
                    if src.exists():
                        shutil.copy2(src, temp_profile / filename)
                
                for dirname in essential_dirs:
                    src = original_profile / dirname
                    if src.exists():
                        shutil.copytree(src, temp_profile / dirname, dirs_exist_ok=True)
                
                # Try again with copied profile
                self.browser = self.playwright.chromium.launch_persistent_context(
                    user_data_dir=self.temp_profile_dir,
                    channel="chrome",
                    headless=self.headless,
                    args=[f"--profile-directory={CHROME_PROFILE}"],
                    viewport={"width": 1280, "height": 900},
                    timeout=30000,
                )
            else:
                raise
        
        # Use existing page or create new one
        if self.browser.pages:
            self.page = self.browser.pages[0]
        else:
            self.page = self.browser.new_page()
        
        logger.info("Browser launched successfully")
    
    def _close_browser(self) -> None:
        """Close browser and cleanup."""
        import shutil
        
        # Close page if we created it
        if self.page and self.connect_existing:
            try:
                self.page.close()
            except:
                pass
        
        # For CDP connection, don't close the browser (user's session)
        if self.cdp_browser:
            self.cdp_browser.close()
        elif self.browser and not self.connect_existing:
            self.browser.close()
        
        if self.playwright:
            self.playwright.stop()
        
        # Clean up temp profile directory if created
        if self.temp_profile_dir and Path(self.temp_profile_dir).exists():
            try:
                shutil.rmtree(self.temp_profile_dir)
                logger.debug(f"Cleaned up temp profile: {self.temp_profile_dir}")
            except Exception as e:
                logger.warning(f"Could not clean up temp profile: {e}")
        
        logger.info("Browser closed")
    
    def get_images(self) -> list[ImageInfo]:
        """
        Get list of images in the folder.
        
        Returns:
            List of ImageInfo objects for supported images
        """
        seen_paths = set()
        images = []
        
        for ext in SUPPORTED_EXTENSIONS:
            # Check both lowercase and uppercase (for cross-platform compatibility)
            for pattern in [f"*{ext}", f"*{ext.upper()}"]:
                for path in self.folder.glob(pattern):
                    # Deduplicate (Windows glob is case-insensitive)
                    path_lower = str(path).lower()
                    if path_lower not in seen_paths:
                        seen_paths.add(path_lower)
                        images.append(ImageInfo.from_path(str(path)))
        
        # Sort by filename for consistent ordering
        images.sort(key=lambda x: x.filename.lower())
        return images
    
    def publish_all(self) -> dict:
        """
        Publish all unpublished images in the folder.
        Creates all pins first, then publishes them all at once.
        
        Returns:
            Summary dict with success/failure counts
        """
        all_images = self.get_images()
        logger.info(f"Found {len(all_images)} images in folder")
        logger.info(f"Book: {self.config.title}")
        logger.info(f"Board: {self.config.board_name}")
        
        # Filter to unpublished only
        unpublished = [
            img for img in all_images 
            if not self.state_manager.is_published(img.filename)
        ]
        logger.info(f"{len(unpublished)} images to publish (skipping {len(all_images) - len(unpublished)} already published)")
        
        if not unpublished:
            logger.info("No new images to publish!")
            return self.state_manager.get_summary()
        
        if self.dry_run:
            # Dry run: just show what would be published
            return self._dry_run_all(unpublished)
        
        # Batch mode: create all pins first, then publish all at once
        return self._batch_publish_all(unpublished)
    
    def _dry_run_all(self, images: list[ImageInfo]) -> dict:
        """Dry run - show what would be published without actually publishing."""
        results = {"successful": 0, "failed": 0}
        
        for i, image_info in enumerate(images):
            logger.info(f"\n{'='*50}")
            logger.info(f"[DRY RUN] {i+1}/{len(images)}: {image_info.filename}")
            logger.info(f"{'='*50}")
            
            # Generate title using LLM
            content = generate_pin_content(image_info.keywords, self.config)
            logger.info(f"Generated title: {content.title}")
            logger.info(f"Description (from JSON): {self.config.description[:100]}...")
            logger.info(f"Generated tags: {content.tags}")
            results["successful"] += 1
        
        return {"total": len(images), "successful": results["successful"], "failed": 0}
    
    def _batch_publish_all(self, images: list[ImageInfo]) -> dict:
        """
        Batch publish: Create all pins first, then publish all at once.
        """
        results = {"successful": 0, "failed": 0}
        created_pins = []
        
        # Step 1: Navigate to pin builder
        self._navigate_to_pin_builder()
        
        # Step 2: Create all pins (without publishing)
        for i, image_info in enumerate(images):
            logger.info(f"\n{'='*50}")
            logger.info(f"Creating pin {i+1}/{len(images)}: {image_info.filename}")
            logger.info(f"{'='*50}")
            
            try:
                # Add new pin slot (except for first one)
                if i > 0:
                    self._click_add_pin_button()
                
                # Generate title using LLM (but use JSON description)
                content = generate_pin_content(image_info.keywords, self.config)
                
                # Upload image
                self._upload_image(image_info.path)
                
                # Fill title (LLM generated)
                self._fill_title(content.title)
                
                # Fill description (from JSON, NOT LLM)
                self._fill_description(self.config.description)
                
                # Add alt text
                self._fill_alt_text(content.alt_text)
                
                created_pins.append((image_info, content.title))
                logger.info(f"Pin created: {image_info.filename}")
                
            except Exception as e:
                logger.error(f"Failed to create pin for {image_info.filename}: {e}")
                results["failed"] += 1
        
        if not created_pins:
            logger.error("No pins were created successfully")
            return {"total": 0, "successful": 0, "failed": len(images)}
        
        # Step 3: Select board for all pins
        logger.info(f"\n{'='*50}")
        logger.info(f"Selecting board: {self.config.board_name}")
        logger.info(f"{'='*50}")
        
        try:
            self._select_board(self.config.board_name)
        except Exception as e:
            logger.error(f"Failed to select board: {e}")
            return {"total": len(images), "successful": 0, "failed": len(images)}
        
        # Step 4: Publish all pins at once
        logger.info(f"\n{'='*50}")
        logger.info(f"Publishing {len(created_pins)} pins...")
        logger.info(f"{'='*50}")
        
        try:
            self._click_publish()
            
            # Record success for all created pins
            for image_info, title in created_pins:
                self.state_manager.record_success(image_info.filename, title)
                results["successful"] += 1
            
            logger.info(f"Successfully published {len(created_pins)} pins!")
            
        except Exception as e:
            logger.error(f"Failed to publish: {e}")
            results["failed"] += len(created_pins)
        
        # Close any popup
        self._close_publish_popup()
        
        # Final summary
        total_summary = self.state_manager.get_summary()
        logger.info(f"\n{'='*50}")
        logger.info("BATCH COMPLETE")
        logger.info(f"This run: {results['successful']} successful, {results['failed']} failed")
        logger.info(f"Overall: {total_summary['successful']} published, {total_summary['failed']} failed")
        logger.info(f"{'='*50}\n")
        
        return total_summary
    
    def _click_add_pin_button(self) -> None:
        """Click the + button to add a new pin slot."""
        logger.info("Clicking + to add new pin...")
        
        add_pin_selectors = [
            'button[aria-label="Add pin"]',
            'button[aria-label="add pin"]',
            '[data-test-id="add-pin-button"]',
            'button:has-text("+")',
            'div[role="button"]:has-text("+")',
            # Often it's a circular button with plus icon
            'button svg[aria-label="add"]',
            '[data-test-id="pin-builder-add-pin"]',
        ]
        
        for selector in add_pin_selectors:
            try:
                add_btn = self.page.locator(selector).first
                if add_btn.is_visible(timeout=2000):
                    add_btn.click()
                    self.page.wait_for_timeout(1000)
                    logger.info("Added new pin slot")
                    return
            except:
                continue
        
        # Try finding any button that looks like an add button
        try:
            # Look for plus sign in various forms
            plus_btn = self.page.locator('button').filter(has_text="+").first
            if plus_btn.is_visible(timeout=1000):
                plus_btn.click()
                self.page.wait_for_timeout(1000)
                logger.info("Added new pin slot via + button")
                return
        except:
            pass
        
        logger.warning("Could not find add pin button - may cause issues")
    
    def publish_single(self, image_info: ImageInfo) -> PublishResult:
        """
        Publish a single image as a Pinterest pin.
        
        Args:
            image_info: ImageInfo object with path and keywords
            
        Returns:
            PublishResult with outcome
        """
        # Step 1: Generate content using LLM
        logger.info(f"Generating content for: {image_info.keywords}")
        content = generate_pin_content(image_info.keywords, self.config)
        logger.info(f"Generated title: {content.title}")
        logger.info(f"Generated tags: {content.tags}")
        
        if self.dry_run:
            logger.info("[DRY RUN] Would publish pin with above content")
            logger.info(f"[DRY RUN] Description: {content.description[:100]}...")
            # Record in state for dry run too (so we can see what would be published)
            return PublishResult(
                image_path=image_info.path,
                image_filename=image_info.filename,
                success=True,
                title=content.title,
            )
        
        try:
            # Step 2: Navigate to pin builder
            self._navigate_to_pin_builder()
            
            # Step 3: Upload image
            self._upload_image(image_info.path)
            
            # Step 4: Fill title
            self._fill_title(content.title)
            
            # Step 5: Fill description
            self._fill_description(content.description)
            
            # Step 6: Add alt text
            self._fill_alt_text(content.alt_text)
            
            # Step 7: Try to add tags (graceful failure)
            self._try_add_tags(content.tags)
            
            # Step 8: Select board
            self._select_board(self.config.board_name)
            
            # Step 9: Publish
            self._click_publish()
            
            # Step 10: Record success
            self.state_manager.record_success(image_info.filename, content.title)
            logger.info(f"Successfully published: {image_info.filename}")
            
            return PublishResult(
                image_path=image_info.path,
                image_filename=image_info.filename,
                success=True,
                title=content.title,
            )
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Failed to publish {image_info.filename}: {error_msg}")
            self.state_manager.record_failure(image_info.filename, error_msg)
            
            return PublishResult(
                image_path=image_info.path,
                image_filename=image_info.filename,
                success=False,
                error=error_msg,
            )
    
    def _navigate_to_pin_builder(self) -> None:
        """Navigate to Pinterest pin builder page."""
        logger.info("Navigating to pin builder...")
        self.page.goto("https://www.pinterest.com/pin-builder/")
        
        # Wait for page to load - try multiple possible selectors
        try:
            # Wait for any indication that pin builder has loaded
            self.page.wait_for_load_state("networkidle", timeout=PAGE_LOAD_TIMEOUT)
            
            # Try to find file input as indication page is ready
            file_input = self.page.locator('input[type="file"]')
            expect(file_input).to_be_attached(timeout=PAGE_LOAD_TIMEOUT)
            logger.info("Pin builder loaded")
        except PlaywrightTimeout:
            logger.warning("Pin builder load timeout - attempting to continue")
    
    def _upload_image(self, image_path: str) -> None:
        """Upload image file to pin builder."""
        logger.info(f"Uploading image: {image_path}")
        
        file_input = self.page.locator('input[type="file"]').first
        file_input.set_input_files(image_path)
        
        # Wait for upload to complete - look for image preview or uploaded state
        self.page.wait_for_timeout(2000)  # Brief wait for upload to start
        
        # Try multiple indicators that upload succeeded
        try:
            # Look for any image element that appeared after upload
            self.page.wait_for_selector('img[src*="pinimg.com"], img[src*="blob:"]', timeout=IMAGE_UPLOAD_TIMEOUT)
            logger.info("Image uploaded successfully")
        except PlaywrightTimeout:
            logger.warning("Could not confirm image upload - continuing anyway")
    
    def _fill_title(self, title: str) -> None:
        """Fill in the pin title."""
        logger.info("Filling title...")
        
        # Try multiple possible title selectors
        selectors = [
            'textarea[placeholder*="title" i]',
            '[data-test-id="pin-draft-title"] textarea',
            'div[data-test-id="pin-draft-title"] textarea',
            'input[placeholder*="title" i]',
        ]
        
        for selector in selectors:
            try:
                title_input = self.page.locator(selector).first
                if title_input.is_visible(timeout=2000):
                    title_input.fill(title[:100])  # Pinterest title limit
                    logger.info("Title filled")
                    return
            except:
                continue
        
        logger.warning("Could not find title input - skipping")
    
    def _fill_description(self, description: str) -> None:
        """Fill in the pin description field ('Tell everyone what your pin is about')."""
        logger.info("Filling description...")
        
        # The description field is typically the second text area after title
        # It often has placeholder "Tell everyone what your Pin is about"
        
        # First, try to find by placeholder text (most reliable)
        try:
            desc_field = self.page.locator('textarea[placeholder*="Tell everyone" i], [data-placeholder*="Tell everyone" i]').first
            if desc_field.is_visible(timeout=2000):
                desc_field.click()
                self.page.wait_for_timeout(200)
                desc_field.fill(description[:500])
                logger.info("Description filled via 'Tell everyone' placeholder")
                return
        except:
            pass
        
        # Try finding the second textarea (first is title, second is description)
        try:
            textareas = self.page.locator('textarea').all()
            if len(textareas) >= 2:
                desc_textarea = textareas[1]  # Second textarea is usually description
                desc_textarea.click()
                self.page.wait_for_timeout(200)
                desc_textarea.fill(description[:500])
                logger.info("Description filled via second textarea")
                return
        except:
            pass
        
        # Try more specific selectors
        selectors = [
            '[data-test-id="pin-draft-description"] textarea',
            '[data-test-id="editor-with-mentions"]:nth-of-type(2)',
            'div[data-test-id="pin-draft-description"]',
            # Look for description by aria-label
            '[aria-label*="description" i] textarea',
            '[aria-label*="Tell everyone" i]',
        ]
        
        for selector in selectors:
            try:
                desc_input = self.page.locator(selector).first
                if desc_input.is_visible(timeout=1000):
                    desc_input.click()
                    self.page.wait_for_timeout(200)
                    desc_input.fill(description[:500])
                    logger.info(f"Description filled via selector: {selector}")
                    return
            except:
                continue
        
        # Last resort: Tab from title field to description
        try:
            logger.info("Trying Tab key from title to reach description...")
            # First make sure we're in the title field
            title_field = self.page.locator('textarea[placeholder*="title" i]').first
            if title_field.is_visible(timeout=1000):
                title_field.click()
                self.page.keyboard.press("Tab")
                self.page.wait_for_timeout(300)
                self.page.keyboard.type(description[:500], delay=10)
                logger.info("Description filled via Tab from title")
                return
        except:
            pass
        
        logger.warning("Could not find description input - skipping")
    
    def _fill_alt_text(self, alt_text: str) -> None:
        """Fill in alt text for accessibility."""
        logger.info("Attempting to fill alt text...")
        
        # May need to expand "More options" first
        try:
            more_options = self.page.locator('button:has-text("More options")').first
            if more_options.is_visible(timeout=1000):
                more_options.click()
                self.page.wait_for_timeout(500)
        except:
            pass
        
        # Try to find alt text input
        selectors = [
            'textarea[placeholder*="alt" i]',
            '[data-test-id="pin-draft-alt-text"] textarea',
            'input[placeholder*="alt" i]',
        ]
        
        for selector in selectors:
            try:
                alt_input = self.page.locator(selector).first
                if alt_input.is_visible(timeout=1000):
                    alt_input.fill(alt_text[:500])
                    logger.info("Alt text filled")
                    return
            except:
                continue
        
        logger.info("Alt text input not found - this is optional, continuing")
    
    def _try_add_tags(self, tags: list[str]) -> None:
        """Attempt to add tags (graceful failure if not supported)."""
        logger.info("Attempting to add tags...")
        
        # Pinterest's tag/topic input varies - try to find it
        selectors = [
            '[data-test-id="pin-draft-tags"] input',
            'input[placeholder*="tag" i]',
            'input[placeholder*="topic" i]',
        ]
        
        for selector in selectors:
            try:
                tag_input = self.page.locator(selector).first
                if tag_input.is_visible(timeout=1000):
                    for tag in tags[:5]:  # Limit to 5 tags
                        tag_input.fill(tag)
                        self.page.keyboard.press("Enter")
                        self.page.wait_for_timeout(300)
                    logger.info(f"Added {min(len(tags), 5)} tags")
                    return
            except:
                continue
        
        logger.info("Tag input not found - tags are optional, continuing")
    
    def _select_board(self, board_name: str) -> None:
        """Select the target board for the pin."""
        logger.info(f"Selecting board: {board_name}")
        
        # Click board dropdown
        board_dropdown_selectors = [
            '[data-test-id="board-dropdown-select-button"]',
            'button:has-text("Select")',
            'button:has-text("Choose board")',
            '[data-test-id="board-dropdown"]',
            'div[data-test-id="board-dropdown-select-button"]',
        ]
        
        dropdown_clicked = False
        for selector in board_dropdown_selectors:
            try:
                dropdown = self.page.locator(selector).first
                if dropdown.is_visible(timeout=2000):
                    dropdown.click()
                    self.page.wait_for_timeout(1000)
                    dropdown_clicked = True
                    break
            except:
                continue
        
        if not dropdown_clicked:
            raise Exception("Could not find board dropdown")
        
        # Try to search for board or click it directly
        try:
            # First try searching
            search_selectors = [
                '[data-test-id="board-dropdown-search"] input',
                'input[placeholder*="Search" i]',
            ]
            
            for selector in search_selectors:
                try:
                    search_input = self.page.locator(selector).first
                    if search_input.is_visible(timeout=1000):
                        search_input.fill(board_name)
                        self.page.wait_for_timeout(1000)
                        break
                except:
                    continue
            
            # Click the matching board
            board_option = self.page.locator(f'text="{board_name}"').first
            expect(board_option).to_be_visible(timeout=5000)
            board_option.click()
            self.page.wait_for_timeout(500)
            logger.info(f"Board '{board_name}' selected")
            
        except PlaywrightTimeout:
            raise Exception(f"Board '{board_name}' not found")
    
    def _click_publish(self) -> None:
        """Click the publish button and wait for confirmation."""
        logger.info("Publishing pin...")
        
        publish_selectors = [
            '[data-test-id="board-dropdown-save-button"]',
            'button:has-text("Publish")',
            'button:has-text("Save")',
            '[data-test-id="create-pin-button"]',
        ]
        
        for selector in publish_selectors:
            try:
                publish_btn = self.page.locator(selector).first
                if publish_btn.is_visible(timeout=2000):
                    publish_btn.click()
                    break
            except:
                continue
        
        # Wait for success indication
        try:
            # Wait for URL to change to pin page or success message
            self.page.wait_for_url(re.compile(r"(pin/\d+|created)"), timeout=PUBLISH_TIMEOUT)
            logger.info("Pin published successfully (URL changed)")
        except PlaywrightTimeout:
            # Try looking for success toast/message
            try:
                success_indicator = self.page.locator('text="Saved"').or_(
                    self.page.locator('text="Published"')
                ).or_(
                    self.page.locator('text="Pin created"')
                )
                expect(success_indicator).to_be_visible(timeout=5000)
                logger.info("Pin published successfully (success message)")
            except PlaywrightTimeout:
                logger.warning("Could not confirm publish success - assuming success")
        
        # Close any popup/modal that appears after publishing
        self._close_publish_popup()
    
    def _close_publish_popup(self) -> None:
        """Close the popup that appears after publishing a pin."""
        logger.info("Closing publish confirmation popup...")
        
        # Wait a moment for popup to appear
        self.page.wait_for_timeout(1000)
        
        # Try various methods to close the popup
        close_selectors = [
            'button[aria-label="close"]',
            'button[aria-label="Close"]',
            '[data-test-id="closeButton"]',
            '[data-test-id="modal-close-button"]',
            'button:has-text("×")',
            'button:has-text("✕")',
            'div[role="button"][aria-label="close"]',
            # X button in top right corner
            'button svg[aria-label="close"]',
        ]
        
        for selector in close_selectors:
            try:
                close_btn = self.page.locator(selector).first
                if close_btn.is_visible(timeout=1000):
                    close_btn.click()
                    logger.info("Popup closed via close button")
                    self.page.wait_for_timeout(500)
                    return
            except:
                continue
        
        # Try pressing Escape key
        try:
            self.page.keyboard.press("Escape")
            logger.info("Popup closed via Escape key")
            self.page.wait_for_timeout(500)
            return
        except:
            pass
        
        # Try clicking outside the popup (on the overlay/backdrop)
        try:
            overlay = self.page.locator('div[class*="overlay"], div[class*="backdrop"], div[class*="modal-bg"]').first
            if overlay.is_visible(timeout=500):
                # Click at the edge
                overlay.click(position={"x": 10, "y": 10})
                logger.info("Popup closed by clicking overlay")
                self.page.wait_for_timeout(500)
                return
        except:
            pass
        
        # Navigate directly to pin-builder for next pin
        logger.info("Navigating back to pin-builder...")
        self.page.goto("https://www.pinterest.com/pin-builder/")
        self.page.wait_for_timeout(1000)


def publish_pins(
    folder_path: str,
    board_name: str,
    headless: bool = True,
    dry_run: bool = False,
    connect_existing: bool = False,
) -> dict:
    """
    Main entry point to publish pins from a folder.
    
    Args:
        folder_path: Path to folder containing JSON config and images
        board_name: Name of Pinterest board to publish to
        headless: Run browser without visible window
        dry_run: Generate content but don't publish
        connect_existing: Connect to already-running Chrome (port 9222)
        
    Returns:
        Summary dict with results
    """
    logger.info(f"Publishing pins from: {folder_path}")
    logger.info(f"Board: {board_name}")
    mode = "Connect to existing Chrome" if connect_existing else f"Headless: {headless}"
    logger.info(f"Mode: {mode}, Dry run: {dry_run}")
    
    with PinterestPublisher(folder_path, board_name, headless, dry_run, connect_existing) as publisher:
        return publisher.publish_all()

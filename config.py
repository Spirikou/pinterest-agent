"""
Configuration constants for Pinterest Pin Publisher.
Update CHROME_USER_DATA_DIR and CHROME_PROFILE to match your system.
"""

import os

# ============================================================================
# CHROME PROFILE CONFIGURATION
# ============================================================================
# Path to Chrome's user data directory
# Windows default: C:\Users\<USERNAME>\AppData\Local\Google\Chrome\User Data
# macOS default: ~/Library/Application Support/Google/Chrome
# Linux default: ~/.config/google-chrome
CHROME_USER_DATA_DIR = os.path.expandvars(
    r"C:\Users\alexa\AppData\Local\Google\Chrome\User Data"
)

# Chrome profile directory name
# "Default" for the main profile, or "Profile 1", "Profile 2", etc.
CHROME_PROFILE = "Default"

# ============================================================================
# IMAGE SETTINGS
# ============================================================================
# Supported image file extensions
SUPPORTED_EXTENSIONS = [".png", ".jpg", ".jpeg", ".webp"]

# ============================================================================
# TIMING CONFIGURATION
# ============================================================================
# Delay between publishing pins (seconds) - helps avoid rate limiting
DELAY_BETWEEN_PINS = 7

# Timeouts for various operations (milliseconds)
PAGE_LOAD_TIMEOUT = 15000
IMAGE_UPLOAD_TIMEOUT = 10000
PUBLISH_TIMEOUT = 15000

# ============================================================================
# OPENAI CONFIGURATION
# ============================================================================
OPENAI_MODEL = "gpt-4o-mini"

# ============================================================================
# PINTEREST SELECTORS
# ============================================================================
# These selectors may need updating if Pinterest changes their UI
# Using data-test-id attributes when available for stability

SELECTORS = {
    # Pin builder form
    "pin_builder_form": '[data-test-id="pin-builder-form"]',
    
    # File upload
    "file_input": 'input[type="file"]',
    "image_preview": '[data-test-id="pin-draft-image-preview"]',
    
    # Text inputs
    "title_input": '[data-test-id="pin-draft-title"] textarea, [data-test-id="editor-with-mentions"] textarea, textarea[placeholder*="title" i]',
    "description_input": '[data-test-id="pin-draft-description"] textarea, [data-test-id="pin-draft-description"] [contenteditable], div[data-test-id="editor-with-mentions"]',
    
    # Alt text (may be in "More options" section)
    "more_options_button": 'button:has-text("More options"), [data-test-id="more-options-button"]',
    "alt_text_input": '[data-test-id="pin-draft-alt-text"] textarea, textarea[placeholder*="alt" i]',
    
    # Board selection
    "board_dropdown": '[data-test-id="board-dropdown-select-button"], button:has-text("Select"), [data-test-id="board-dropdown"]',
    "board_search": '[data-test-id="board-dropdown-search"] input, input[placeholder*="Search" i]',
    "board_option": '[data-test-id="board-dropdown-option"]',
    
    # Publish
    "publish_button": '[data-test-id="board-dropdown-save-button"], button:has-text("Publish"), [data-test-id="create-pin-button"]',
    
    # Success indicators
    "success_toast": 'text="Pin published", text="Saved to"',
}

# ============================================================================
# STATE FILE
# ============================================================================
STATE_FILE_NAME = "published_pins.json"


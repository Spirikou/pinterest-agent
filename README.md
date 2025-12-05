# Pinterest Batch Pin Publisher

Automate publishing Pinterest pins from a folder of coloring book images. Uses GPT-4o-mini to generate unique titles and Playwright for robust browser automation.

## Features

- **Smart element detection** - Uses multiple strategies to find UI elements reliably
- **LLM-powered titles** - GPT-4o-mini creates unique titles based on image filenames
- **Resume capability** - Tracks published pins, safely resume interrupted batches
- **Uses existing Chrome session** - No login required, no captcha

---

## Quick Start

```powershell
# 1. Start Chrome with debugging
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222

# 2. Log into Pinterest in that Chrome window

# 3. Run the publisher
python main_ocr.py -f "C:\path\to\folder" -b "Board Name" --connect
```

---

## Workflow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           INITIALIZATION                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  1. CONNECT TO CHROME                                                        │
│     ┌──────────────────────┐                                                │
│     │ Chrome running on    │                                                │
│     │ port 9222 with       │◄──── You start this manually                   │
│     │ Pinterest logged in  │                                                │
│     └──────────────────────┘                                                │
│              │                                                               │
│              ▼                                                               │
│     ┌──────────────────────┐                                                │
│     │ Playwright connects  │                                                │
│     │ via CDP protocol     │                                                │
│     └──────────────────────┘                                                │
│                                                                              │
│  2. LOAD CONFIGURATION                                                       │
│     ┌──────────────────────┐     ┌─────────────────────────────────┐        │
│     │ Read JSON file       │────►│ title: "Clementine Babies..."   │        │
│     │ from folder          │     │ description: "A beautiful..."   │        │
│     └──────────────────────┘     │ seo_keywords: [...]             │        │
│                                  └─────────────────────────────────┘        │
│                                                                              │
│  3. GET IMAGES TO PUBLISH                                                    │
│     ┌──────────────────────┐     ┌─────────────────────────────────┐        │
│     │ Scan folder for      │────►│ baby_eating_clementine.png      │        │
│     │ .png, .jpg, .webp    │     │ baby_wearing_costume.png        │        │
│     └──────────────────────┘     │ butterfly_scene.png             │        │
│              │                   └─────────────────────────────────┘        │
│              ▼                                                               │
│     ┌──────────────────────┐                                                │
│     │ Check published_pins │                                                │
│     │ .json - skip already │                                                │
│     │ published images     │                                                │
│     └──────────────────────┘                                                │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    FOR EACH IMAGE (One at a time)                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  STEP 1: Navigate to pin-builder                                            │
│  STEP 2: Upload image                                                        │
│  STEP 3: Fill title (LLM-generated from filename keywords)                  │
│  STEP 4: Fill description (from JSON config)                                │
│  STEP 5: Select board                                                        │
│  STEP 6: Click Publish                                                       │
│  STEP 7: Close popup, wait, repeat                                          │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │ ALL DONE!            │
                    │ Summary displayed    │
                    └──────────────────────┘
```

---

## Prerequisites

1. **Python 3.12+**
2. **Chrome browser** with Pinterest logged in
3. **OpenAI API key** for title generation

---

## Installation

```bash
cd Pinterest_agent

# Install dependencies
uv sync

# Install Playwright browsers
playwright install chromium
```

---

## Folder Structure

Your input folder should contain:

```
coloring_book_1/
├── coloring_book_xyz.json       # Book metadata
├── baby_eating_clementine.png   # Images to publish
├── baby_wearing_costume.png
└── butterfly_scene.png
```

### JSON Config Format

```json
{
  "title": "Clementine Babies: A Kawaii Coloring Journey",
  "description": "A beautiful coloring book perfect for relaxation...",
  "seo_keywords": ["coloring book", "kawaii", "adult coloring"]
}
```

---

## Configuration

### Set OpenAI API Key

Create a `.env` file in the project folder:

```env
OPENAI_API_KEY=sk-your-api-key-here
```

---

## Usage

### Basic Usage

```powershell
# Start Chrome with debugging port
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222

# Log into Pinterest, then run:
python main_ocr.py -f "C:\path\to\folder" -b "Board Name" --connect
```

### Options

```
--folder, -f     Path to folder with images and JSON config (required)
--board, -b      Pinterest board name to publish to (required)
--connect, -c    Connect to existing Chrome on port 9222 (required)
--dry-run, -d    Test mode - shows what would be published
--verbose, -v    Show detailed debug logs
```

### Examples

```powershell
# Publish all images
python main_ocr.py -f "C:\Users\alexa\Downloads\coloring_book_1" -b "Coloring books" --connect

# Test run (no actual publishing)
python main_ocr.py -f "C:\Users\alexa\Downloads\coloring_book_1" -b "Coloring books" --connect --dry-run

# Verbose logging
python main_ocr.py -f "C:\Users\alexa\Downloads\coloring_book_1" -b "Coloring books" --connect -v
```

---

## How It Works

### Element Finding Strategy

The publisher uses multiple strategies to find each UI element, trying them in order until one works:

**Title Field:**
1. Find by text "Add your title" → click → type
2. Find `contenteditable` div → click → type
3. Find any textarea/input → click → type

**Description Field:**
1. Find by text "Tell everyone what your Pin is about" → click → type
2. Tab from title field → type
3. Find second `contenteditable` → click → type

**Publish Button:**
1. Find `button:has-text("Publish")`
2. Find by `data-test-id`
3. Find by role `button` with name "Publish"

This approach is robust against Pinterest UI changes.

---

## State Tracking

`published_pins.json` tracks what's been published:

```json
{
  "baby_eating_clementine.png": {
    "status": "success",
    "title": "Adorable Baby Eating Clementine",
    "timestamp": "2024-12-04T13:30:00"
  }
}
```

This enables:
- **Resume** - Re-run to continue where you left off
- **Skip duplicates** - Already published images are skipped

---

## Troubleshooting

### "Failed to connect to Chrome"

Make sure Chrome is running with `--remote-debugging-port=9222`:

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222
```

### "Could not find title/description field"

The UI may have changed. Run with `--verbose` to see which strategies are being tried.

### Rate limiting

Increase `DELAY_BETWEEN_PINS` in `config.py` (default: 7 seconds)

---

## Project Structure

```
Pinterest_agent/
├── main_ocr.py              # Entry point
├── pinterest_publisher_ocr.py  # Browser automation
├── content_generator.py     # GPT-4o-mini title generation
├── config.py                # Settings
├── models.py                # Data classes
├── state_manager.py         # Progress tracking
├── pyproject.toml           # Dependencies
├── .env                     # API keys (create this)
└── archive/                 # Old versions
```

---

## Important Notes

- **Close other Chrome windows** before starting with `--remote-debugging-port`
- **Respect Pinterest's terms** - Use reasonable delays between pins
- **Check your board exists** - The board name must match exactly

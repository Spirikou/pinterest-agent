# Pinterest Batch Pin Publisher

Automate publishing Pinterest pins from a folder of coloring book images. Uses GPT-4o-mini to generate unique titles and Playwright for robust browser automation.

## Features

- **LangChain Tool** - Use as a tool in LangChain agents for orchestration
- **Smart element detection** - Uses multiple strategies to find UI elements reliably
- **LLM-powered titles** - GPT-4o-mini creates unique titles based on image filenames
- **Resume capability** - Tracks published pins, safely resume interrupted batches
- **Structured output** - Returns Pydantic models for easy integration
- **Uses existing Chrome session** - No login required, no captcha

---

## Quick Start

### Option 1: Using Brave (Recommended - No Chrome Conflicts!)

```powershell
# 1. Close all existing Brave windows first (important!)
Get-Process brave -ErrorAction SilentlyContinue | Stop-Process -Force

# 2. Start Brave with debugging port
& "$env:LOCALAPPDATA\BraveSoftware\Brave-Browser\Application\brave.exe" --remote-debugging-port=9222 --user-data-dir="$env:LOCALAPPDATA\BraveSoftware\Brave-Browser\User Data" --profile-directory=Default

# 3. Verify debugging port is enabled (should show LISTENING on 127.0.0.1:9222)
netstat -ano | findstr :9222
# You should see: TCP    127.0.0.1:9222         0.0.0.0:0              LISTENING

# 4. Log into Pinterest in that Brave window

# 5. Run the publisher (using uv)
cd Pinterest_agent
uv run python main_ocr.py -f "C:\path\to\folder" -b "Board Name"
```

### Option 2: Using Edge

```powershell
# 1. Close all existing Edge windows first (important!)
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force

# 2. Start Edge with debugging port
& "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9222 --user-data-dir="$env:LOCALAPPDATA\Microsoft\Edge\User Data" --profile-directory=Default

# 3. Verify debugging port is enabled (should show LISTENING on 127.0.0.1:9222)
netstat -ano | findstr :9222
# You should see: TCP    127.0.0.1:9222         0.0.0.0:0              LISTENING

# 4. Log into Pinterest in that Edge window

# 5. Run the publisher
cd Pinterest_agent
uv run python main_ocr.py -f "C:\path\to\folder" -b "Board Name"
```

### Option 3: Using Chrome (May Conflict with Your Main Chrome)

```powershell
# 1. Close all existing Chrome windows first (important!)
Get-Process chrome -ErrorAction SilentlyContinue | Stop-Process -Force

# 2. Start Chrome with debugging port
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="$env:LOCALAPPDATA\Google\Chrome\User Data" --profile-directory=Default

# 3. Verify debugging port is enabled (should show LISTENING on 127.0.0.1:9222)
netstat -ano | findstr :9222
# You should see: TCP    127.0.0.1:9222         0.0.0.0:0              LISTENING

# 4. Log into Pinterest in that Chrome window

# 5. Run the publisher
cd Pinterest_agent
uv run python main_ocr.py -f "C:\path\to\folder" -b "Board Name"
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

```powershell
cd Pinterest_agent

# Install dependencies
uv sync

# Install Playwright browsers
uv run playwright install chromium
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

### Choose Your Browser

**Recommended: Use Edge or Brave** to avoid conflicts with your main Chrome browser!

Edit `config.py` and set `BROWSER_TYPE`:

```python
BROWSER_TYPE = "brave"  # Options: "chrome", "brave", "edge", "chromium"
```

Supported browsers (all Chromium-based):
- **Brave** (recommended) - Separate from Chrome, no conflicts
- **Edge** - Built into Windows, separate from Chrome, no installation needed
- **Chrome** - Your main browser (may cause conflicts)
- **Chromium** - If you have it installed

**Finding Your Browser Path:**

If you get a "not recognized" error, your browser might be in a different location. 

**Easy way:** Run the helper script:
```powershell
uv run python find_browser.py
```

This will search for all browsers and show you their exact paths.

**Manual way:** Use PowerShell:
```powershell
# Find Brave
Get-ChildItem -Path "C:\Program Files" -Filter "brave.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object FullName
Get-ChildItem -Path "$env:LOCALAPPDATA" -Filter "brave.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object FullName

# Find Chrome
Get-ChildItem -Path "C:\Program Files" -Filter "chrome.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object FullName

# Find Edge (usually in one of these)
Test-Path "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
Test-Path "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
```

Then update the path in `config.py` under `BROWSER_PATHS` if needed. The code will also auto-detect common locations including user AppData folders.

### Set OpenAI API Key

Create a `.env` file in the project folder:

```env
OPENAI_API_KEY=sk-your-api-key-here
```

---

## Usage

### Basic Usage

**Recommended: Use Brave or Edge** to avoid conflicts with your main Chrome browser. Set `BROWSER_TYPE = "brave"` in `config.py` first.

**Important:** Always close all windows of your chosen browser before starting with debugging!

#### For Brave (Recommended):

```powershell
# 1. Close all existing Brave processes first (important!)
Get-Process brave -ErrorAction SilentlyContinue | Stop-Process -Force

# 2. Start Brave with debugging port
& "$env:LOCALAPPDATA\BraveSoftware\Brave-Browser\Application\brave.exe" --remote-debugging-port=9222 --user-data-dir="$env:LOCALAPPDATA\BraveSoftware\Brave-Browser\User Data" --profile-directory=Default

# 3. Verify debugging port is enabled (should show LISTENING on 127.0.0.1:9222)
netstat -ano | findstr :9222
# You should see: TCP    127.0.0.1:9222         0.0.0.0:0              LISTENING

# 4. Log into Pinterest in that Brave window

# 5. Run the publisher
cd Pinterest_agent
uv run python main_ocr.py -f "C:\path\to\folder" -b "Board Name"
```

#### For Edge:

```powershell
# 1. Close all existing Edge processes first (important!)
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force

# 2. Start Edge with debugging port
& "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9222 --user-data-dir="$env:LOCALAPPDATA\Microsoft\Edge\User Data" --profile-directory=Default

# 3. Verify debugging port is enabled (should show LISTENING on 127.0.0.1:9222)
netstat -ano | findstr :9222
# You should see: TCP    127.0.0.1:9222         0.0.0.0:0              LISTENING

# 4. Log into Pinterest in that Edge window

# 5. Run the publisher
cd Pinterest_agent
uv run python main_ocr.py -f "C:\path\to\folder" -b "Board Name"
```

#### For Chrome:

```powershell
# 1. Close all existing Chrome processes
Get-Process chrome -ErrorAction SilentlyContinue | Stop-Process -Force

# 2. Start Chrome with debugging port
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="$env:LOCALAPPDATA\Google\Chrome\User Data" --profile-directory=Default

# 3. Verify debugging port is enabled (should show LISTENING on 127.0.0.1:9222)
netstat -ano | findstr :9222
# You should see: TCP    127.0.0.1:9222         0.0.0.0:0              LISTENING

# 4. Log into Pinterest in that Chrome window

# 5. Run the publisher
cd Pinterest_agent
uv run python main_ocr.py -f "C:\path\to\folder" -b "Board Name"
```

**Note:** The `--connect` flag is not needed - the code automatically connects to Chrome on port 9222.

### Options

```
--folder, -f     Path to folder with images and JSON config (required)
--board, -b      Pinterest board name to publish to (required)
--dry-run, -d    Test mode - shows what would be published
--verbose, -v    Show detailed debug logs
```

### Examples

```powershell
# Publish all images
uv run python main_ocr.py -f "C:\Users\alexa\Downloads\coloring_book_1" -b "Coloring books"

# Test run (no actual publishing)
uv run python main_ocr.py -f "C:\Users\alexa\Downloads\coloring_book_1" -b "Coloring books" --dry-run

# Verbose logging
uv run python main_ocr.py -f "C:\Users\alexa\Downloads\coloring_book_1" -b "Coloring books" --verbose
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

### "Failed to connect to Chrome" or "ECONNREFUSED 127.0.0.1:9222"

This usually means your browser isn't running with remote debugging enabled, or there are conflicting browser processes.

**Solution:**

1. **Close all browser windows first** (replace `brave` with your browser process name):
   ```powershell
   # For Brave:
   Get-Process brave -ErrorAction SilentlyContinue | Stop-Process -Force
   
   # For Edge:
   Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force
   
   # For Chrome:
   Get-Process chrome -ErrorAction SilentlyContinue | Stop-Process -Force
   ```

2. **Start your browser with debugging port:**
   ```powershell
   # For Brave:
   & "$env:LOCALAPPDATA\BraveSoftware\Brave-Browser\Application\brave.exe" --remote-debugging-port=9222 --user-data-dir="$env:LOCALAPPDATA\BraveSoftware\Brave-Browser\User Data" --profile-directory=Default
   
   # For Edge:
   & "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9222 --user-data-dir="$env:LOCALAPPDATA\Microsoft\Edge\User Data" --profile-directory=Default
   
   # For Chrome:
   & "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="$env:LOCALAPPDATA\Google\Chrome\User Data" --profile-directory=Default
   ```

3. **Verify the port is listening:**
   ```powershell
   netstat -ano | findstr :9222
   ```
   You should see `LISTENING` status.

4. **Make sure `BROWSER_TYPE` in `config.py` matches the browser you started**

**Why this happens:** If your browser is already running without the debugging flag, the port won't be available. Multiple browser instances can also cause conflicts.

**Tip:** Using Brave or Edge avoids conflicts with your main Chrome browser!

### "Could not find title/description field"

The UI may have changed. Run with `--verbose` to see which strategies are being tried.

### Rate limiting

Increase `DELAY_BETWEEN_PINS` in `config.py` (default: 7 seconds)

---

## Project Structure

```
Pinterest_agent/
├── pinterest_tool.py        # LangChain tool interface
├── main_ocr.py              # CLI entry point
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

## LangChain Agent Integration

### Import the Tool

```python
from pinterest_tool import publish_pinterest_pins, get_pinterest_tool

# Get the tool for use with agents
tool = get_pinterest_tool()
```

### Use with LangChain Agent

```python
from langchain.agents import initialize_agent, AgentType
from langchain_openai import ChatOpenAI
from pinterest_tool import publish_pinterest_pins

# Create agent with Pinterest tool
llm = ChatOpenAI(model="gpt-4o-mini")
tools = [publish_pinterest_pins]

agent = initialize_agent(
    tools, 
    llm, 
    agent=AgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION,
    verbose=True
)

# Run the agent
agent.run("Publish all images in C:/coloring_books/book1 to the 'Coloring Books' board")
```

### Direct Python Call

```python
from pinterest_tool import publish_pinterest_pins_core

# Call directly with structured output
result = publish_pinterest_pins_core(
    folder_path="C:/coloring_books/book1",
    board_name="Coloring Books",
    dry_run=False
)

print(f"Success: {result.success}")
print(f"Published: {result.published}")
print(f"Message: {result.message}")
```

### Output Schema

The tool returns structured data:

```python
{
    "success": True,
    "total_images": 5,
    "already_published": 2,
    "published": 3,
    "failed": 0,
    "message": "Successfully published 3 pins to 'Coloring Books'",
    "errors": []
}
```

---

## Important Notes

- **Use Brave or Edge** (recommended) - Avoids conflicts with your main Chrome browser. Set `BROWSER_TYPE` in `config.py`
- **Close all browser windows first** - **CRITICAL!** If your browser (Brave/Edge/Chrome) is already running without the debugging flag, it will block port 9222 and the automation won't connect. Always close all windows of your chosen browser before starting with debugging.
- **Browser must be running** with `--remote-debugging-port=9222` before running the publisher
- **Use `uv run`** to execute the script - This ensures the correct Python environment and dependencies
- **Respect Pinterest's terms** - Use reasonable delays between pins
- **Check your board exists** - The board name must match exactly
- **Keep browser open** - Don't close the browser window while publishing is in progress

#!/usr/bin/env python3
"""
Pinterest Pin Publisher - CLI Interface.

This is a thin CLI wrapper around the LangChain tool.
For programmatic use, import from pinterest_tool.py instead.
"""

import argparse
import logging
import sys
from pathlib import Path

from pinterest_tool import publish_pinterest_pins_core


def setup_file_logging(log_dir: str = ".") -> Path:
    """Set up file logging in addition to console."""
    from datetime import datetime
    formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    log_filename = f"pinterest_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    log_path = Path(log_dir) / log_filename
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.DEBUG)
    logging.getLogger().addHandler(file_handler)
    return log_path


def main():
    parser = argparse.ArgumentParser(
        description="Pinterest Pin Publisher - CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
QUICK START:

  1. Start Chrome with debugging:
     & "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --remote-debugging-port=9222
  
  2. Log into Pinterest in that Chrome window
  
  3. Run publishing:
     python main_ocr.py -f "C:\\path\\to\\folder" -b "Board Name"

OPTIONS:
  --dry-run      Test mode - shows what would be published without actually doing it
  --verbose      Show detailed debug logs

FOR LANGCHAIN AGENTS:
  Import the tool directly:
    from pinterest_tool import publish_pinterest_pins
        """
    )
    parser.add_argument("--folder", "-f", type=str, required=True, help="Path to folder with images and JSON")
    parser.add_argument("--board", "-b", type=str, required=True, help="Pinterest board name")
    parser.add_argument("--dry-run", "-d", action="store_true", help="Test mode - no actual publishing")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")
    args = parser.parse_args()
    
    # Set up logging
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    logger = logging.getLogger(__name__)
    
    # Validate folder exists before proceeding
    folder_path = Path(args.folder)
    if not folder_path.exists():
        logger.error(f"Folder not found: {args.folder}")
        return 1
    
    # Set up file logging
    try:
        log_path = setup_file_logging(str(folder_path))
    except:
        log_path = setup_file_logging(".")
    
    logger.info("=" * 60)
    logger.info("Pinterest Pin Publisher")
    logger.info("=" * 60)
    logger.info(f"Folder: {folder_path}")
    logger.info(f"Board: {args.board}")
    logger.info(f"Mode: {'DRY RUN' if args.dry_run else 'LIVE PUBLISHING'}")
    logger.info(f"Log: {log_path}")
    logger.info("=" * 60)
    
    # Countdown before live publishing
    if not args.dry_run:
        print("\nStarting in 3 seconds... Press Ctrl+C to cancel.\n")
        import time
        time.sleep(3)
    
    # Call the core function (same one used by LangChain tool)
    try:
        result = publish_pinterest_pins_core(
            folder_path=str(folder_path),
            board_name=args.board,
            dry_run=args.dry_run,
        )
        
        # Display results
        print("\n" + "=" * 60)
        print("RESULTS")
        print("=" * 60)
        print(f"Success: {result.success}")
        print(f"Total images: {result.total_images}")
        print(f"Already published: {result.already_published}")
        print(f"Published this run: {result.published}")
        print(f"Failed: {result.failed}")
        print(f"Message: {result.message}")
        
        if result.errors:
            print("\nErrors:")
            for error in result.errors:
                print(f"  - {error}")
        
        print("=" * 60)
        
        return 0 if result.success else 1
        
    except KeyboardInterrupt:
        logger.info("\nCancelled by user")
        return 130
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())

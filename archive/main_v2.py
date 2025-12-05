#!/usr/bin/env python3
"""
Pinterest Batch Pin Publisher v2 - Robust one-pin-at-a-time approach
"""

import argparse
import logging
import sys
from pathlib import Path

from pinterest_publisher_v2 import publish_pins


def setup_file_logging(log_dir: str = ".") -> Path:
    from datetime import datetime
    formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    log_filename = f"pinterest_publisher_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    log_path = Path(log_dir) / log_filename
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.DEBUG)
    logging.getLogger().addHandler(file_handler)
    return log_path


def validate_folder(folder: str) -> Path:
    folder_path = Path(folder)
    if not folder_path.exists():
        raise FileNotFoundError(f"Folder not found: {folder}")
    if not folder_path.is_dir():
        raise NotADirectoryError(f"Not a directory: {folder}")
    json_files = [f for f in folder_path.glob("*.json") if f.name != "published_pins.json"]
    if not json_files:
        raise FileNotFoundError(f"No JSON config file found in {folder}")
    image_extensions = [".png", ".jpg", ".jpeg", ".webp"]
    images = []
    for ext in image_extensions:
        images.extend(folder_path.glob(f"*{ext}"))
        images.extend(folder_path.glob(f"*{ext.upper()}"))
    if not images:
        raise FileNotFoundError(f"No images found in {folder}")
    return folder_path


def main():
    parser = argparse.ArgumentParser(
        description="Pinterest Pin Publisher v2 - Robust one-pin-at-a-time approach",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
How to use:
  1. Start Chrome with debugging:
     & "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --remote-debugging-port=9222 --user-data-dir="C:\\temp\\chrome_debug"
  
  2. Log into Pinterest in that Chrome window
  
  3. Run this script with --connect:
     python main_v2.py -f "C:\\path\\to\\folder" -b "Board Name" --connect

Debug screenshots will be saved to: <folder>/debug_screenshots/
        """
    )
    parser.add_argument("--folder", "-f", type=str, required=True, help="Path to folder with images and JSON")
    parser.add_argument("--board", "-b", type=str, required=True, help="Pinterest board name")
    parser.add_argument("--dry-run", "-d", action="store_true", help="Test mode - no actual publishing")
    parser.add_argument("--connect", "-c", action="store_true", help="Connect to existing Chrome (port 9222)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")
    args = parser.parse_args()
    
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    logger = logging.getLogger(__name__)
    
    try:
        folder_path = validate_folder(args.folder)
        log_path = setup_file_logging(str(folder_path))
        
        logger.info("=" * 60)
        logger.info("Pinterest Pin Publisher v2")
        logger.info("=" * 60)
        logger.info(f"Folder: {folder_path}")
        logger.info(f"Board: {args.board}")
        logger.info(f"Mode: {'DRY RUN' if args.dry_run else 'LIVE'}")
        logger.info(f"Browser: {'Connect to existing' if args.connect else 'New window'}")
        logger.info(f"Log file: {log_path}")
        logger.info(f"Screenshots: {folder_path / 'debug_screenshots'}")
        logger.info("=" * 60)
        
        if not args.dry_run:
            print("\nStarting in 3 seconds... Press Ctrl+C to cancel.\n")
            import time
            time.sleep(3)
        
        results = publish_pins(
            folder_path=str(folder_path),
            board_name=args.board,
            headless=False,  # Always show browser for debugging
            dry_run=args.dry_run,
            connect_existing=args.connect,
        )
        
        print("\n" + "=" * 60)
        print("FINAL SUMMARY")
        print("=" * 60)
        print(f"Total processed: {results['total']}")
        print(f"Successful: {results['successful']}")
        print(f"Failed: {results['failed']}")
        print("=" * 60)
        print(f"\nDebug screenshots saved to: {folder_path / 'debug_screenshots'}")
        
        return 0 if results['failed'] == 0 else 1
        
    except FileNotFoundError as e:
        logger.error(str(e))
        return 1
    except ValueError as e:
        logger.error(str(e))
        logger.error("Make sure OPENAI_API_KEY is set in your .env file")
        return 1
    except KeyboardInterrupt:
        logger.info("\nOperation cancelled by user")
        return 130
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())


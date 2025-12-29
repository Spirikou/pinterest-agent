#!/usr/bin/env python3
"""
Helper script to find browser executables on your system.
Run this to locate where your browsers are installed.
"""

import os
from pathlib import Path

def find_browser(browser_name, exe_name):
    """Find browser executable in common locations."""
    print(f"\nSearching for {browser_name} ({exe_name})...")
    
    search_paths = [
        # Standard Program Files locations
        Path("C:/Program Files"),
        Path("C:/Program Files (x86)"),
        # User AppData locations
        Path(os.path.expandvars("%LOCALAPPDATA%")),
        Path(os.path.expandvars("%APPDATA%")),
        # Common user directories
        Path(f"C:/Users/{os.getenv('USERNAME')}/AppData/Local"),
        Path(f"C:/Users/{os.getenv('USERNAME')}/AppData/Roaming"),
    ]
    
    found_paths = []
    for base_path in search_paths:
        if not base_path.exists():
            continue
        try:
            for exe_file in base_path.rglob(exe_name):
                found_paths.append(exe_file)
                print(f"  [FOUND] {exe_file}")
        except PermissionError:
            pass
    
    if not found_paths:
        print(f"  [NOT FOUND] Not found in standard locations")
        print(f"\n  Try checking:")
        print(f"  - Start Menu shortcuts (right-click → Properties → Target)")
        print(f"  - Task Manager (if Brave is running, right-click process → Open file location)")
    
    return found_paths

if __name__ == "__main__":
    print("=" * 60)
    print("Browser Finder - Locate your browser executables")
    print("=" * 60)
    
    browsers = [
        ("Brave", "brave.exe"),
        ("Chrome", "chrome.exe"),
        ("Edge", "msedge.exe"),
        ("Chromium", "chrome.exe"),
    ]
    
    results = {}
    for name, exe in browsers:
        results[name] = find_browser(name, exe)
    
    print("\n" + "=" * 60)
    print("Summary:")
    print("=" * 60)
    for name, paths in results.items():
        if paths:
            print(f"\n{name}:")
            for path in paths:
                print(f"  {path}")
        else:
            print(f"\n{name}: Not found")
    
    print("\n" + "=" * 60)
    print("To use a browser, update config.py:")
    print("  1. Set BROWSER_TYPE = 'brave' (or 'chrome', 'edge', 'chromium')")
    print("  2. If needed, update BROWSER_PATHS with the exact path above")
    print("=" * 60)


#!/usr/bin/env python3
"""
Script to organize existing result files into timestamped run folders.
This helps migrate from the old flat structure to the new folder-based structure.
"""

import os
import re
from pathlib import Path
from datetime import datetime


def organize_results():
    """Organize loose result files into timestamped folders."""
    results_dir = Path("results")

    if not results_dir.exists():
        print("No results directory found")
        return

    # Pattern to match timestamped files
    timestamp_pattern = re.compile(r'(\d{8}_\d{6})')

    # Group files by timestamp
    file_groups = {}

    for file_path in results_dir.glob("*"):
        if file_path.is_file() and file_path.name != "README.md":
            match = timestamp_pattern.search(file_path.name)
            if match:
                timestamp = match.group(1)
                if timestamp not in file_groups:
                    file_groups[timestamp] = []
                file_groups[timestamp].append(file_path)

    # Create folders and move files
    for timestamp, files in file_groups.items():
        run_folder = results_dir / f"run_{timestamp}"
        run_folder.mkdir(exist_ok=True)

        print(f"📁 Organizing run {timestamp}...")

        for file_path in files:
            # Rename files to remove timestamp prefix
            if "test_run" in file_path.name:
                new_name = "test_run.log"
            elif "cyberagents" in file_path.name:
                new_name = "cyberagents.log"
            elif "scan_results" in file_path.name:
                new_name = "scan_results.json"
            else:
                new_name = file_path.name.replace(f"_{timestamp}", "")

            new_path = run_folder / new_name
            file_path.rename(new_path)
            print(f"  Moved: {file_path.name} → {new_path.name}")

    print("✅ Results organization complete!")


if __name__ == "__main__":
    organize_results()
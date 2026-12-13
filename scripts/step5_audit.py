#!/usr/bin/env python3
"""
step5_audit.py  –  Audit every SKU folder's Images subfolders (Packshots, Texture, Lifestyle).
                   Outputs a CSV with one row per file including:
                     • SKU Folder, Subfolder, Filename
                     • File Size (KB), Format, Dimensions
                   Empty folders are clearly marked with an EMPTY status row.
                   Output: <Product Media>/_audit_report_v2.csv

Dependencies:
    pip install Pillow

Usage:
    python3 step5_audit.py /path/to/"Product Media"
"""

import argparse
import csv
import re
import sys
from pathlib import Path

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    print("WARNING: Pillow not installed. Dimensions will not be available.")
    print("         Install with:  pip install Pillow\n")

_SKU_RE     = re.compile(r'^(\d+)')
_SUBFOLDERS = {"packshots", "texture", "lifestyle"}
_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".gif", ".bmp"}


def get_dimensions(filepath: Path) -> str:
    """Return 'WxHpx' string or 'N/A' if Pillow is unavailable or file can't be read."""
    if not PIL_AVAILABLE:
        return "N/A"
    try:
        with Image.open(filepath) as img:
            w, h = img.size
            return f"{w}x{h}px"
    except Exception:
        return "unreadable"


def get_file_size_kb(filepath: Path) -> str:
    try:
        return f"{filepath.stat().st_size / 1024:.1f} KB"
    except Exception:
        return "N/A"


def get_format(filepath: Path) -> str:
    return filepath.suffix.lstrip(".").upper() or "UNKNOWN"


def main():
    parser = argparse.ArgumentParser(
        description="Write a CSV listing every SKU folder and its image files."
    )
    parser.add_argument("product_media", help='Path to the "Product Media" folder')
    args = parser.parse_args()

    product_media = Path(args.product_media).expanduser().resolve()
    if not product_media.is_dir():
        print(f"Error: '{product_media}' is not a directory.")
        sys.exit(1)

    output_path = product_media / "_audit_report_v2.csv"
    rows        = []

    for sku_dir in sorted(product_media.iterdir()):
        if not sku_dir.is_dir() or sku_dir.name.startswith("_"):
            continue
        if not _SKU_RE.match(sku_dir.name):
            continue

        images_dir = sku_dir / "Images"

        if not images_dir.is_dir():
            rows.append({
                "Status":     "NO IMAGES FOLDER",
                "SKU Folder": sku_dir.name,
                "Subfolder":  "",
                "File Count": 0,
                "Filename":   "",
                "File Size":  "",
                "Format":     "",
                "Dimensions": "",
            })
            continue

        # Collect all recognised subfolders (even if empty)
        found_any_file = False

        for sub_dir in sorted(images_dir.iterdir()):
            if not sub_dir.is_dir():
                continue
            sub_name = sub_dir.name.lower()
            if sub_name not in _SUBFOLDERS:
                continue

            files = sorted(
                f for f in sub_dir.iterdir()
                if f.is_file()
                and not f.name.startswith(".")
                and f.suffix.lower() in _IMAGE_EXTS
            )

            if not files:
                rows.append({
                    "Status":     "EMPTY",
                    "SKU Folder": sku_dir.name,
                    "Subfolder":  sub_dir.name,
                    "File Count": 0,
                    "Filename":   "",
                    "File Size":  "",
                    "Format":     "",
                    "Dimensions": "",
                })
                continue

            found_any_file = True

            for file in files:
                rows.append({
                    "Status":     "",
                    "SKU Folder": sku_dir.name,
                    "Subfolder":  sub_dir.name,
                    "File Count": len(files),
                    "Filename":   file.name,
                    "File Size":  get_file_size_kb(file),
                    "Format":     get_format(file),
                    "Dimensions": get_dimensions(file),
                })

        # If Images/ exists but has no recognised subfolders with content at all
        if not found_any_file and not any(
            d.is_dir() and d.name.lower() in _SUBFOLDERS
            for d in images_dir.iterdir()
        ):
            rows.append({
                "Status":     "EMPTY",
                "SKU Folder": sku_dir.name,
                "Subfolder":  "",
                "File Count": 0,
                "Filename":   "",
                "File Size":  "",
                "Format":     "",
                "Dimensions": "",
            })

    fieldnames = ["Status", "SKU Folder", "Subfolder", "File Count",
                  "Filename", "File Size", "Format", "Dimensions"]

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # ── Summary ─────────────────────────────────────────────────────────────
    sku_folders   = {r["SKU Folder"] for r in rows}
    total_files   = sum(1 for r in rows if r["Filename"])
    empty_entries = [r for r in rows if r["Status"] in ("EMPTY", "NO IMAGES FOLDER")]

    print(f"Audit report saved to : {output_path}")
    print(f"SKU folders scanned   : {len(sku_folders)}")
    print(f"Total files listed    : {total_files}")
    print(f"Empty/missing entries : {len(empty_entries)}")

    if empty_entries:
        print()
        print("EMPTY / MISSING:")
        for r in empty_entries:
            sub = f" / {r['Subfolder']}" if r["Subfolder"] else ""
            print(f"  [{r['Status']}]  {r['SKU Folder']}{sub}")


if __name__ == "__main__":
    main()

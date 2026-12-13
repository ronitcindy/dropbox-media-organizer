#!/usr/bin/env python3
"""
step3_audit.py  –  Save a CSV listing every SKU folder and the files inside its Images/ subfolder.
                   Scans recursively through all subfolders (Lifestyle, Packshots, Texture, etc.)
                   Empty SKU folders are clearly marked.
                   Output file: <Product Media>/_audit_report.csv

Usage:
    python3 step3_audit.py /path/to/"Product Media"
"""

import argparse
import csv
import re
import sys
from pathlib import Path


_SKU_RE = re.compile(r'^(\d+)')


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

    output_path = product_media / "_audit_report.csv"
    rows = []

    for sku_dir in sorted(product_media.iterdir()):
        if not sku_dir.is_dir() or sku_dir.name.startswith("_"):
            continue
        if not _SKU_RE.match(sku_dir.name):
            continue

        images_dir = sku_dir / "Images"
        if images_dir.is_dir():
            # Recursively find all files inside Images/ and any subfolders
            files = sorted(
                f.relative_to(images_dir)
                for f in images_dir.rglob("*")
                if f.is_file() and not f.name.startswith(".")
            )
        else:
            files = []

        if files:
            for rel_path in files:
                rows.append({
                    "Status": "",
                    "SKU Folder": sku_dir.name,
                    "File Count": len(files),
                    "Filename": str(rel_path),
                })
        else:
            rows.append({
                "Status": "EMPTY",
                "SKU Folder": sku_dir.name,
                "File Count": 0,
                "Filename": "",
            })

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["Status", "SKU Folder", "File Count", "Filename"])
        writer.writeheader()
        writer.writerows(rows)

    total_folders = len({r["SKU Folder"] for r in rows})
    total_files   = sum(1 for r in rows if r["Filename"])
    empty_folders = [r["SKU Folder"] for r in rows if r["Status"] == "EMPTY"]

    print(f"Audit report saved to : {output_path}")
    print(f"SKU folders scanned   : {total_folders}")
    print(f"Total files listed    : {total_files}")
    print(f"Empty folders         : {len(empty_folders)}")
    if empty_folders:
        print()
        print("EMPTY SKU FOLDERS:")
        for name in empty_folders:
            print(f"  {name}")


if __name__ == "__main__":
    main()

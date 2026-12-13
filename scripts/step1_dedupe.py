#!/usr/bin/env python3
"""
step1_dedupe.py  –  Move duplicate files (by content) within each SKU folder's Images/ subfolder
                    into a "_duplicates" folder inside Product Media, instead of deleting them.

Usage:
    python3 step1_dedupe.py /path/to/"Product Media" --dry-run
    python3 step1_dedupe.py /path/to/"Product Media"
"""

import sys
import shutil
import hashlib
import argparse
from pathlib import Path


def file_hash(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def dedupe_folder(images_dir: Path, duplicates_dir: Path, dry_run: bool) -> tuple[int, int]:
    """Scan images_dir for duplicate files. Returns (kept, moved)."""
    files = sorted(f for f in images_dir.iterdir() if f.is_file() and not f.name.startswith("."))
    seen = {}
    kept = 0
    moved = 0

    for f in files:
        h = file_hash(f)
        if h in seen:
            dest = duplicates_dir / f.name
            # Avoid overwriting if a file with the same name already exists in _duplicates
            if not dry_run and dest.exists():
                counter = 1
                while dest.exists():
                    dest = duplicates_dir / f"{f.stem}_{counter}{f.suffix}"
                    counter += 1
            print(f"  [DUPE]    {f.name}  (same as {seen[h].name})  →  _duplicates/")
            if not dry_run:
                shutil.move(str(f), str(dest))
            moved += 1
        else:
            seen[h] = f
            kept += 1

    return kept, moved


def main():
    parser = argparse.ArgumentParser(
        description="Move duplicate files by content into a '_duplicates' folder."
    )
    parser.add_argument("product_media", help='Path to the "Product Media" folder')
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview without moving anything")
    args = parser.parse_args()

    product_media = Path(args.product_media).expanduser().resolve()
    if not product_media.is_dir():
        print(f"Error: '{product_media}' is not a directory.")
        sys.exit(1)

    duplicates_dir = product_media / "_duplicates"
    if not args.dry_run:
        duplicates_dir.mkdir(parents=True, exist_ok=True)

    print(f"Product Media  : {product_media}")
    print(f"Duplicates dir : {duplicates_dir}")
    print(f"Mode           : {'DRY RUN' if args.dry_run else 'LIVE'}")
    print()

    total_kept  = 0
    total_moved = 0

    for sku_dir in sorted(product_media.iterdir()):
        if not sku_dir.is_dir() or sku_dir.name.startswith("_"):
            continue
        images_dir = sku_dir / "Images"
        if not images_dir.is_dir():
            continue

        print(f"[{sku_dir.name}]")
        kept, moved = dedupe_folder(images_dir, duplicates_dir, args.dry_run)
        if moved == 0:
            print(f"  (no duplicates)")
        total_kept  += kept
        total_moved += moved

    print()
    print("=" * 60)
    print(f"Files kept         : {total_kept}")
    print(f"Duplicates moved   : {total_moved}")
    if total_moved > 0:
        print(f"Duplicates folder  : {duplicates_dir}")
    if args.dry_run:
        print()
        print("DRY RUN — no files were moved.")


if __name__ == "__main__":
    main()

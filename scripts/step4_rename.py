#!/usr/bin/env python3
"""
step4_rename.py  –  Rename every image inside each SKU folder's Images subfolders.
                    New name format: {SKU}_{subfolder}_{N}{ext}
                    Subfolders recognised: Packshots, Texture, Lifestyle (case-insensitive)

Usage:
    python3 step4_rename.py /path/to/"Product Media" --dry-run
    python3 step4_rename.py /path/to/"Product Media"
"""

import re
import sys
import argparse
from pathlib import Path

_SKU_RE      = re.compile(r'^(\d+)')
_SUBFOLDERS  = {"packshots", "texture", "lifestyle"}
_IMAGE_EXTS  = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".gif", ".bmp"}


def extract_sku(folder_name: str) -> str:
    """Return the leading digits from a SKU folder name (e.g. '1070' from '1070 - Kit Control Time')."""
    m = _SKU_RE.match(folder_name)
    return m.group(1) if m else folder_name


def rename_subfolder(subfolder_path: Path, sku: str, sub_name: str, dry_run: bool) -> list[dict]:
    """Rename all image files in one subfolder and return a log of changes."""
    files = sorted(
        f for f in subfolder_path.iterdir()
        if f.is_file()
        and not f.name.startswith(".")
        and f.suffix.lower() in _IMAGE_EXTS
    )

    log = []
    for n, file in enumerate(files, start=1):
        ext      = file.suffix.lower()
        new_name = f"{sku}_{sub_name}_{n}{ext}"
        new_path = file.parent / new_name

        if file.name == new_name:
            log.append({"status": "SKIPPED (already named)", "old": file.name, "new": new_name})
            continue

        if new_path.exists() and new_path != file:
            log.append({"status": "CONFLICT – skipped", "old": file.name, "new": new_name})
            continue

        if not dry_run:
            file.rename(new_path)

        log.append({
            "status": "DRY RUN" if dry_run else "RENAMED",
            "old":    file.name,
            "new":    new_name,
        })

    return log


def main():
    parser = argparse.ArgumentParser(
        description="Rename categorised images to '<SKU>_<category>_<N>.ext'."
    )
    parser.add_argument("product_media", help='Path to the "Product Media" folder')
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview without renaming anything")
    args = parser.parse_args()

    product_media = Path(args.product_media).expanduser().resolve()
    if not product_media.is_dir():
        print(f"Error: '{product_media}' is not a directory.")
        sys.exit(1)

    if args.dry_run:
        print("*** DRY RUN – no files will be changed ***\n")

    total_renamed   = 0
    total_skipped   = 0
    total_conflicts = 0

    for sku_dir in sorted(product_media.iterdir()):
        if not sku_dir.is_dir() or sku_dir.name.startswith("_"):
            continue
        if not _SKU_RE.match(sku_dir.name):
            continue

        sku        = extract_sku(sku_dir.name)
        images_dir = sku_dir / "Images"

        if not images_dir.is_dir():
            print(f"[{sku_dir.name}]  No Images/ folder found – skipped.")
            continue

        for sub_dir in sorted(images_dir.iterdir()):
            if not sub_dir.is_dir():
                continue
            sub_name = sub_dir.name.lower()
            if sub_name not in _SUBFOLDERS:
                print(f"  [{sku_dir.name}/{sub_dir.name}]  Unrecognised subfolder – skipped.")
                continue

            log = rename_subfolder(sub_dir, sku, sub_name, args.dry_run)

            if not log:
                print(f"  [{sku_dir.name}/Images/{sub_dir.name}]  No image files found.")
                continue

            for entry in log:
                status = entry["status"]
                print(f"  [{sku_dir.name}/Images/{sub_dir.name}]  {status}: '{entry['old']}' → '{entry['new']}'")

                if "RENAMED" in status or "DRY RUN" in status:
                    total_renamed += 1
                elif "SKIPPED" in status:
                    total_skipped += 1
                elif "CONFLICT" in status:
                    total_conflicts += 1

    print()
    print("─" * 60)
    action = "Would rename" if args.dry_run else "Renamed"
    print(f"{action}   : {total_renamed} file(s)")
    print(f"Already OK : {total_skipped} file(s)")
    print(f"Conflicts  : {total_conflicts} file(s) (manual fix needed)")


if __name__ == "__main__":
    main()

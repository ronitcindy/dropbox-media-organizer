#!/usr/bin/env python3
"""
step2_rename.py  –  Rename files in each SKU folder's Images/ subfolder
                    to "<SKU> (1).ext", "<SKU> (2).ext", etc.
                    Files are sorted alphabetically before numbering.

Usage:
    python3 step2_rename.py /path/to/"Product Media" --dry-run
    python3 step2_rename.py /path/to/"Product Media"
"""

import re
import sys
import argparse
from pathlib import Path


_SKU_RE = re.compile(r'^(\d+)')


def extract_sku_from_folder(folder_name: str) -> str | None:
    """Extract the SKU from a folder name like '0851 - Product Name' -> '0851'.
    Leading zeros are kept so names match step4_rename.py ('0851_packshots_1.jpg')."""
    m = _SKU_RE.match(folder_name)
    return m.group(1) if m else None


def rename_images(images_dir: Path, sku: str, dry_run: bool) -> int:
    # Skip hidden files such as .DS_Store
    files = sorted(f for f in images_dir.iterdir() if f.is_file() and not f.name.startswith("."))
    if not files:
        return 0

    plan = []
    for i, f in enumerate(files, start=1):
        new_name = f"{sku} ({i}){f.suffix.lower()}"
        plan.append((f, f.parent / new_name))

    for src, dst in plan:
        print(f"  {src.name}  →  {dst.name}")

    if not dry_run:
        two_phase_rename(plan)

    return len(plan)


def two_phase_rename(plan: list[tuple[Path, Path]]) -> None:
    """Rename every file to a unique temporary name first, then to its final
    name. Renaming directly could overwrite a file whose current name is
    another file's target (e.g. an existing '818 (2).jpg')."""
    temps = []
    for n, (src, dst) in enumerate(plan):
        tmp = src.parent / f".__renaming_{n}{src.suffix}"
        src.rename(tmp)
        temps.append((tmp, dst))
    for tmp, dst in temps:
        tmp.rename(dst)


def main():
    parser = argparse.ArgumentParser(
        description="Rename files in each SKU Images/ folder to '<SKU> (N).ext'."
    )
    parser.add_argument("product_media", help='Path to the "Product Media" folder')
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview without renaming anything")
    args = parser.parse_args()

    product_media = Path(args.product_media).expanduser().resolve()
    if not product_media.is_dir():
        print(f"Error: '{product_media}' is not a directory.")
        sys.exit(1)

    print(f"Product Media : {product_media}")
    print(f"Mode          : {'DRY RUN' if args.dry_run else 'LIVE'}")
    print()

    total_renamed = 0

    for sku_dir in sorted(product_media.iterdir()):
        if not sku_dir.is_dir() or sku_dir.name.startswith("_"):
            continue
        sku = extract_sku_from_folder(sku_dir.name)
        if not sku:
            continue
        images_dir = sku_dir / "Images"
        if not images_dir.is_dir():
            continue

        print(f"[{sku_dir.name}]")
        count = rename_images(images_dir, sku, args.dry_run)
        if count == 0:
            print(f"  (no files)")
        total_renamed += count

    print()
    print("=" * 60)
    print(f"Files renamed : {total_renamed}")
    if args.dry_run:
        print()
        print("DRY RUN — no files were renamed.")


if __name__ == "__main__":
    main()

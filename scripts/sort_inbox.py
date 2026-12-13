#!/usr/bin/env python3
"""
sort_inbox.py  –  Move files from _INBOX into SKU folders inside Product Media.
                  Files land in: <SKU folder>/Images/
                  Missing SKU folders are created with the standard subfolder structure.

Usage:
    python3 sort_inbox.py /path/to/"Product Media" --skus skus.txt --dry-run
    python3 sort_inbox.py /path/to/"Product Media" --skus skus.txt
"""

import re
import sys
import shutil
import argparse
from pathlib import Path

# ---------------------------------------------------------------------------
# Known SKUs
# ---------------------------------------------------------------------------
# Loaded from a plain-text file (one SKU per line, # for comments) so the
# list can be updated without touching the code. See skus.example.txt.
KNOWN_SKUS: set = set()

def normalize_sku(sku: str) -> str:
    """'0818' and '818' are the same SKU: drop leading zeros."""
    return str(int(sku))

def load_skus(path: Path) -> set:
    skus = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            skus.add(normalize_sku(line))
    return skus

# ---------------------------------------------------------------------------
# SKU extraction
# ---------------------------------------------------------------------------
_UUID_RE = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', re.I)
_NUM_RE  = re.compile(r'(?<!\d)(\d+)(?!\d)')

# Sizes and dimensions are never SKUs: 350ml, 350 ml, 50g, 100%, 1500x1736.
# No "l" (litres): in real file names "846L" means "846 Lifestyle", not a size.
_SIZE_RE = re.compile(
    r'\d+(?:[.,]\d+)?\s?(?:ml|g|kg|oz|px|cm|mm|%)(?![a-z])'
    r'|\d+x\d+',
    re.I,
)

def numbers_in(filename: str) -> list[str]:
    """All whole numbers in a file name, leading zeros dropped. UUIDs, sizes
    and dimensions are removed first, because they are never SKUs."""
    stem = _UUID_RE.sub('', Path(filename).stem)
    stem = _SIZE_RE.sub(' ', stem)
    return [normalize_sku(n) for n in _NUM_RE.findall(stem)]

def one_edit_apart(a: str, b: str) -> bool:
    """True if a and b differ by exactly one digit: changed, added or removed
    (e.g. 1059 vs 1050, 8211 vs 821, 869 vs 8699). Only compares digits, so it
    doesn't know which numbers are SKUs: near_miss_skus only calls it for
    numbers that are NOT on the SKU list."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    shorter, longer = sorted((a, b), key=len)
    return any(longer[:i] + longer[i + 1:] == shorter for i in range(len(longer)))

def near_miss_skus(filename: str) -> list[tuple[str, str]]:
    """Numbers in the name that are NOT on the SKU list but are one typo away
    from a SKU that is, as (number, known_sku) pairs. Each one is either a
    typo or a real SKU missing from skus.txt, so a person should check it."""
    misses = []
    for n in dict.fromkeys(numbers_in(filename)):
        # 3-6 digits: SKUs are 3-5 digits, plus one for an extra-digit typo.
        # Shorter numbers are copy counters like "(10)", not SKUs.
        if n in KNOWN_SKUS or not 3 <= len(n) <= 6:
            continue
        for sku in sorted(KNOWN_SKUS):
            if one_edit_apart(n, sku):
                misses.append((n, sku))
    return misses

def sizes_matching_skus(filename: str) -> list[tuple[str, str]]:
    """Sizes in the name whose number is a known SKU, as (size, sku) pairs,
    e.g. ('1050ml', '1050'). Sizes are never matched as SKUs, but this one
    may be a typo, so a person should check it."""
    stem = _UUID_RE.sub('', Path(filename).stem)
    found = []
    for m in _SIZE_RE.finditer(stem):
        for n in _NUM_RE.findall(m.group()):
            if normalize_sku(n) in KNOWN_SKUS:
                found.append((m.group(), normalize_sku(n)))
    return list(dict.fromkeys(found))

def extract_sku(filename: str):
    """Return the one known SKU found in a file name, or None if there is
    no match, more than one, or a number one typo away from a known SKU
    (all of these stay in the inbox for a person to check)."""
    matches = [n for n in numbers_in(filename) if n in KNOWN_SKUS]
    unique = list(dict.fromkeys(matches))
    if len(unique) == 1 and not near_miss_skus(filename):
        return unique[0]
    return None

# ---------------------------------------------------------------------------
# Folder helpers
# ---------------------------------------------------------------------------

def sku_folder_prefix(sku: str) -> str:
    return sku.zfill(4)

_FOLDER_SKU_RE = re.compile(r'^(\d+)')

def find_sku_folder(product_media: Path, sku: str) -> Path | None:
    """Find the folder whose leading number is exactly this SKU, so SKU 1050
    never matches a '10501 - ...' folder."""
    for folder in product_media.iterdir():
        m = _FOLDER_SKU_RE.match(folder.name)
        if folder.is_dir() and m and normalize_sku(m.group(1)) == normalize_sku(sku):
            return folder
    return None

def create_sku_folder(product_media: Path, sku: str, name: str, dry_run: bool) -> Path:
    prefix      = sku_folder_prefix(sku)
    folder_name = f"{prefix} - {name}" if name else prefix
    sku_dir     = product_media / folder_name
    subfolders  = [
        sku_dir / "Images" / "Lifestyle",
        sku_dir / "Images" / "Packshots",
        sku_dir / "Images" / "Texture",
        sku_dir / "Videos",
    ]
    print(f"  [CREATE]  {sku_dir.name}/")
    if not dry_run:
        for sub in subfolders:
            sub.mkdir(parents=True, exist_ok=True)
    return sku_dir

def ask_product_name(sku: str) -> str:
    """Ask for a product name until it's a valid folder name.
    Returns '' if the user presses Enter to skip this SKU."""
    prefix = sku_folder_prefix(sku)
    while True:
        name = input(f"  SKU {sku} -> folder name after '{prefix} - ' (Enter to skip): ").strip()
        if "/" not in name:
            return name
        # '/' separates folders in a path, so "Day/Night" would create nested folders
        print("    Folder names can't contain '/'. Please try again.")

def safe_move(src: Path, dest_dir: Path, dry_run: bool):
    dest_file = dest_dir / src.name
    if not dry_run:
        if dest_file.exists():
            counter = 1
            while dest_file.exists():
                dest_file = dest_dir / f"{src.stem}_{counter}{src.suffix}"
                counter += 1
        shutil.move(str(src), str(dest_file))

# ---------------------------------------------------------------------------
# Main sorting logic
# ---------------------------------------------------------------------------

def sort_inbox(product_media: Path, dry_run: bool = False) -> None:
    inbox = product_media / "_INBOX (UPLOAD HERE)"
    if not inbox.is_dir():
        print(f"Error: inbox folder not found at:\n  {inbox}")
        sys.exit(1)

    files = [f for f in inbox.iterdir() if f.is_file() and not f.name.startswith(".")]
    if not files:
        print("Inbox is empty, nothing to do.")
        return

    folder_cache = {}
    sorted_count  = 0
    no_sku_count  = 0
    skipped_count = 0
    created_count = 0

    # First pass: collect all SKUs, find which are missing
    skus_in_inbox = sorted({extract_sku(f.name) for f in files} - {None})
    missing_skus  = [s for s in skus_in_inbox if find_sku_folder(product_media, s) is None]
    sku_names     = {}     # sku -> product name
    skipped_skus  = set()  # SKUs the user chose not to create a folder for

    # Prompt for names upfront, before touching anything
    if missing_skus:
        print("=" * 60)
        print(f"MISSING SKU FOLDERS ({len(missing_skus)} to create)")
        print("Enter a product name for each, or press Enter to skip that SKU")
        print("(no folder is created and its files stay in the inbox).")
        print("=" * 60)
        for sku in missing_skus:
            name = ask_product_name(sku)
            if name:
                sku_names[sku] = name
            else:
                skipped_skus.add(sku)

        # Show the full plan and ask for confirmation
        print()
        print("=" * 60)
        print("FOLDERS TO BE CREATED:")
        print("=" * 60)
        for sku in missing_skus:
            if sku in skipped_skus:
                continue
            folder_name = f"{sku_folder_prefix(sku)} - {sku_names[sku]}"
            print(f"  {folder_name}/")
            print(f"    |- Images/Lifestyle/")
            print(f"    |- Images/Packshots/")
            print(f"    |- Images/Texture/")
            print(f"    |- Videos/")
        if skipped_skus:
            print()
            print(f"SKIPPED (files stay in the inbox): {', '.join(sorted(skipped_skus))}")

        print()
        if not dry_run:
            confirm = input("Proceed with creating folders and sorting files? (yes / no): ").strip().lower()
            if confirm not in ("yes", "y"):
                print("Aborted -- nothing was changed.")
                sys.exit(0)
    
    print()
    print("=" * 60)
    print("CREATING MISSING SKU FOLDERS")
    print("=" * 60)

    any_created = False
    for sku in skus_in_inbox:
        if sku in skipped_skus:
            continue
        folder = find_sku_folder(product_media, sku)
        if folder is None:
            folder = create_sku_folder(product_media, sku, sku_names[sku], dry_run)
            created_count += 1
            any_created = True
        folder_cache[sku] = folder

    if not any_created:
        print("  (no new folders)")

    print()
    print("=" * 60)
    print("SORTING FILES")
    print("=" * 60)

    # Second pass: move files into Images/
    for f in sorted(files):
        sku = extract_sku(f.name)

        if sku is None:
            print(f"  [NO SKU]  {f.name}")
            for number, known in near_miss_skus(f.name):
                print(f"            check: {number} is not on the SKU list. Typo of {known}, or a missing SKU?")
            for size, known in sizes_matching_skus(f.name):
                print(f"            check: {size} looks like a size, but {known} is a SKU. Typo, or a SKU?")
            no_sku_count += 1
            continue

        if sku in skipped_skus:
            print(f"  [SKIPPED] {f.name}  (no folder for SKU {sku})")
            skipped_count += 1
            continue

        sku_dir    = folder_cache[sku]
        dest_dir   = sku_dir / "Images"
        if not dry_run:
            dest_dir.mkdir(parents=True, exist_ok=True)

        print(f"  [{sku}]  {f.name}  →  {sku_dir.name}/Images/")
        safe_move(f, dest_dir, dry_run)
        sorted_count += 1

    print()
    print("=" * 60)
    print(f"New folders created : {created_count}")
    print(f"Files sorted        : {sorted_count}")
    print(f"Left in inbox       : {no_sku_count}  (no SKU / ambiguous)")
    print(f"Skipped             : {skipped_count}  (SKU folder not created, left in inbox)")    
    if dry_run:
        print()
        print("DRY RUN — no files were moved, no folders were created.")

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Sort inbox files into SKU/Images folders inside Product Media."
    )
    parser.add_argument("product_media", help='Path to the "Product Media" folder')
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview everything without making any changes")
    parser.add_argument("--skus", default="skus.txt",
                        help="Text file with one known SKU per line (default: skus.txt)")
    args = parser.parse_args()

    skus_path = Path(args.skus).expanduser()
    if not skus_path.is_file():
        print(f"Error: SKU list not found at '{skus_path}'. Copy skus.example.txt to skus.txt and edit it.")
        sys.exit(1)
    KNOWN_SKUS.update(load_skus(skus_path))

    product_media = Path(args.product_media).expanduser().resolve()
    if not product_media.is_dir():
        print(f"Error: '{product_media}' is not a directory.")
        sys.exit(1)

    print(f"Product Media : {product_media}")
    print(f"Known SKUs    : {len(KNOWN_SKUS)}")
    print(f"Mode          : {'DRY RUN' if args.dry_run else 'LIVE'}")
    print()

    sort_inbox(product_media, dry_run=args.dry_run)

if __name__ == "__main__":
    main()

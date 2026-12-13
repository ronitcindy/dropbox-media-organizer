#!/usr/bin/env python3
"""
make_demo.py  –  Build a fake "Product Media" folder with a messy inbox,
                 so the pipeline can be tried without real company files.

Usage:
    python3 demo/make_demo.py
    -> creates demo/Product Media/ with ~25 sample files in the inbox
"""

import hashlib
import io
import shutil
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).parent / "Product Media"
INBOX = ROOT / "_INBOX (UPLOAD HERE)"

# File names modelled on what a real team uploads: mixed formats, browser
# "(1)" copies, photographer credits, CDN UUIDs, product names, typos.
SAMPLE_FILES = {
    "101.jpg": b"img-101-a",
    "101 (1).jpg": b"img-101-a",                 # exact duplicate of 101.jpg
    "101_2.png": b"img-101-b",
    "101 - Hydrating Day Cream.JPG": b"img-101-c",
    "101_Hydrating-Day-Cream_square_1d7075aa-4483-4fb2-b6ec-77a169c40ce1.webp": b"img-101-d",
    "SKU 101 photographer credit.jpeg": b"img-101-e",
    "102.png": b"img-102-a",
    "102_Main_4_5.webp": b"img-102-b",
    "102 (2) (1).jpg": b"img-102-c",
    "102 (2) (2).jpg": b"img-102-c",             # duplicate
    "Body Butter 102 lifestyle.jpg": b"img-102-d",
    "103.jpg": b"img-103-a",
    "103_3.jpeg": b"img-103-b",
    "_0124_103_Gentle-Cleanser_square.png": b"img-103-c",
    "1050 - Gift Set 350ml.jpg": b"img-1050-a",  # 350 is NOT a SKU -> still matches 1050
    "1050.png": b"img-1050-b",
    "101 102 combo shot.png": b"img-combo",      # two SKUs -> left for manual review
    "pexels-stock-photo-99820571.jpg": b"img-stock",  # no SKU -> left in inbox
    "4914c29c59291690e793cf31e8676c40.jpg": b"img-hash",
        # Edge cases for the matcher fixes
    "0103_packshots_1.jpg": b"img-103-d",              # zero-padded SKU -> 103
    "102 Body Butter 101ml.jpg": b"img-102-e",         # 101ml is a size -> 102 only
    "1050 - Gift Set 1011x1059px.jpg": b"img-1050-c",  # dimensions ignored -> 1050
    "1059.jpg": b"img-typo",                           # one typo from 1050 -> flagged, left in inbox
    "103 1022 combo.jpg": b"img-103-typo",             # 103 + near-miss 1022 -> flagged, left in inbox
    "1050ml copy.png": b"img-1050-size",               # 1050ml is a size, but 1050 is a SKU -> flagged
}

_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}


def make_image(name: str, label: bytes) -> bytes:
    """A small solid-colour image. The same label always gives the same
    bytes, so duplicates in SAMPLE_FILES really are byte-identical."""
    r, g, b = hashlib.sha256(label).digest()[:3]
    buf = io.BytesIO()
    Image.new("RGB", (400, 500), (r, g, b)).save(buf, _FORMATS[Path(name).suffix.lower()])
    return buf.getvalue()

def main():
    if ROOT.exists():
        shutil.rmtree(ROOT)
    INBOX.mkdir(parents=True)

    # One SKU folder already exists; the others get created by sort_inbox.py
    for sub in ("Images/Lifestyle", "Images/Packshots", "Images/Texture", "Videos"):
        (ROOT / "0101 - Hydrating Day Cream" / sub).mkdir(parents=True)
        # SKU 10501 shares its first digits with 1050; its files must not mix
        (ROOT / "10501 - Travel Kit" / sub).mkdir(parents=True)

    for name, content in SAMPLE_FILES.items():
        (INBOX / name).write_bytes(make_image(name, content))
        
    print(f"Demo library created at: {ROOT}")
    print(f"Inbox files: {len(SAMPLE_FILES)}")
    print()
    print("Try:")
    print(f'  python3 scripts/sort_inbox.py "{ROOT}" --skus skus.example.txt --dry-run')


if __name__ == "__main__":
    main()

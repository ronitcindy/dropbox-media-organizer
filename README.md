# Dropbox Media Library Organizer

Python command-line tools that turned a skincare company's messy shared Dropbox into a clean, consistent product-media library, with one folder per SKU, standard subfolders and predictable file names.

## The problem

Product images had piled up for years in shared folders, uploaded by designers, photographers, the marketing team and e-commerce exports. The same product could appear as `818.jpg`, `818 (4) (2).jpg`, `818 - Advanced Regenerating Firming Cream.JPG`, `_0120_818_...-square.png` or `818_72a0086e-5d21-4ecd-....jpg`. It came in five formats, with photographer credits in Hebrew and English, and many exact duplicates. Finding "the current packshot for SKU 818" meant scrolling through dozens of near-identical files.

## The solution

Everyone now drops files into a single `_INBOX` folder, and a staged pipeline does the rest:

```
 _INBOX (UPLOAD HERE)/                         Product Media/
 ├── 818 (4) (2).jpg                           ├── 0818 - Advanced Regenerating Firming Cream/
 ├── 818 - Advanced Regenerating...JPG   ──►   │   ├── Images/
 ├── _0120_882_Time-Reverse...png              │   │   ├── Packshots/  0818_packshots_1.jpg …
 ├── 882_e90cfb39-185a-....jpg                 │   │   ├── Lifestyle/  0818_lifestyle_1.jpg …
 └── …                                         │   │   └── Texture/
                                               │   └── Videos/
                                               ├── 0882 - Time Reverse Night Facial Serum/
                                               └── _duplicates/
```

| # | Script | What it does |
|---|---|---|
| 0 | `sort_inbox.py` | Finds the SKU in each file name and moves the file to `<SKU folder>/Images/`. Creates any missing SKU folders with the standard subfolder layout, asking for product names and a confirmation before changing anything. Pressing Enter skips a SKU: no folder is created and its files stay in the inbox. |
| 1 | `step1_dedupe.py` | Finds byte-identical files (SHA-256) in each SKU folder and **moves** them to `_duplicates/`. Nothing is deleted. |
| 2 | `step2_rename.py` | Renames images to a uniform `<SKU> (N).ext`, e.g. `0818 (1).jpg`. |
| 3 | `step3_audit.py` | Writes a CSV of every SKU folder and its files, flagging empty ones. The team used it to sort images into Packshots / Lifestyle / Texture. |
| 4 | `step4_rename.py` | Renames categorised images to `<SKU>_<category>_<N>.ext`, e.g. `0818_packshots_1.jpg`. |
| 5 | `step5_audit.py` | Final audit CSV per file: category, size, format and pixel dimensions (Pillow). It shows which products still lack, say, a lifestyle shot. |

## Design decisions

- **Match against a known-SKU list, not "any number".** File names are full of numbers that aren't SKUs: sizes (`350ml`, `500g`), dimensions (`1500x1736px`), export prefixes like `_0124_`, CDN UUIDs. The matcher removes UUIDs, sizes and dimensions, keeps only whole numbers (`101` inside `10101` doesn't count), treats `0818` and `818` as the same SKU, and accepts a file only when **exactly one** known SKU appears. Files for SKU 1050 go only to the `1050` folder, never to a `10501` folder. Anything ambiguous stays in the inbox for a person to check, because a wrong move is worse than no move.
- **Flag likely typos.** A number that isn't on the SKU list but is one digit away from a SKU that is (`8211` vs `821`) may be a typo or a SKU missing from the list. The file stays in the inbox with a hint naming the close SKU. The same happens when a size's number is a real SKU (`1050ml`). The rule is deliberately cautious: it can also hold back a good file whose other number happens to be one digit from a SKU (an export prefix `_0127_` next to SKU `827`), and the hint makes that quick to check.
- **Safety first.** Every script that changes files supports `--dry-run`. Duplicates are moved, never deleted. Name clashes get a suffix instead of overwriting. Folder creation shows the full plan and waits for "yes".
- **Collision-proof renaming.** Renaming in place can overwrite a file whose current name is another file's target. `step2_rename.py` renames everything to temporary names first, then to the final names. A test covers this case. `step4_rename.py` takes a simpler approach: if a target name is already taken, it skips that file and reports a `CONFLICT` instead of overwriting it. Running it again resolves the conflict.
- **Small single-purpose steps** rather than one big script, so each stage can be checked (and the audit CSVs reviewed) before the next one runs.

## Try it

```bash
git clone https://github.com/ronitcindy/dropbox-media-organizer.git
cd dropbox-media-organizer
python3 -m pip install -r requirements.txt

# Build a fake library with a messy inbox
python3 demo/make_demo.py

# Preview, then run.
# sort_inbox asks for a product name for each new SKU (Enter skips that SKU), then for "yes"
python3 scripts/sort_inbox.py "demo/Product Media" --skus skus.example.txt --dry-run
python3 scripts/sort_inbox.py "demo/Product Media" --skus skus.example.txt
python3 scripts/step1_dedupe.py "demo/Product Media"
python3 scripts/step2_rename.py "demo/Product Media"
python3 scripts/step3_audit.py  "demo/Product Media"
# Steps 4-5 run after the team has sorted images into Packshots / Lifestyle / Texture.
# To simulate that in the demo:
mv "demo/Product Media/0101 - Hydrating Day Cream/Images/"*.* "demo/Product Media/0101 - Hydrating Day Cream/Images/Packshots/"
python3 scripts/step4_rename.py "demo/Product Media" --dry-run
python3 scripts/step4_rename.py "demo/Product Media"
python3 scripts/step5_audit.py  "demo/Product Media"

# Run the tests
python3 -m pytest
```

For real use, copy `skus.example.txt` to `skus.txt` and list your SKUs. `skus.txt` is git-ignored.

## Tech

Python 3.10+ · pathlib · argparse · hashlib (SHA-256) · regex · csv · [Pillow](https://python-pillow.org/) · pytest

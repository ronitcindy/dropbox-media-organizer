"""Tests for the core logic: SKU matching and typo checks, folder lookup,
safe renaming, de-duplication and the sorting prompt.

Run with:  pytest
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import sort_inbox      # noqa: E402
import step1_dedupe    # noqa: E402
import step2_rename    # noqa: E402


@pytest.fixture(autouse=True)
def known_skus():
    sort_inbox.KNOWN_SKUS.clear()
    sort_inbox.KNOWN_SKUS.update({"101", "102", "1050"})
    yield
    sort_inbox.KNOWN_SKUS.clear()


# ---- SKU extraction ---------------------------------------------------------

@pytest.mark.parametrize("filename, expected", [
    ("101.jpg", "101"),
    ("101 (1).jpg", "101"),
    ("101 - Hydrating Day Cream.JPG", "101"),
    ("SKU 101 photographer credit.jpeg", "101"),
    ("_0124_102_Cleanser_square.png", "102"),            # leading index number ignored
    ("1050 - Gift Set 350ml.jpg", "1050"),                # 350 is not a known SKU
    ("101_square_1d7075aa-4483-4fb2-b6ec-77a169c40ce1.webp", "101"),  # UUID digits ignored
    ("10101.jpg", None),                                  # 101 inside a longer number is not a match
    ("101 102 combo.png", None),                          # two SKUs -> ambiguous
    ("pexels-stock-99820571.jpg", None),                  # no SKU
    ("0101_packshots_1.jpg", "101"),                      # zero-padded SKU still matches
    ("101 1059.jpg", None),                               # 1059 is one typo from 1050 -> check by hand
    ("Gift Set 101ml.jpg", None),                         # 101ml is a size, not SKU 101
    ("102 Cream 101 ML.jpg", "102"),                      # size with a space, any case
    ("102 1059x1011.jpg", "102"),                         # dimensions ignored, even near-miss numbers
])
def test_extract_sku(filename, expected):
    assert sort_inbox.extract_sku(filename) == expected


# ---- Near-miss SKUs (typos, or SKUs missing from the list) ------------------

@pytest.mark.parametrize("filename, expected", [
    ("1011.jpg", [("1011", "101")]),                      # one digit added
    ("1059.jpg", [("1059", "1050")]),                     # one digit changed
    ("10.jpg", []),                                       # too short to be a SKU
    ("1050 - Gift Set 350ml.jpg", []),                    # 350 isn't close to any SKU
    ("1059ml.jpg", []),                                   # a size, so never a near miss
])
def test_near_miss_skus(filename, expected):
    assert sort_inbox.near_miss_skus(filename) == expected


# ---- Sizes that are also SKUs -----------------------------------------------

@pytest.mark.parametrize("filename, expected", [
    ("1050ml copy.png", [("1050ml", "1050")]),            # size number is a SKU -> flag
    ("Banner 1920x1050.jpg", [("1920x1050", "1050")]),    # same for dimensions
    ("Gift Set 350ml.jpg", []),                           # 350 isn't a SKU -> nothing
])
def test_sizes_matching_skus(filename, expected):
    assert sort_inbox.sizes_matching_skus(filename) == expected
    assert sort_inbox.extract_sku(filename) is None       # sizes are still never matched


# ---- Folder lookup ----------------------------------------------------------

def test_find_sku_folder_needs_exact_sku(tmp_path):
    (tmp_path / "10501 - Other Product").mkdir()
    assert sort_inbox.find_sku_folder(tmp_path, "1050") is None

    (tmp_path / "1050 - Gift Set").mkdir()
    assert sort_inbox.find_sku_folder(tmp_path, "1050").name == "1050 - Gift Set"


# ---- Product-name prompt and sorting ----------------------------------------

def test_product_name_with_slash_is_asked_again(monkeypatch, capsys):
    answers = iter(["Day/Night Cream", "Day-Night Cream"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))

    assert sort_inbox.ask_product_name("102") == "Day-Night Cream"
    assert "can't contain '/'" in capsys.readouterr().out


def test_skipped_sku_gets_no_folder(tmp_path, monkeypatch):
    inbox = tmp_path / "_INBOX (UPLOAD HERE)"
    inbox.mkdir()
    (inbox / "101.jpg").write_bytes(b"a")
    (inbox / "102.jpg").write_bytes(b"b")
    answers = iter(["Day Cream", "", "yes"])   # name 101, skip 102, confirm
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))

    sort_inbox.sort_inbox(tmp_path)

    assert (tmp_path / "0101 - Day Cream" / "Images" / "101.jpg").exists()
    assert not any(p.name.startswith("0102") for p in tmp_path.iterdir())
    assert (inbox / "102.jpg").exists()               # still waiting in the inbox


# ---- De-duplication ---------------------------------------------------------

def test_dedupe_moves_identical_content_only(tmp_path):
    images = tmp_path / "Images"
    dupes = tmp_path / "_duplicates"
    images.mkdir()
    dupes.mkdir()
    (images / "a.jpg").write_bytes(b"same")
    (images / "b.jpg").write_bytes(b"same")         # duplicate of a.jpg
    (images / "c.jpg").write_bytes(b"different")

    kept, moved = step1_dedupe.dedupe_folder(images, dupes, dry_run=False)

    assert (kept, moved) == (2, 1)
    assert sorted(p.name for p in images.iterdir()) == ["a.jpg", "c.jpg"]
    assert [p.name for p in dupes.iterdir()] == ["b.jpg"]


# ---- Safe renaming ----------------------------------------------------------

def test_rename_does_not_overwrite_existing_target(tmp_path):
    # "a.jpg" sorts first and would become "101 (2).jpg"... except a file with
    # that name already exists. A naive rename would silently destroy it.
    (tmp_path / "101 (2).jpg").write_bytes(b"existing")
    (tmp_path / "a.jpg").write_bytes(b"new")

    step2_rename.rename_images(tmp_path, "101", dry_run=False)

    contents = sorted(p.read_bytes() for p in tmp_path.iterdir())
    assert contents == [b"existing", b"new"]          # nothing lost
    assert sorted(p.name for p in tmp_path.iterdir()) == ["101 (1).jpg", "101 (2).jpg"]


def test_rename_skips_hidden_files(tmp_path):
    (tmp_path / ".DS_Store").write_bytes(b"")
    (tmp_path / "photo.png").write_bytes(b"x")

    step2_rename.rename_images(tmp_path, "101", dry_run=False)

    assert (tmp_path / ".DS_Store").exists()
    assert (tmp_path / "101 (1).png").exists()


def test_rename_dry_run_changes_nothing(tmp_path):
    (tmp_path / "photo.png").write_bytes(b"x")
    step2_rename.rename_images(tmp_path, "101", dry_run=True)
    assert [p.name for p in tmp_path.iterdir()] == ["photo.png"]


def test_folder_sku_keeps_leading_zeros():
    # Must match step4's names: '0818 (1).jpg' and '0818_packshots_1.jpg'
    assert step2_rename.extract_sku_from_folder("0818 - Firming Cream") == "0818"
    assert step2_rename.extract_sku_from_folder("10501 - Travel Kit") == "10501"
    assert step2_rename.extract_sku_from_folder("Notes") is None
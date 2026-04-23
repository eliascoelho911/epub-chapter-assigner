#!/usr/bin/env python3
"""
epub_chapter_assigner.py – Rebuild EPUB chapter navigation metadata.

Usage
-----
    python epub_chapter_assigner.py <epub_path> [--detector <name>] [--output <path>]

Arguments
---------
    epub_path           Path to the source EPUB file.
    --detector NAME     Name of the detector module inside detectors/ (without .py).
                        Defaults to "pragmatic_programmer".
    --output PATH       Where to write the fixed EPUB.
                        Defaults to <stem>_fixed.epub next to the source file.
    --dry-run           Print detected chapters/sections without writing a file.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path


def _load_detector(name: str):
    try:
        module = importlib.import_module(f"detectors.{name}")
    except ModuleNotFoundError:
        print(f"[error] Detector module 'detectors/{name}.py' not found.", file=sys.stderr)
        sys.exit(1)

    class_candidates = [
        attr for attr in dir(module)
        if not attr.startswith("_") and isinstance(getattr(module, attr), type)
    ]

    from core.chapter_detector import ChapterDetector
    detector_classes = [
        getattr(module, c) for c in class_candidates
        if issubclass(getattr(module, c), ChapterDetector)
        and getattr(module, c) is not ChapterDetector
    ]

    if not detector_classes:
        print(
            f"[error] No ChapterDetector subclass found in 'detectors/{name}.py'.",
            file=sys.stderr,
        )
        sys.exit(1)

    return detector_classes[0]()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Rebuild EPUB chapter navigation (toc.ncx) from content patterns."
    )
    parser.add_argument("epub_path", type=Path, help="Path to the source EPUB file")
    parser.add_argument(
        "--detector",
        default="pragmatic_programmer",
        help="Detector module name inside detectors/ (default: pragmatic_programmer)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output path for the fixed EPUB (default: <stem>_fixed.epub)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Detect chapters/sections and print them without writing output",
    )
    args = parser.parse_args()

    epub_path: Path = args.epub_path.expanduser().resolve()
    if not epub_path.exists():
        print(f"[error] File not found: {epub_path}", file=sys.stderr)
        sys.exit(1)

    output_path: Path = args.output or epub_path.parent / (epub_path.stem + "_fixed.epub")

    from core.epub_reader import EpubReader
    from core.toc_builder import build_toc_ncx

    detector = _load_detector(args.detector)
    reader = EpubReader(epub_path, detector)

    print(f"[info] Scanning '{epub_path.name}' with detector '{args.detector}'…")
    nav_entries = reader.collect_nav_entries()

    if not nav_entries:
        print("[warn] No chapters detected. Check that the correct detector is selected.")
        sys.exit(0)

    _print_nav_tree(nav_entries)

    if args.dry_run:
        print("\n[info] Dry run – no file written.")
        return

    book_uid = reader.book_uid()
    book_title = reader.book_title()
    toc_ncx = build_toc_ncx(book_uid, book_title, nav_entries)

    reader.write_fixed(nav_entries, toc_ncx, output_path)
    print(f"\n[info] Fixed EPUB written to '{output_path}'")


def _print_nav_tree(nav_entries: list) -> None:
    total_sections = sum(len(e.children) for e in nav_entries)
    print(f"\nDetected {len(nav_entries)} top-level entries, {total_sections} sections:\n")
    for entry in nav_entries:
        anchor = f"#{entry.anchor}" if entry.anchor else ""
        print(f"  [{entry.filename}{anchor}] {entry.title}")
        for child in entry.children:
            child_anchor = f"#{child.anchor}" if child.anchor else ""
            print(f"      [{child.filename}{child_anchor}] {child.title}")


if __name__ == "__main__":
    main()

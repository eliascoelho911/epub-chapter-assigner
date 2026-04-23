# Skill: epub-detector-creator

## Purpose
Create a new `ChapterDetector` implementation for a specific EPUB book inside the
`epub-chapter-assigner` project. Each book with a unique layout needs its own
detector file under `detectors/`.

## When to use
- User wants to process a new EPUB file through `epub_chapter_assigner.py`
- No existing detector matches the book's HTML structure
- User says "create a detector for [BOOK]" or "analyze epub [FILE]"

---

## Project location
```
/home/elias/workspace/epub-chapter-assigner/
├── epub_chapter_assigner.py       # CLI entry point
├── core/
│   ├── models.py                  # NavEntry dataclass
│   ├── chapter_detector.py        # ABC: ChapterDetector
│   ├── epub_reader.py             # EPUB ZIP I/O + spine traversal
│   └── toc_builder.py             # toc.ncx generator
└── detectors/
    ├── pragmatic_programmer.py    # Reference implementation
    └── <new_book>.py              # ← you create this
```

---

## Step-by-step workflow

### 1. Inspect the EPUB structure

```bash
# List all files inside the EPUB (it is a ZIP)
unzip -l "<epub_path>"

# Read the OPF manifest and spine order
unzip -p "<epub_path>" content.opf

# Read the existing toc.ncx (often empty or minimal in broken EPUBs)
unzip -p "<epub_path>" toc.ncx

# Read the stylesheet to understand CSS class meanings
unzip -p "<epub_path>" stylesheet.css
```

### 2. Identify HTML chapter samples

Look at the first 10–20 HTML files in spine order (the spine is listed in content.opf):

```bash
unzip -p "<epub_path>" index_split_000.html
unzip -p "<epub_path>" index_split_001.html
# ... continue until you find a chapter heading
```

Also look for the table of contents page (usually a file with "Sumário" or "Contents"):

```bash
python3 -c "
import zipfile, re
with zipfile.ZipFile('<epub_path>') as z:
    for name in sorted(z.namelist()):
        if name.endswith('.html'):
            c = z.read(name).decode('utf-8')
            if 'Sumário' in c or 'Contents' in c or 'Table of' in c:
                print(name)
                print(c[:2000])
                print()
"
```

### 3. Find the chapter heading pattern

Look for what makes a chapter-start page visually distinct:
- Large font headings: `<h1>`, `<h2>` tags, or `<p>` with CSS classes
- Drop-cap letters (a single large character before the chapter label)
- A label like "Chapter", "Capítulo", "CHAPTER N", etc.

Scan for these patterns across all files:

```bash
python3 -c "
import zipfile, re
from bs4 import BeautifulSoup

with zipfile.ZipFile('<epub_path>') as z:
    for name in sorted(z.namelist()):
        if not name.endswith('.html'):
            continue
        content = z.read(name).decode('utf-8')
        soup = BeautifulSoup(content, 'html.parser')

        # Try headings first
        for tag in soup.find_all(['h1', 'h2', 'h3']):
            print(f'{name}: <{tag.name}> {tag.get_text(strip=True)[:80]}')

        # Try large-font paragraphs (adjust class names to match stylesheet)
        for p in soup.find_all('p'):
            text = p.get_text(strip=True)
            if re.search(r'cap[ií]tulo|chapter|apêndice|appendix', text, re.IGNORECASE):
                print(f'{name}: {str(p)[:200]}')
"
```

### 4. Find the section/sub-chapter heading pattern

Sections within a chapter usually have a number + title:

```bash
python3 -c "
import zipfile, re
from bs4 import BeautifulSoup

with zipfile.ZipFile('<epub_path>') as z:
    for name in sorted(z.namelist()):
        if not name.endswith('.html'):
            continue
        content = z.read(name).decode('utf-8')
        soup = BeautifulSoup(content, 'html.parser')
        for p in soup.find_all('p'):
            text = p.get_text(strip=True)
            # Numbered section: starts with a digit
            if re.match(r'^\d{1,2}[\.\s]', text) and len(text) < 120:
                print(f'{name}: {str(p)[:300]}')
"
```

### 5. Document the patterns found

Before writing code, summarize what you found:

```
Chapter heading:
  - File: index_split_XXX.html
  - HTML pattern: <p class="ABC"><span class="DEF">CHAPTER</span><span class="GHI"> N</span></p>
  - Title is in the next non-empty paragraph

Section heading:
  - HTML pattern: <p class="JKL"><span class="MNO">N</span><span class="PQR">Title</span></p>
  - Number is in the first span, title in the rest
```

### 6. Implement the detector

Create `detectors/<book_slug>.py`:

```python
"""
Detector for: <Book Title> – <Author> (<Publisher>, <Year>)

Layout patterns
---------------
<Describe each pattern found in step 5>
"""
from __future__ import annotations

import re
from bs4 import BeautifulSoup, Tag
from core.chapter_detector import ChapterDetector
from core.models import NavEntry


class <BookSlug>Detector(ChapterDetector):
    """Concrete detector for <Book Title>."""

    def _detect(self, filename: str, soup: BeautifulSoup) -> list[NavEntry]:
        entries: list[NavEntry] = []
        paragraphs = soup.find_all("p")          # or soup.find_all(["h1","h2","p"])
        i = 0
        while i < len(paragraphs):
            p = paragraphs[i]

            chapter = self._try_chapter(p, paragraphs, i, filename)
            if chapter:
                entries.append(chapter)
                i += 1
                continue

            section = self._try_section(p, filename)
            if section:
                entries.append(section)
                i += 1
                continue

            i += 1
        return entries

    def _try_chapter(self, p, paragraphs, idx, filename) -> NavEntry | None:
        # <<< implement pattern matching here >>>
        # Return NavEntry(title=..., filename=filename, anchor=..., level=1)
        # or None if this paragraph is not a chapter heading
        pass

    def _try_section(self, p, filename) -> NavEntry | None:
        # <<< implement pattern matching here >>>
        # Return NavEntry(title=..., filename=filename, anchor=..., level=2)
        # or None if this paragraph is not a section heading
        pass
```

**Rules:**
- Always return `level=1` for chapters/appendices/major top-level entries
- Always return `level=2` for numbered sections / sub-chapters
- The `anchor` should be the `id` attribute of the first page marker on that page
  (typically `id="page_N"` or a nearby element)
- The `_detect` method must return a **flat** list — nesting is done by `EpubReader`
- Never raise exceptions; use defensive checks and return `None` on mismatch

### 7. Test with dry-run

```bash
cd /home/elias/workspace/epub-chapter-assigner
python3 epub_chapter_assigner.py "<epub_path>" --detector <book_slug> --dry-run
```

Expected output shows a two-level tree:
```
Detected N top-level entries, M sections:

  [index_split_019.html#page_23] Capítulo 1 – Title
      [index_split_020.html#page_24] 1. Section One
      ...
```

If sections appear at the top level (not indented), the level is not set to 2.
If no entries appear, the pattern matching needs adjustment.

### 8. Generate the fixed EPUB

```bash
python3 epub_chapter_assigner.py "<epub_path>" --detector <book_slug>
```

The output file will be `<original_stem>_fixed.epub`.

---

## Reference implementation

See `detectors/pragmatic_programmer.py` for a complete, working example with:
- Drop-cap + spaced label pattern (`calibre16` + `calibre19`) for chapters
- Numbered section pattern (`calibre7` + `calibre27` + `calibre19`)
- Standalone back-matter heading (Índice)
- Multi-span title concatenation
- Title-case normalization

---

## NavEntry contract

```python
@dataclass
class NavEntry:
    title: str          # human-readable label for the TOC
    filename: str       # bare filename, e.g. "index_split_019.html"
    anchor: str | None  # page anchor id, e.g. "page_23"  (None is valid)
    level: int          # 1 = chapter/appendix, 2 = numbered section
    children: list[NavEntry]  # filled by EpubReader, not by the detector
```

The `anchor` is used to build `content src="filename#anchor"` in toc.ncx. 
If `None`, the link points to the top of the file.

"""
Detector for:
  Andrew Hunt & David Thomas – O Programador Pragmático
  Bookman (2010) – Calibre PDF-to-EPUB conversion

Layout patterns
---------------
This EPUB was produced by converting a PDF with Calibre.  All layout information
is carried through CSS class names applied to <p> tags; there are no semantic
<h1>/<h2> elements.  The relevant classes (from stylesheet.css) are:

  calibre7   – font-size: 2em  – used for chapter/appendix numbers and titles
  calibre16  – font-size: 1.67em – the drop-cap letter starting CAPÍTULO/APÊNDICE
  calibre19  – font-size: 1.29em – section labels, chapter label text
  calibre27  – font-weight: bold – bold wrapper inside calibre7 for section numbers

Chapter / Appendix heading  (two consecutive paragraphs)
─────────────────────────────────────────────────────────
  <p class="calibre12">
    <span class="calibre16">C</span>          ← or "A" for APÊNDICE
    <span class="calibre19">A P Í T U L O</span>   ← or "P Ê N D I C E"
    <span class="calibre7"> 1</span>
  </p>
  <p class="calibre1"> </p>
  <p class="calibre12">
    <span class="calibre7">Chapter Title</span>
  </p>

Numbered section heading  (single paragraph)
─────────────────────────────────────────────
  <p class="calibre13">
    <span class="calibre7"><b class="calibre27">  1</b></span>
    <span class="calibre19"> SECTION </span>
    <span class="calibre19">TITLE</span>         ← may span multiple calibre19 spans
  </p>

Índice (book index, back-matter)
─────────────────────────────────
  <p class="calibre12">
    <span class="calibre7">Índice</span>
  </p>
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

from core.chapter_detector import ChapterDetector
from core.models import NavEntry


_CAPITULO_LABEL = re.compile(r"A\s*P\s*[IÍ]\s*T\s*U\s*L\s*O", re.IGNORECASE)
_APENDICE_LABEL = re.compile(r"P\s*[EÊ]\s*N\s*D\s*I\s*C\s*E", re.IGNORECASE)


class PragmaticProgrammerDetector(ChapterDetector):
    """
    Concrete detector for the Calibre PDF-to-EPUB conversion of
    "O Programador Pragmático" (Bookman, 2010).
    """

    def _detect(self, filename: str, soup: BeautifulSoup) -> list[NavEntry]:
        paragraphs = soup.find_all("p")
        entries: list[NavEntry] = []
        i = 0

        while i < len(paragraphs):
            p = paragraphs[i]

            chapter_entry = self._try_chapter_heading(p, paragraphs, i, filename)
            if chapter_entry is not None:
                entries.append(chapter_entry)
                i += 1
                continue

            section_entry = self._try_section_heading(p, filename)
            if section_entry is not None:
                entries.append(section_entry)
                i += 1
                continue

            index_entry = self._try_index_heading(p, filename)
            if index_entry is not None:
                entries.append(index_entry)
                i += 1
                continue

            i += 1

        return entries

    # ------------------------------------------------------------------
    # Chapter / Appendix detection
    # ------------------------------------------------------------------

    def _try_chapter_heading(
        self,
        p: Tag,
        paragraphs: list[Tag],
        idx: int,
        filename: str,
    ) -> NavEntry | None:
        """
        Detect a two-paragraph chapter/appendix heading block.

        The first paragraph must contain both a calibre16 span (drop-cap) and a
        calibre19 span whose text matches the CAPÍTULO or APÊNDICE pattern.
        """
        drop_cap_span = p.find("span", class_="calibre16")
        if drop_cap_span is None:
            return None

        label_span = p.find("span", class_="calibre19")
        if label_span is None:
            return None

        label_text = label_span.get_text()
        is_chapter = bool(_CAPITULO_LABEL.search(label_text))
        is_appendix = bool(_APENDICE_LABEL.search(label_text))

        if not is_chapter and not is_appendix:
            return None

        number_span = p.find("span", class_="calibre7")
        number_text = number_span.get_text(strip=True) if number_span else ""

        title_text = self._find_chapter_title(paragraphs, idx)
        if is_chapter:
            full_title = f"Capítulo {number_text} – {title_text}" if title_text else f"Capítulo {number_text}"
        else:
            full_title = f"Apêndice {number_text} – {title_text}" if title_text else f"Apêndice {number_text}"

        anchor = p.get("id") or _first_page_anchor(p)

        return NavEntry(
            title=full_title,
            filename=filename,
            anchor=anchor,
            level=1,
        )

    def _find_chapter_title(self, paragraphs: list[Tag], chapter_p_idx: int) -> str:
        """
        The chapter title appears in the second non-blank paragraph after the
        CAPÍTULO/APÊNDICE header paragraph.  It contains a calibre7 span.
        """
        for j in range(chapter_p_idx + 1, min(chapter_p_idx + 5, len(paragraphs))):
            candidate = paragraphs[j]
            span = candidate.find("span", class_="calibre7")
            if span:
                text = span.get_text(strip=True)
                if text and not re.match(r"^[\d\s]+$", text):
                    return text
        return ""

    # ------------------------------------------------------------------
    # Numbered section detection
    # ------------------------------------------------------------------

    def _try_section_heading(self, p: Tag, filename: str) -> NavEntry | None:
        """
        Detect a numbered section heading.

        Must have a calibre7 → calibre27 span (the section number) followed by
        one or more calibre19 spans (the section title).
        """
        number_span = p.find("span", class_="calibre7")
        if number_span is None:
            return None

        bold_span = number_span.find("span", class_="calibre27") or number_span.find("b", class_="calibre27")
        if bold_span is None:
            return None

        number_text = bold_span.get_text(strip=True)
        if not number_text.isdigit():
            return None

        title_parts = [
            span.get_text(strip=True)
            for span in p.find_all("span", class_="calibre19")
        ]
        title = " ".join(part for part in title_parts if part).strip()
        if not title:
            return None

        title = _normalize_title(title)
        anchor = p.get("id") or _first_page_anchor(p)

        return NavEntry(
            title=f"{number_text}. {title}",
            filename=filename,
            anchor=anchor,
            level=2,
        )

    # ------------------------------------------------------------------
    # Índice (back matter) detection
    # ------------------------------------------------------------------

    def _try_index_heading(self, p: Tag, filename: str) -> NavEntry | None:
        """
        Detect the standalone "Índice" heading (book index at the end).

        Must be a calibre7 span whose only text is "Índice" and does NOT
        contain a calibre27 descendant (which would make it a section number).
        """
        calibre7_spans = p.find_all("span", class_="calibre7")
        if len(calibre7_spans) != 1:
            return None

        span = calibre7_spans[0]
        if span.find("span", class_="calibre27") or span.find("b", class_="calibre27"):
            return None

        text = span.get_text(strip=True)
        if text.lower() != "índice":
            return None

        anchor = p.get("id") or _first_page_anchor(p)
        return NavEntry(title="Índice", filename=filename, anchor=anchor, level=1)


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def _first_page_anchor(tag: Tag) -> str | None:
    """Return the id of the nearest preceding page marker, if any."""
    page_tag = tag.find(id=re.compile(r"^page_\d+$"))
    if page_tag:
        return page_tag.get("id")
    sibling = tag.find_previous(id=re.compile(r"^page_\d+$"))
    if sibling:
        return sibling.get("id")
    return None


def _normalize_title(text: str) -> str:
    """Convert ALL-CAPS title to Title Case."""
    if text == text.upper():
        return text.title()
    return text

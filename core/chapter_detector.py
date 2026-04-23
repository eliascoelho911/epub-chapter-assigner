from __future__ import annotations

from abc import ABC, abstractmethod

from bs4 import BeautifulSoup

from core.models import NavEntry


class ChapterDetector(ABC):
    """
    Contract for detecting chapter and section boundaries inside EPUB HTML files.

    Each book that follows a specific layout (e.g. a Calibre PDF-to-EPUB export)
    must provide its own concrete subclass.  The subclass only needs to know how
    to inspect a single HTML file; orchestration over the full spine is done by
    EpubReader.
    """

    def detect(self, filename: str, html_content: str) -> list[NavEntry]:
        """
        Return all NavEntry objects found in *one* HTML file, in document order.

        Level 1 entries (chapters/appendices/special sections) must be returned
        with their level-2 children already nested inside ``NavEntry.children``.
        """
        soup = BeautifulSoup(html_content, "html.parser")
        return self._detect(filename, soup)

    @abstractmethod
    def _detect(self, filename: str, soup: BeautifulSoup) -> list[NavEntry]:
        """
        Implement the detection logic for a specific book layout.

        Args:
            filename: The bare filename of the HTML file (e.g. "index_split_019.html").
            soup:     Parsed document ready for querying.

        Returns:
            A list of NavEntry objects (level 1 entries with nested level 2 children).
        """

from __future__ import annotations

from xml.etree import ElementTree as ET

from core.models import NavEntry


_NCX_NS = "http://www.daisy.org/z3986/2005/ncx/"
ET.register_namespace("", _NCX_NS)


def build_toc_ncx(book_uid: str, book_title: str, nav_entries: list[NavEntry]) -> str:
    """
    Generate a complete toc.ncx XML string from a flat list of level-1
    NavEntry objects (each carrying its level-2 children).

    Args:
        book_uid:    The unique identifier of the book (from content.opf).
        book_title:  Human-readable book title.
        nav_entries: Top-level nav entries produced by the detector.

    Returns:
        A UTF-8 encoded XML string ready to be stored as toc.ncx.
    """
    root = ET.Element(f"{{{_NCX_NS}}}ncx", version="2005-1", attrib={"xml:lang": "pt"})

    head = ET.SubElement(root, f"{{{_NCX_NS}}}head")
    _meta(head, "dtb:uid", book_uid)
    _meta(head, "dtb:depth", str(_compute_depth(nav_entries)))
    _meta(head, "dtb:totalPageCount", "0")
    _meta(head, "dtb:maxPageNumber", "0")

    doc_title = ET.SubElement(root, f"{{{_NCX_NS}}}docTitle")
    ET.SubElement(doc_title, f"{{{_NCX_NS}}}text").text = book_title

    nav_map = ET.SubElement(root, f"{{{_NCX_NS}}}navMap")

    counter = _Counter()
    for entry in nav_entries:
        _append_nav_point(nav_map, entry, counter)

    ET.indent(root, space="  ")
    return '<?xml version=\'1.0\' encoding=\'utf-8\'?>\n' + ET.tostring(root, encoding="unicode")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

class _Counter:
    def __init__(self) -> None:
        self._value = 0

    def next(self) -> int:
        self._value += 1
        return self._value


def _meta(parent: ET.Element, name: str, content: str) -> None:
    ET.SubElement(parent, f"{{{_NCX_NS}}}meta", name=name, content=content)


def _append_nav_point(parent: ET.Element, entry: NavEntry, counter: _Counter) -> None:
    nav_point = ET.SubElement(
        parent,
        f"{{{_NCX_NS}}}navPoint",
        id=f"nav_{counter.next()}",
        playOrder=str(counter._value),
    )

    label = ET.SubElement(nav_point, f"{{{_NCX_NS}}}navLabel")
    ET.SubElement(label, f"{{{_NCX_NS}}}text").text = entry.title

    src = entry.filename
    if entry.anchor:
        src = f"{src}#{entry.anchor}"
    ET.SubElement(nav_point, f"{{{_NCX_NS}}}content", src=src)

    for child in entry.children:
        _append_nav_point(nav_point, child, counter)


def _compute_depth(entries: list[NavEntry]) -> int:
    if not entries:
        return 1
    has_children = any(e.children for e in entries)
    return 2 if has_children else 1

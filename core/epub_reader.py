from __future__ import annotations

import shutil
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from core.chapter_detector import ChapterDetector
from core.models import NavEntry


_OPF_NS = "http://www.idpf.org/2007/opf"
_DC_NS = "http://purl.org/dc/elements/1.1/"

ET.register_namespace("", _OPF_NS)
ET.register_namespace("dc", _DC_NS)
ET.register_namespace("opf", _OPF_NS)
ET.register_namespace("dcterms", "http://purl.org/dc/terms/")
ET.register_namespace("xsi", "http://www.w3.org/2001/XMLSchema-instance")
ET.register_namespace("calibre", "http://calibre.kovidgoyal.net/2009/metadata")


class EpubReader:
    """
    Opens an EPUB file, drives chapter detection over the full spine, and writes
    a corrected EPUB with a rebuilt toc.ncx.
    """

    def __init__(self, epub_path: Path, detector: ChapterDetector) -> None:
        self._epub_path = epub_path
        self._detector = detector

    def collect_nav_entries(self) -> list[NavEntry]:
        """
        Iterate over spine items in document order, collect all detected entries,
        and nest level-2 entries under the most-recently-seen level-1 entry.

        Nesting across file boundaries is intentional: a chapter header and its
        numbered sections live in different HTML files because the original PDF
        was split at page boundaries.
        """
        top_level: list[NavEntry] = []
        current_chapter: NavEntry | None = None

        with zipfile.ZipFile(self._epub_path) as zf:
            opf_path = self._find_opf_path(zf)
            opf_content = zf.read(opf_path).decode("utf-8")
            spine_filenames = self._parse_spine(opf_content)

            for filename in spine_filenames:
                try:
                    html_content = zf.read(filename).decode("utf-8")
                except KeyError:
                    continue

                detected = self._detector.detect(filename, html_content)

                for entry in detected:
                    if entry.level == 1:
                        top_level.append(entry)
                        current_chapter = entry
                    else:
                        if current_chapter is not None:
                            current_chapter.children.append(entry)
                        else:
                            top_level.append(entry)

        return top_level

    def book_uid(self) -> str:
        with zipfile.ZipFile(self._epub_path) as zf:
            opf_path = self._find_opf_path(zf)
            opf_content = zf.read(opf_path).decode("utf-8")
            root = ET.fromstring(opf_content)
            uid_id = root.get("unique-identifier", "uuid_id")
            ns = {"dc": _DC_NS, "opf": _OPF_NS, "": _OPF_NS}
            meta = root.find(f".//{{{_OPF_NS}}}metadata")
            if meta is None:
                return "unknown"
            for child in meta:
                if child.get("id") == uid_id:
                    return child.text or "unknown"
            return "unknown"

    def book_title(self) -> str:
        with zipfile.ZipFile(self._epub_path) as zf:
            opf_path = self._find_opf_path(zf)
            opf_content = zf.read(opf_path).decode("utf-8")
            root = ET.fromstring(opf_content)
            title_el = root.find(f".//{{{_DC_NS}}}title")
            return title_el.text if title_el is not None and title_el.text else "Unknown"

    def write_fixed(self, nav_entries: list[NavEntry], toc_ncx: str, output_path: Path) -> None:
        """
        Copy the original EPUB, replacing toc.ncx with the rebuilt version.
        """
        if output_path.exists():
            output_path.unlink()

        with zipfile.ZipFile(self._epub_path, "r") as src, \
             zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as dst:

            for item in src.infolist():
                if item.filename == "mimetype":
                    dst.writestr(item, src.read(item.filename), compress_type=zipfile.ZIP_STORED)
                elif item.filename == "toc.ncx":
                    dst.writestr(item, toc_ncx.encode("utf-8"))
                else:
                    dst.writestr(item, src.read(item.filename))

    def _find_opf_path(self, zf: zipfile.ZipFile) -> str:
        container_xml = zf.read("META-INF/container.xml").decode("utf-8")
        root = ET.fromstring(container_xml)
        ns = {"cn": "urn:oasis:names:tc:opendocument:xmlns:container"}
        rootfile = root.find(".//cn:rootfile", ns)
        if rootfile is None:
            rootfile = root.find(".//{urn:oasis:names:tc:opendocument:xmlns:container}rootfile")
        if rootfile is not None:
            return rootfile.get("full-path", "content.opf")
        return "content.opf"

    def _parse_spine(self, opf_content: str) -> list[str]:
        root = ET.fromstring(opf_content)

        manifest: dict[str, str] = {}
        for item in root.findall(f".//{{{_OPF_NS}}}item"):
            item_id = item.get("id", "")
            href = item.get("href", "")
            manifest[item_id] = href

        spine_filenames: list[str] = []
        for itemref in root.findall(f".//{{{_OPF_NS}}}itemref"):
            idref = itemref.get("idref", "")
            if idref in manifest:
                spine_filenames.append(manifest[idref])

        return spine_filenames

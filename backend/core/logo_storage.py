"""Validates and stores link logos (PNG or SVG).

SVG files can contain JavaScript. Uploaded SVGs are therefore parsed and rejected
if they contain scripts, event handlers or external references.
"""

import re
import uuid
from pathlib import Path
from typing import Literal
from xml.etree.ElementTree import Element, ParseError

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring

MAX_LOGO_BYTES = 512 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
FORBIDDEN_SVG_ELEMENTS = {"script", "foreignobject"}
LOGO_FILENAME_PATTERN = re.compile(r"[0-9a-f-]{36}\.(png|svg)")

LogoType = Literal["png", "svg"]


class LogoError(Exception):
    """Base class for rejected uploads."""


class LogoTooLargeError(LogoError):
    pass


class UnsupportedLogoTypeError(LogoError):
    pass


class UnsafeSvgError(LogoError):
    pass


def detect_logo_type(content: bytes) -> LogoType:
    """Decide by content, not by file name, whether this is a PNG or an SVG."""
    if content.startswith(PNG_SIGNATURE):
        return "png"
    try:
        root = fromstring(content, forbid_dtd=True)
    except (ParseError, DefusedXmlException, ValueError) as error:
        raise UnsupportedLogoTypeError("Nur PNG- und SVG-Dateien sind erlaubt") from error
    if _local_name(root.tag) != "svg":
        raise UnsupportedLogoTypeError("Nur PNG- und SVG-Dateien sind erlaubt")
    _ensure_svg_is_safe(root)
    return "svg"


def _ensure_svg_is_safe(root: Element) -> None:
    for element in root.iter():
        if _local_name(element.tag).lower() in FORBIDDEN_SVG_ELEMENTS:
            raise UnsafeSvgError(f"SVG enthält unerlaubtes Element <{_local_name(element.tag)}>")
        for attribute, value in element.attrib.items():
            name = _local_name(attribute).lower()
            if name.startswith("on"):
                raise UnsafeSvgError(f"SVG enthält Event-Handler '{name}'")
            # Only references within the same file (#id) are allowed.
            if name == "href" and not value.strip().startswith("#"):
                raise UnsafeSvgError("SVG enthält externe Verweise")


def _local_name(tag: str) -> str:
    """'{http://www.w3.org/2000/svg}svg' -> 'svg'"""
    return tag.rsplit("}", 1)[-1]


class LogoStorage:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def save(self, link_id: str, content: bytes) -> str:
        """Validate and store a logo. Returns the stored file name."""
        if len(content) > MAX_LOGO_BYTES:
            raise LogoTooLargeError(f"Logo darf höchstens {MAX_LOGO_BYTES // 1024} KB gross sein")
        logo_type = detect_logo_type(content)

        # The file name is built by us from the link id, never from user input.
        filename = f"{uuid.UUID(link_id)}.{logo_type}"
        self._directory.mkdir(parents=True, exist_ok=True)
        self.delete(link_id)
        (self._directory / filename).write_bytes(content)
        return filename

    def delete(self, link_id: str) -> None:
        for extension in ("png", "svg"):
            (self._directory / f"{uuid.UUID(link_id)}.{extension}").unlink(missing_ok=True)

    def path_for(self, filename: str) -> Path | None:
        """Return the path of a stored logo, or None for unknown or malformed names."""
        if not LOGO_FILENAME_PATTERN.fullmatch(filename):
            return None
        path = self._directory / filename
        return path if path.is_file() else None

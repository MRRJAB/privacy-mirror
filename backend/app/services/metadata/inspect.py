"""List the metadata carried by an image file, reading the container itself rather than trusting one library.

Only categories and field names are reported: values (GPS position, author, ...) never leave this module.
"""

from __future__ import annotations

import io
import struct

from PIL import ExifTags, Image

from app.models.schemas import MetadataItem, Severity

_SEVERITY = {
    "GPS": Severity.HIGH, "AUTHOR": Severity.MEDIUM, "THUMBNAIL": Severity.MEDIUM, "TRAILING_DATA": Severity.HIGH,
    "XMP": Severity.MEDIUM, "IPTC": Severity.MEDIUM, "COMMENT": Severity.MEDIUM, "DEVICE": Severity.LOW,
    "DATES": Severity.LOW, "EXTRA_FRAMES": Severity.MEDIUM, "OTHER": Severity.LOW,
    "EXIF": Severity.INFO, "ICC_PROFILE": Severity.INFO,
}
_DEVICE = {"Make", "Model", "Software", "HostComputer", "BodySerialNumber", "LensModel", "LensMake",
           "LensSerialNumber", "CameraOwnerName", "MakerNote"}
_AUTHOR = {"Artist", "Copyright", "XPAuthor", "CameraOwnerName"}
_COMMENT = {"ImageDescription", "UserComment", "XPComment", "XPTitle", "XPSubject", "XPKeywords"}


def inspect(data: bytes) -> list[MetadataItem]:
    found: dict[str, set[str]] = {}

    def add(category: str, name: str) -> None:
        found.setdefault(category, set()).add(name)

    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        _png(data, add)
    elif data.startswith(b"\xff\xd8"):
        _jpeg(data, add)
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        _webp(data, add)
    _exif(data, add)
    items = [MetadataItem(category=c, severity=_SEVERITY[c], fields=sorted(f)) for c, f in found.items()]
    return sorted(items, key=lambda i: -i.severity.rank)


def _png(data: bytes, add) -> None:
    pos = 8
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos : pos + 8])
        body = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if kind in (b"tEXt", b"zTXt", b"iTXt"):
            key = body.split(b"\0", 1)[0].decode("latin-1", "replace")[:40]
            low = key.lower()
            add("XMP" if "xmp" in low else "AUTHOR" if low in ("author", "copyright") else
                "DEVICE" if low in ("software", "source") else "DATES" if "time" in low or "date" in low else "COMMENT",
                key)
        elif kind == b"tIME":
            add("DATES", "tIME")
        elif kind == b"iCCP":
            add("ICC_PROFILE", "iCCP")
        elif kind == b"acTL":
            add("EXTRA_FRAMES", "animation")
        elif kind == b"IEND":
            if len(data) > pos:  # for example the leftovers exploited by aCropalypse (CVE-2023-21036)
                add("TRAILING_DATA", "bytes after the end of the image")
            return
        elif kind not in (b"IHDR", b"PLTE", b"IDAT", b"tRNS", b"gAMA", b"cHRM", b"sRGB", b"pHYs", b"sBIT", b"bKGD",
                          b"hIST", b"eXIf", b"cICP", b"fcTL", b"fdAT"):
            add("OTHER", kind.decode("latin-1"))


def _jpeg(data: bytes, add) -> None:
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            pos += 1  # entropy-coded data
            continue
        marker = data[pos + 1]
        if marker == 0xD9:
            if len(data) > pos + 2:
                add("TRAILING_DATA", "bytes after the end of the image")
            return
        if marker in (0x00, 0x01, 0xFF) or 0xD0 <= marker <= 0xD8:
            pos += 1 if marker == 0xFF else 2
            continue
        length = struct.unpack(">H", data[pos + 2 : pos + 4])[0]
        body = data[pos + 4 : pos + 2 + length]
        pos += 2 + length
        if marker == 0xFE:
            add("COMMENT", "JPEG comment")
        elif marker == 0xE0:
            if body[:4] == b"JFXX" or (body[:4] == b"JFIF" and len(body) >= 14 and body[12] * body[13]):
                add("THUMBNAIL", "JFIF thumbnail")
        elif marker == 0xE1 and b"ns.adobe.com/x" in body[:40]:
            add("XMP", "XMP packet")
        elif marker == 0xE2 and body.startswith(b"ICC_PROFILE"):
            add("ICC_PROFILE", "ICC profile")
        elif marker == 0xE2 and body.startswith(b"MPF"):
            add("EXTRA_FRAMES", "multi-picture index")
        elif marker == 0xED:
            add("IPTC", "Photoshop / IPTC block")
        elif 0xE3 <= marker <= 0xEF and marker != 0xEE:
            add("OTHER", f"APP{marker - 0xE0}")


def _webp(data: bytes, add) -> None:
    end = 8 + struct.unpack("<I", data[4:8])[0]
    pos = 12
    while pos + 8 <= min(end, len(data)):
        kind, length = data[pos : pos + 4], struct.unpack("<I", data[pos + 4 : pos + 8])[0]
        pos += 8 + length + (length & 1)
        if kind == b"XMP ":
            add("XMP", "XMP packet")
        elif kind == b"ICCP":
            add("ICC_PROFILE", "ICC profile")
        elif kind == b"ANIM":
            add("EXTRA_FRAMES", "animation")
        elif kind not in (b"VP8 ", b"VP8L", b"VP8X", b"ALPH", b"ANMF", b"EXIF"):
            add("OTHER", kind.decode("latin-1").strip() or "unknown chunk")
    if len(data) > end + (end & 1):
        add("TRAILING_DATA", "bytes after the end of the image")


def _exif(data: bytes, add) -> None:
    with Image.open(io.BytesIO(data)) as im:
        exif = im.getexif()
        tags = {ExifTags.TAGS.get(t, f"tag {t}") for t in exif}
        tags |= {ExifTags.TAGS.get(t, f"tag {t}") for t in exif.get_ifd(ExifTags.IFD.Exif)}
        gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
        thumb = exif.get_ifd(ExifTags.IFD.IFD1)
    for name in gps:
        add("GPS", ExifTags.GPSTAGS.get(name, f"tag {name}"))
    if thumb:
        add("THUMBNAIL", "EXIF thumbnail")
    for name in tags - {"ExifOffset", "GPSInfo"}:
        add("AUTHOR" if name in _AUTHOR else "DEVICE" if name in _DEVICE else "COMMENT" if name in _COMMENT else
            "DATES" if "DateTime" in name or "OffsetTime" in name else "EXIF", name)

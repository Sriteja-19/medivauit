"""Check synthetic file structure in a separate, time-limited interpreter."""

import io
import sys
import warnings

from PIL import Image
from pypdf import PdfReader


def validate(data, mime):
    if mime == "application/pdf":
        if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
            return False
        pdf = PdfReader(io.BytesIO(data), strict=True)
        if pdf.is_encrypted:
            return False
        root = pdf.root_object
        if any(k in root for k in ("/OpenAction", "/AA", "/Names", "/AcroForm")):
            return False
        return 0 < len(pdf.pages) <= 100 and all(
            "/AA" not in page
            and "/Annots" not in page
            and page.mediabox.width > 0
            and page.mediabox.height > 0
            for page in pdf.pages
        )
    fmt = {"image/jpeg": "JPEG", "image/png": "PNG"}[mime]
    if not data.endswith(b"\xff\xd9" if fmt == "JPEG" else b"IEND\xaeB\x60\x82"):
        return False
    Image.MAX_IMAGE_PIXELS = 16000000
    warnings.simplefilter("error", Image.DecompressionBombWarning)
    with Image.open(io.BytesIO(data), formats=[fmt]) as img:
        if getattr(img, "n_frames", 1) != 1:
            return False
        img.verify()
    with Image.open(io.BytesIO(data), formats=[fmt]) as img:
        img.load()
    return True


if __name__ == "__main__":
    try:
        valid = validate(sys.stdin.buffer.read(5242881), sys.argv[1])
    except Exception:
        valid = False
    sys.exit(0 if valid else 2)

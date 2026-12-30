"""Time-limited local parser. No file paths or patient details in arguments."""

import io
import json
import sys

from PIL import Image, ImageOps
from pypdf import PdfReader


def decode(data, mime):
    if mime == "application/pdf":
        reader = PdfReader(io.BytesIO(data), strict=True)
        if reader.is_encrypted or not 1 <= len(reader.pages) <= 100:
            raise ValueError
        pages = []
        for page in reader.pages:
            text = page.extract_text().strip()
            if len(text) > 16000 or sum(len(p["text"]) for p in pages) + len(text) > 120000:
                raise ValueError
            resources = page.get("/Resources", {})
            mixed = bool(resources.get_object().get("/XObject")) if resources else False
            pages.append({"text": text, "mixed": mixed})
        return json.dumps(pages).encode()
    with Image.open(io.BytesIO(data), formats=["PNG", "JPEG"]) as img:
        if img.width * img.height > 16000000:
            raise ValueError
        clean = ImageOps.exif_transpose(img).convert("L")
        clean.thumbnail((3200, 3200))
        output = io.BytesIO()
        clean.save(output, "PNG")
        return output.getvalue()


if __name__ == "__main__":
    sys.stdout.buffer.write(decode(sys.stdin.buffer.read(5242881), sys.argv[1]))

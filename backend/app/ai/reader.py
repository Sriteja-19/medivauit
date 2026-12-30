"""Bounded local English extraction. No network clients or model instructions."""

import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from threading import Lock
from time import monotonic

from app.modules import storage

HERE = Path(__file__).parent
ENGINE = storage.TOOLS / "ocr-5.5.6" / "engine"
MODEL = "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2"
PIPELINE = "en-5.5.6-v1"
LOCK = Lock()
CATEGORIES = (
    "Lab report",
    "Prescription",
    "Radiology",
    "Discharge summary",
    "Bill",
    "Insurance",
)


def fields(text):
    def unique(pattern):
        matches = {m.strip() for m in re.findall(pattern, text, re.I | re.M)}
        return matches.pop() if len(matches) == 1 else ""

    iso = unique(r"^(?:report )?date[ \t]*:[ \t]*(\d{4}-\d{2}-\d{2})[ \t]*$")
    try:
        date.fromisoformat(iso)
    except ValueError:
        iso = ""
    kinds = [kind for kind in CATEGORIES if re.search(r"\b" + kind + r"\b", text, re.I)]
    return {
        "category": kinds[0] if len(kinds) == 1 else "",
        "date": iso,
        "provider": unique(r"^(?:provider|hospital|clinic)[ \t]*:[ \t]*([^\r\n]{1,120})$"),
        "reference": unique(r"^(?:report id|reference)[ \t]*:[ \t]*([\w./-]{1,60})[ \t]*$"),
    }


def recognize(tsv):
    lines = {}
    scores = []
    for row in tsv.decode("utf-8").splitlines()[1:]:
        cols = row.split("\t", 11)
        if len(cols) == 12 and cols[0] == "5" and cols[11].strip():
            lines.setdefault(tuple(cols[1:5]), []).append(cols[11])
            scores.append(float(cols[10]))
    return (
        "\n".join(" ".join(words) for words in lines.values()),
        round(sum(scores) / len(scores), 1) if scores else None,
    )


def extract(data, mime):
    if not LOCK.acquire(blocking=False):
        raise OSError("Reader busy")
    deadline = monotonic() + 45

    def run(args, source):
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise OSError("Reader timed out")
        try:
            result = storage.run_process(args, source, min(remaining, 15))
        except subprocess.TimeoutExpired as exc:
            raise OSError("Reader timed out") from exc
        if result.returncode or not result.stdout or len(result.stdout) > 32000000:
            raise OSError("Reader failed")
        return result.stdout

    try:
        decoded = run([sys.executable, "-I", str(HERE / "decode.py"), mime], data)
        pdf = mime == "application/pdf"
        sources = json.loads(decoded) if pdf else [{"text": "", "mixed": False}]
        pages = []
        for index, source in enumerate(sources):
            value = source["text"]
            score = None
            method = "digital"
            if not value:
                method = "ocr"
                if (
                    hashlib.sha256(
                        (ENGINE / "tessdata/eng.traineddata").read_bytes()
                    ).hexdigest()
                    != MODEL
                ):
                    raise OSError("English model unavailable")
                image = decoded
                if pdf:
                    shell = (
                        Path(os.environ["SystemRoot"])
                        / "System32/WindowsPowerShell/v1.0/powershell.exe"
                    )
                    image = run(
                        [
                            str(shell),
                            "-NoProfile",
                            "-NonInteractive",
                            "-ExecutionPolicy",
                            "Bypass",
                            "-File",
                            str(HERE / "render.ps1"),
                            str(index),
                        ],
                        data,
                    )
                value, score = recognize(
                    run(
                        [
                            str(ENGINE / "tesseract.exe"),
                            "stdin",
                            "stdout",
                            "--tessdata-dir",
                            str(ENGINE / "tessdata"),
                            "-l",
                            "eng",
                            "--psm",
                            "6",
                            "tsv",
                        ],
                        image,
                    )
                )
            if len(value) > 16000 or sum(len(p["text"]) for p in pages) + len(value) > 120000:
                raise OSError("Text limit")
            pages.append(
                {
                    "page": index + 1,
                    "method": method,
                    "score": score,
                    "text": value,
                    "mixed": bool(source["mixed"] and method == "digital"),
                    "fields": fields(value),
                }
            )
        return pages
    finally:
        LOCK.release()

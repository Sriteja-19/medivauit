"""Local-only storage envelope and scanner. Unverified results never release bytes."""

import ctypes
import hashlib
import re
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

LIMIT = 5 * 1024 * 1024
TOOLS = Path(__file__).resolve().parents[3] / ".tools"
SCANNER = TOOLS / "av" / "clamav-1.5.5.win.x64" / "clamscan.exe"
DEFINITIONS = TOOLS / "clam-db"
TYPES = {"application/pdf": (".pdf",), "image/jpeg": (".jpg", ".jpeg"), "image/png": (".png",)}


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def envelope(data: bytes, decrypt=False) -> bytes:
    # Current Windows user scope. Do not permit any UI during server requests.
    raw = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.addressof(raw))
    output = Blob()
    library = ctypes.windll.crypt32
    operation = library.CryptUnprotectData if decrypt else library.CryptProtectData
    if not operation(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
        raise OSError("Private storage unavailable")
    try:
        return ctypes.string_at(output.data, output.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(output.data))


def verified(payload, checksum):
    data = envelope(bytes(payload), True)
    if hashlib.sha256(data).digest() != bytes(checksum):
        raise OSError("Content integrity check failed")
    return data


def run_process(args, data, timeout):
    return subprocess.run(
        args,
        input=data,
        capture_output=True,
        check=False,
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=timeout,
    )


def scan(data, mime):
    try:
        for database in ("main", "daily", "bytecode"):
            if not any(
                (DEFINITIONS / (database + suffix)).is_file() for suffix in (".cvd", ".cld")
            ):
                return "blocked"
        result = run_process(
            [
                str(SCANNER),
                "--database=" + str(DEFINITIONS),
                "--fail-if-cvd-older-than=3",
                "--alert-exceeds-max=yes",
                "-",
            ],
            data,
            120,
        )
        if result.returncode == 1:
            return "rejected"
        if (
            result.returncode != 0
            or b"stdin: OK" not in result.stdout
            or not re.search(rb"Scanned files: [1-9][0-9]*\b", result.stdout)
            or result.stderr.strip()
        ):
            return "blocked"
        parser = run_process(
            [sys.executable, "-I", str(Path(__file__).with_name("validate_file.py")), mime],
            data,
            12,
        )
        if parser.returncode == 0:
            return "ready"
        return "rejected" if parser.returncode == 2 else "blocked"
    except OSError, subprocess.TimeoutExpired:
        return "blocked"

"""One temporary CPU worker for the owner-only synthetic pilot on Windows."""

import ctypes
import hashlib
import http.client
import json
import os
import secrets
import socket
import subprocess
import threading
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BUNDLE = ROOT / ".tools/llama-b13793"
RUNTIME = BUNDLE / "runtime"
MODEL = ROOT / "private/models/Qwen3-1.7B-Q8_0.gguf"
ZIP_SHA = "e99a7a8c4a5e202fc4e6f50c5aee971fbec8d798e76e8627b721b955b195ed08"
MODEL_SHA = "061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a"
GIB = 1024**3


def verify():
    for path, expected in ((BUNDLE / "cpu.zip", ZIP_SHA), (MODEL, MODEL_SHA)):
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise OSError("Unexpected artifact")
    with zipfile.ZipFile(BUNDLE / "cpu.zip") as archive:
        names = {n for n in archive.namelist() if n.endswith(".dll") or n == "llama-server.exe"}
        if not names or names != {
            p.name
            for p in RUNTIME.iterdir()
            if p.suffix.lower() == ".dll" or p.name == "llama-server.exe"
        }:
            raise OSError("Unexpected runtime files")
        for name in names:
            if archive.read(name) != (RUNTIME / name).read_bytes():
                raise OSError("Runtime mismatch")


def available():
    status = (ctypes.c_ulonglong * 8)()
    status[0] = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("Cannot measure available memory")
    return status[2]


def working_set(process):
    # PROCESS_MEMORY_COUNTERS on Windows x64. First two DWORDs are cb and faults.
    stats = (ctypes.c_ulonglong * 10)()
    stats[0] = ctypes.sizeof(stats)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(int(process._handle)), ctypes.byref(stats), ctypes.sizeof(stats)
    ):
        raise OSError("Worker counters unavailable")
    return stats[1], stats[0] >> 32


class Worker:
    def __init__(self):
        self.proc = None
        self.lock = threading.Lock()
        self.peak = 0
        self.cold = 0
        self.samples = []
        self.reason = ""
        self.stop = threading.Event()

    def monitor(self):
        faults = 0
        busy = 0
        while not self.stop.wait(0.25):
            if self.proc.poll() is not None:
                return
            try:
                peak, count = working_set(self.proc)
                self.peak = max(self.peak, peak)
                busy = busy + 1 if count - faults > 2500 else 0
                faults = count
                if peak > 3.5 * GIB or available() < GIB or busy >= 20:
                    self.reason = "Memory or paging limit"
            except OSError:
                self.reason = "Monitor unavailable"
            if self.reason:
                self.proc.kill()
                return

    def request(self, method, path, body=None, authorized=True, timeout=2):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        headers = {"Content-Type": "application/json"}
        if authorized:
            headers["Authorization"] = "Bearer " + self.key
        try:
            connection.request(method, path, json.dumps(body) if body else None, headers)
            response = connection.getresponse()
            return response.status, response.read(65536)
        finally:
            connection.close()

    def start(self):
        started = time.monotonic()
        verify()
        if available() < GIB:
            raise OSError("Insufficient available RAM")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.key = secrets.token_urlsafe(40)
        env = {k: os.environ[k] for k in ("SystemRoot", "TEMP", "TMP") if k in os.environ}
        env.update(
            LLAMA_API_KEY=self.key, PATH=str(RUNTIME) + ";" + env["SystemRoot"] + "\\System32"
        )
        args = [
            str(RUNTIME / "llama-server.exe"),
            "-m",
            str(MODEL),
            "--host",
            "127.0.0.1",
            "--port",
            str(self.port),
            "-c",
            "4096",
            "-np",
            "1",
            "-t",
            "4",
            "-ngl",
            "0",
            "--no-ui",
            "--no-slots",
            "--no-ui-mcp-proxy",
            "--offline",
            "--no-cache-prompt",
            "--cache-ram",
            "0",
            "--no-context-shift",
            "--log-disable",
            "--reasoning",
            "off",
        ]
        self.proc = subprocess.Popen(
            args,
            cwd=RUNTIME,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.watcher = threading.Thread(target=self.monitor, daemon=True)
        self.watcher.start()
        while time.monotonic() - started < 60:
            if self.proc.poll() is not None:
                raise OSError(self.reason or "Worker exited")
            try:
                if self.request("GET", "/health")[0] == 200:
                    break
            except OSError:
                pass
            time.sleep(0.15)
        else:
            raise OSError("Startup timeout")
        if self.request("GET", "/v1/models", authorized=False)[0] not in (401, 403):
            raise OSError("Missing worker authentication")
        if self.request("GET", "/v1/models")[0] != 200:
            raise OSError("Worker access failed")
        self.cold = time.monotonic() - started

    def complete(self, messages, schema):
        if not self.lock.acquire(blocking=False):
            raise OSError("Worker busy")
        timer = threading.Timer(60, self.close)
        try:
            start = time.monotonic()
            timer.start()
            status, data = self.request(
                "POST",
                "/v1/chat/completions",
                {
                    "messages": messages,
                    "temperature": 0,
                    "max_tokens": 256,
                    "cache_prompt": False,
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {"name": "selection", "strict": True, "schema": schema},
                    },
                },
                timeout=60,
            )
            if status != 200 or self.reason:
                raise OSError(self.reason or f"Worker status {status}")
            result = json.loads(data)
            choice = result["choices"][0]
            usage = result["usage"]
            self.samples.append(
                (time.monotonic() - start, usage["prompt_tokens"], usage["completion_tokens"])
            )
            if choice["finish_reason"] != "stop":
                return {}
            message = choice["message"]
            if not isinstance(message, dict) or message.get("role") != "assistant":
                return {}
            if (
                message.get("tool_calls") not in (None, [])
                or message.get("function_call") is not None
            ):
                return {}
            return json.loads(message["content"])
        except (ValueError, KeyError, IndexError, TypeError, http.client.HTTPException) as exc:
            raise OSError("Invalid worker response") from exc
        finally:
            timer.cancel()
            self.lock.release()

    def close(self):
        self.stop.set()
        if self.proc is not None:
            if self.proc.poll() is None:
                self.proc.kill()
            self.proc.wait(timeout=5)
            self.watcher.join(timeout=2)
        self.key = ""

    def __enter__(self):
        try:
            self.start()
            return self
        except BaseException:
            self.close()
            raise

    def __exit__(self, *args):
        self.close()

"""Windows-only synthetic local deployment and database recovery demonstration."""

import ipaddress
import secrets
import socket
import ssl
import tempfile
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.modules.mock_otp import code_for
from release_database import EMPTY, HOST, ROOT, SOURCE, TARGET, check, isolated
from tests.test_vault import sample, upload

AUTH = "/api/v1/auth/"
ME = "/api/v1/patients/me"
ORIGIN = "https://localhost:3443"
HEADERS = {"Origin": ORIGIN, "X-MediVault-CSRF": "1"}


def application(engine, version):
    # Supply only a disposable, restricted-role engine. Keep all normal route guards.
    app = create_app(
        Settings(
            _env_file=None,
            app_env="test",
            debug=False,
            app_version=version,
            frontend_origin=ORIGIN,
            log_level="WARNING",
            operator_member=None,
            operator_factor=None,
        )
    )

    @asynccontextmanager
    async def lifespan(instance):
        instance.state.engine = engine
        try:
            yield
        finally:
            engine.dispose()

    app.router.lifespan_context = lifespan
    return app


def populate(cluster):
    account = {"login": f"{uuid4()}@example.invalid", "password": secrets.token_urlsafe(30)}
    app = application(cluster.engine(SOURCE), "source")
    with TestClient(app, base_url="https://localhost", headers=HEADERS) as client:
        challenge = client.post(AUTH + "register", json=account)
        check(challenge.status_code == 202, "Registration failed")
        cid = challenge.json()["challenge_id"]
        proof = {"challenge_id": cid, "code": code_for(UUID(cid), "test")}
        check(client.post(AUTH + "otp/verify", json=proof).status_code == 200, "OTP failed")
        check(client.post(AUTH + "login", json=account).status_code == 200, "Sign in failed")
        profile = client.get(ME).json()
        raw = sample()
        response = upload(client, profile, raw)
        check(response.status_code == 202, "Synthetic upload failed")
        record = response.json()
        path = "/api/v1/records/" + record["id"] + "/versions/" + record["job_id"] + "/content"
        check(client.get(path).content == raw, "Original scan or read failed")
        old = dict(client.cookies)
        check(client.post(AUTH + "logout").status_code == 204, "Logout failed")
        print("Scanned upload, byte comparison and logout passed", flush=True)
    return account, path, raw, old


def certificate(folder):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Synthetic loopback")])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(hours=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(HOST))]), False
        )
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
        .sign(key, hashes.SHA256())
    )
    public = folder / "loopback.crt"
    private = folder / "loopback.key"
    password = secrets.token_urlsafe(32)
    public.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.BestAvailableEncryption(password.encode()),
        )
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cafile=str(public))
    return context, dict(
        ssl_certfile=str(public), ssl_keyfile=str(private), ssl_keyfile_password=password
    )


@contextmanager
def slot(cluster, database, version, port, tls):
    app = application(cluster.engine(database), version)
    with socket.socket() as sock:
        sock.bind((HOST, port))
        cfg = uvicorn.Config(
            app,
            host=HOST,
            port=sock.getsockname()[1],
            access_log=False,
            log_level="error",
            **tls,
        )
        server = uvicorn.Server(cfg)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(200):
                if server.started or not thread.is_alive():
                    break
                time.sleep(0.05)
            check(server.started, "HTTPS startup failed")
            yield cfg.port
        finally:
            server.should_exit = True
            thread.join(10)
            check(not thread.is_alive(), "HTTPS did not stop")


def probe(port, trust, version, fixture):
    account, path, raw, old = fixture
    url = f"https://{HOST}:{port}"
    with httpx.Client(base_url=url, verify=trust, trust_env=False, headers=HEADERS) as client:
        health = client.get("/api/v1/health")
        check(health.status_code == 200 and health.json()["version"] == version, "Wrong slot")
        ready = client.get("/api/v1/ready")
        if ready.status_code == 503:
            return False
        check(ready.status_code == 200 and ready.json()["status"] == "ready", "Health mismatch")
        check(client.get(path).status_code == 401, "Anonymous disclosure")
        client.cookies.update(old)
        check(client.get(path).status_code == 401, "Revoked session recovered")
        client.cookies.clear()
        result = client.post(AUTH + "login", json=account)
        check(result.status_code == 200, "Restored login failed")
        check(
            all(c.secure and c.has_nonstandard_attr("HttpOnly") for c in client.cookies.jar)
            and len(client.cookies) == 2,
            "Unexpected cookies",
        )
        response = client.get(path)
        check(
            response.headers.get("cache-control") == "no-store" and response.content == raw,
            "Private download mismatch",
        )
        check(client.get("/api/v1/admin/events").status_code == 403, "Unexpected privilege")
        check(client.post(AUTH + "logout").status_code == 204, "Restored logout failed")
    return True


def rollout(cluster, folder, fixture):
    trust, tls = certificate(folder)
    with slot(cluster, TARGET, "baseline", 0, tls) as port:
        try:
            httpx.get(
                f"https://{HOST}:{port}/",
                verify=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT),
                trust_env=False,
            )
        except httpx.ConnectError as exc:
            check("CERTIFICATE_VERIFY_FAILED" in str(exc), "Unexpected TLS error")
        else:
            raise RuntimeError("Untrusted certificate accepted")
        check(probe(port, trust, "baseline", fixture), "Baseline not ready")
        print("HTTPS trust, revoked session, owner bytes and admin denial passed", flush=True)
    # Negative control: same application, deliberately wrong schema for the candidate.
    start = time.perf_counter()
    with slot(cluster, EMPTY, "candidate", port, tls):
        accepted = probe(port, trust, "candidate", fixture)
    check(not accepted, "Unmigrated candidate passed readiness")
    with slot(cluster, TARGET, "baseline", port, tls):
        check(probe(port, trust, "baseline", fixture), "Rollback not ready")
        print(
            "Candidate 503, baseline restored on same port in seconds",
            round(time.perf_counter() - start, 3),
            flush=True,
        )


def run():
    private = ROOT.parent / "private"
    private.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rehearsal-", dir=private) as work:
        folder = Path(work)
        with isolated(folder) as cluster:
            fixture = populate(cluster)
            cluster.round_trip(folder)
            rollout(cluster, folder, fixture)
    print("Temporary cluster stopped and rehearsal files removed.")


if __name__ == "__main__":
    run()

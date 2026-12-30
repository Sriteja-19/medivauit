"""Local authentication. Expected denials must commit attempt and replay state."""

import hashlib
import hmac
import secrets
import time
from threading import BoundedSemaphore
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import text

from app.modules.mock_otp import code_for

HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
SLOTS = BoundedSemaphore(2)
DUMMY = HASHER.hash(secrets.token_urlsafe(32))
ACCESS_SECONDS = 600
FAMILY_SECONDS = 604800


class Denied(Exception):
    def __init__(self, status=401):
        self.status = status


def digest(value):
    return hashlib.sha256(value.encode()).digest()


def password_work(password, encoded=None):
    if not SLOTS.acquire(timeout=1):
        raise Denied(429)
    try:
        if encoded is None:
            return HASHER.hash(password)
        try:
            return HASHER.verify(encoded, password)
        except VerifyMismatchError:
            return False
    finally:
        SLOTS.release()


class Auth:
    def __init__(self, session, environment):
        self.session = session
        self.environment = environment
        self.now = int(time.time())

    def query(self, statement, **values):
        return self.session.execute(text(statement), values)

    def limit(self, key, maximum):
        hits = self.query(
            """
          INSERT INTO medivault.auth_limits AS a (bucket,starts,hits)
          VALUES (:key,:now,1) ON CONFLICT (bucket) DO UPDATE SET
          starts=CASE WHEN a.starts<=:cutoff THEN :now ELSE a.starts END,
          hits=CASE WHEN a.starts<=:cutoff THEN 1 ELSE a.hits+1 END RETURNING hits
        """,
            key=digest(key),
            now=self.now,
            cutoff=self.now - 60,
        ).scalar_one()
        if hits > maximum:
            raise Denied(429)

    def account(self, login):
        self.query("SELECT pg_advisory_xact_lock(hashtextextended(:login,0))", login=login)
        return self.query(
            """
            SELECT u.id,c.password_hash,c.generation FROM medivault.users u
            LEFT JOIN medivault.credentials c ON u.id=c.user_id WHERE login=:login
        """,
            login=login,
        ).first()

    def start(self, login, password=None):
        purpose = "register" if password is not None else "reset"
        self.limit(purpose + ":" + login, 3)
        encoded = password_work(password) if password is not None else None
        account = self.account(login)
        challenge = uuid4()
        # Return identically shaped challenges for unknown and ineligible accounts.
        generation = account.generation if account and purpose == "reset" else None
        if purpose == "register" and account:
            encoded = None
        self.query(
            """
            INSERT INTO medivault.challenges
            (id,login,purpose,generation,password_hash,expires)
            VALUES (:id,:login,:purpose,:generation,:encoded,:expires)
        """,
            id=challenge,
            login=login,
            purpose=purpose,
            generation=generation,
            encoded=encoded,
            expires=self.now + 300,
        )
        return {"challenge_id": str(challenge), "delivery": "development_mock"}

    def confirm(self, challenge, code, new_password=None):
        purpose = "reset" if new_password is not None else "register"
        row = self.query(
            """
            SELECT * FROM medivault.challenges WHERE id=:id AND purpose=:purpose
            FOR UPDATE
        """,
            id=challenge,
            purpose=purpose,
        ).first()
        if not row or row.used or row.attempts >= 5 or row.expires <= self.now:
            raise Denied()
        if not hmac.compare_digest(code_for(challenge, self.environment), code):
            self.query(
                "UPDATE medivault.challenges SET attempts=attempts+1 WHERE id=:id", id=challenge
            )
            raise Denied()
        self.query(
            """UPDATE medivault.challenges SET used=true,password_hash=NULL
                      WHERE id=:id""",
            id=challenge,
        )
        account = self.account(row.login)
        if purpose == "register":
            if account or not row.password_hash:
                raise Denied()
            user = uuid4()
            self.query(
                "INSERT INTO medivault.users(id,login) VALUES (:id,:login)",
                id=user,
                login=row.login,
            )
            self.query(
                """INSERT INTO medivault.credentials(user_id,password_hash)
                          VALUES (:id,:encoded)""",
                id=user,
                encoded=row.password_hash,
            )
            patient = uuid4()
            self.query(
                "INSERT INTO medivault.patients(id,user_id) VALUES (:id,:user)",
                id=patient,
                user=user,
            )
            self.query(
                "INSERT INTO medivault.patient_profiles(patient_id) VALUES (:id)", id=patient
            )
            return
        if not account or not row.generation or account.generation != row.generation:
            raise Denied()
        encoded = password_work(new_password)
        self.query(
            """UPDATE medivault.credentials SET password_hash=:encoded,
                      generation=generation+1 WHERE user_id=:id""",
            encoded=encoded,
            id=account.id,
        )
        self.query(
            "UPDATE medivault.user_sessions SET revoked=true WHERE user_id=:id", id=account.id
        )

    def login(self, login, password):
        self.limit("login:" + login, 5)
        account = self.account(login)
        encoded = account.password_hash if account else None
        if not password_work(password, encoded or DUMMY) or not encoded:
            raise Denied()
        family = uuid4()
        self.query(
            """INSERT INTO medivault.user_sessions(id,user_id,expires)
                      VALUES (:id,:uid,:expires)""",
            id=family,
            uid=account.id,
            expires=self.now + FAMILY_SECONDS,
        )
        return self.issue(family)

    def issue(self, family):
        access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        self.query(
            """INSERT INTO medivault.session_tokens
                      (family,access_digest,refresh_digest,expires)
                      VALUES (:family,:access,:refresh,:expires)""",
            family=family,
            access=digest(access),
            refresh=digest(refresh),
            expires=self.now + ACCESS_SECONDS,
        )
        return access, refresh

    def rotate(self, refresh, logout=False):
        value = digest(refresh)
        row = self.query(
            """
            SELECT t.family,t.spent,s.revoked,s.expires FROM medivault.session_tokens t
            JOIN medivault.user_sessions s ON s.id=t.family
            WHERE t.refresh_digest=:value FOR UPDATE OF s,t
        """,
            value=value,
        ).first()
        if not row or row.revoked or row.expires <= self.now:
            raise Denied()
        if logout or row.spent:
            self.query(
                "UPDATE medivault.user_sessions SET revoked=true WHERE id=:id", id=row.family
            )
            if not logout:
                raise Denied()
            return None
        self.query(
            "UPDATE medivault.session_tokens SET spent=true WHERE refresh_digest=:v", v=value
        )
        return self.issue(row.family)

    def identity(self, access):
        user = self.query(
            """
            SELECT s.user_id FROM medivault.session_tokens t
            JOIN medivault.user_sessions s ON s.id=t.family
            WHERE t.access_digest=:value AND NOT t.spent AND NOT s.revoked
            AND t.expires>:now AND s.expires>:now
        """,
            value=digest(access),
            now=self.now,
        ).scalar()
        if user is None:
            raise Denied()
        return {"user_id": str(user)}

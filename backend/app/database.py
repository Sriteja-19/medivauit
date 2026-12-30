from contextlib import contextmanager, nullcontext

from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings


def build_engine(settings: Settings):
    testing = settings.app_env == "test"
    secret = settings.test_db_password if testing else settings.db_password
    if not secret or not secret.get_secret_value() or settings.app_env == "production":
        return None
    return create_engine(
        URL.create(
            "postgresql+psycopg",
            username="medivault_test_app" if testing else "medivault_app",
            password=secret.get_secret_value(),
            host="127.0.0.1",
            port=5432,
            database="medivault_test" if testing else "medivault_dev",
        ),
        connect_args={"connect_timeout": 3, "options": "-c statement_timeout=3000"},
        pool_pre_ping=True,
        pool_size=4,
        max_overflow=0,
        pool_timeout=3,
        hide_parameters=True,
    )


@contextmanager
def transaction(engine):
    if engine is None:
        raise RuntimeError("Database unavailable")
    # Browser tests share a rollback-only connection across API worker threads.
    # Serialize its savepoints, keeping independent pooled connections concurrent.
    lock = engine.info.get("fixture_lock") if isinstance(engine, Connection) else None
    with (
        lock or nullcontext(),
        Session(
            engine, expire_on_commit=False, join_transaction_mode="create_savepoint"
        ) as session,
        session.begin(),
    ):
        yield session


def available(engine):
    if engine is None:
        return False
    try:
        with engine.connect() as conn:
            return conn.execute(
                text(
                    "SELECT u.id, p.id FROM medivault.users u "
                    "JOIN medivault.patients p ON p.user_id = u.id "
                    "LEFT JOIN medivault.credentials c ON c.user_id = u.id "
                    "LEFT JOIN medivault.patient_profiles f ON f.patient_id=p.id "
                    "LEFT JOIN medivault.records r ON r.patient_id=p.id "
                    "LEFT JOIN medivault.record_versions v ON v.record_id=r.id "
                    "LEFT JOIN medivault.record_events e ON e.record_id=r.id "
                    "LEFT JOIN medivault.staff m ON m.actor=u.id "
                    "LEFT JOIN medivault.hospitals h ON h.id=m.hospital "
                    "LEFT JOIN medivault.staff_matches x ON x.member=m.id "
                    "LEFT JOIN medivault.consents g ON g.match_id=x.id "
                    "LEFT JOIN medivault.consent_events a ON a.consent=g.id "
                    "LEFT JOIN medivault.caregivers b ON b.patient=p.id "
                    "LEFT JOIN medivault.caregiver_versions w ON w.relationship=b.id "
                    "LEFT JOIN medivault.caregiver_events l ON l.relationship=b.id "
                    "LEFT JOIN medivault.drills d ON d.member=m.id "
                    "LEFT JOIN medivault.drill_reads dr ON dr.request_id=d.id "
                    "LEFT JOIN medivault.drill_reviews dv ON dv.request_id=d.id "
                    "LEFT JOIN medivault.extractions ex ON ex.version_id=v.id "
                    "LEFT JOIN medivault.page_corrections pc ON pc.version_id=v.id "
                    "LEFT JOIN medivault.answer_receipts ar ON ar.version_id=v.id "
                    "LEFT JOIN medivault.answer_feedback af ON af.receipt=ar.id "
                    "LEFT JOIN medivault.insurance_policies ip ON ip.patient=p.id "
                    "LEFT JOIN medivault.insurance_claims ic ON ic.policy=ip.id "
                    "LEFT JOIN medivault.insurance_claim_documents cd ON cd.claim=ic.id "
                    "LEFT JOIN medivault.organ_donation_preferences od ON od.patient=p.id "
                    "LEFT JOIN medivault.payment_events pe ON pe.patient=p.id "
                    "LEFT JOIN medivault.subscription_plans sp ON sp.code=pe.plan "
                    "LEFT JOIN medivault.service_cases sc ON sc.patient=p.id "
                    "LEFT JOIN medivault.case_steps cs ON cs.ticket=sc.id "
                    "LIMIT 0"
                )
            ).returns_rows
    except SQLAlchemyError:
        return False

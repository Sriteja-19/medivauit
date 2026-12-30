from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Patient, User


def add_patient(session: Session, login: str) -> Patient:
    patient = Patient(user=User(login=login.strip().lower()))
    session.add(patient)
    session.flush()
    return patient


def find_patient(session: Session, patient_id: UUID) -> Patient | None:
    return session.get(Patient, patient_id)


def seed(session: Session):
    for login in ("sample-one@example.invalid", "sample-two@example.invalid"):
        if session.scalar(select(User).where(User.login == login)) is None:
            add_patient(session, login)

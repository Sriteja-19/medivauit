from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, MetaData, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    metadata = MetaData(schema="medivault")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("login = lower(btrim(login)) AND login <> ''", name="normalized_login"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    login: Mapped[str] = mapped_column(String(254), unique=True)
    patient: Mapped[Patient | None] = relationship(back_populates="user")


class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("medivault.users.id"), unique=True)
    user: Mapped[User] = relationship(back_populates="patient")

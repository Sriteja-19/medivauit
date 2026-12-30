"""Local, trusted operator command. Never expose this through an HTTP endpoint."""

from uuid import UUID

from app.core.config import Settings
from app.database import build_engine, transaction
from app.modules.auth import Auth
from app.modules.staff import review


def main():
    settings = Settings()
    if settings.app_env != "development":
        raise SystemExit("Development only")
    member = UUID(input("Membership UUID from the applicant screen: ").strip())
    with transaction(build_engine(settings)) as db:
        auth = Auth(db, "development")
        row = auth.query(
            """SELECT h.name,h.kind,m.role,u.login,k.id FROM medivault.staff m
            JOIN medivault.hospitals h ON h.id=m.hospital
            JOIN medivault.users u ON u.id=m.actor
            JOIN medivault.credentials c ON c.user_id=m.actor
            JOIN medivault.staff_keys k ON k.actor=m.actor AND k.generation=c.generation
            WHERE m.id=:mid AND m.status='active'""",
            mid=member,
        ).first()
        if not row:
            raise SystemExit("No active enrollment")
        print(row.name, row.kind, row.role, row.login, "Key reference", row.id)
        print("Independently check the synthetic organization, actor and enrolled key.")
        choice = input("Type APPROVE or REJECT. Other input cancels: ")
        if choice not in ("APPROVE", "REJECT"):
            return
        review(auth, member, row.id, choice == "APPROVE")
    print("Decision recorded")


if __name__ == "__main__":
    main()

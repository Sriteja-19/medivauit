"""Owner-only patient workspace, with no changes to existing patient identifiers."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_dev": "medivault_app", "medivault_test": "medivault_test_app"}[database]
    op.execute("""CREATE TABLE medivault.patient_profiles (
        patient_id uuid PRIMARY KEY REFERENCES medivault.patients(id),
        display_name varchar(80) NOT NULL DEFAULT '',
        city varchar(80) NOT NULL DEFAULT '',
        birth_date date,
        mask_id boolean NOT NULL DEFAULT true,
        date_style text NOT NULL DEFAULT 'long' CHECK (date_style IN ('long','short')),
        version uuid NOT NULL DEFAULT gen_random_uuid())""")
    op.execute("""INSERT INTO medivault.patients (id,user_id)
        SELECT gen_random_uuid(),user_id FROM medivault.credentials
        ON CONFLICT (user_id) DO NOTHING""")
    op.execute("""INSERT INTO medivault.patient_profiles (patient_id)
        SELECT id FROM medivault.patients""")
    op.execute("""CREATE TABLE medivault.emergency_contacts (
        id uuid PRIMARY KEY, patient_id uuid NOT NULL REFERENCES medivault.patients(id),
        name varchar(80) NOT NULL, relationship varchar(40) NOT NULL,
        email varchar(254) NOT NULL CHECK (email LIKE '%.invalid'),
        archived boolean NOT NULL DEFAULT false)""")
    op.execute("""CREATE UNIQUE INDEX active_patient_contact
        ON medivault.emergency_contacts(patient_id,email) WHERE NOT archived""")
    op.execute("""CREATE TABLE medivault.timeline_entries (
        id uuid PRIMARY KEY, patient_id uuid NOT NULL REFERENCES medivault.patients(id),
        occurred_on date NOT NULL, title varchar(120) NOT NULL)""")
    op.execute("""CREATE INDEX patient_timeline
        ON medivault.timeline_entries(patient_id,occurred_on DESC,id)""")
    op.execute(f"""GRANT SELECT, INSERT (patient_id),
        UPDATE (display_name,city,birth_date,mask_id,date_style,version)
        ON medivault.patient_profiles TO {role}""")
    op.execute(f"""GRANT SELECT, INSERT (id,patient_id,name,relationship,email),
        UPDATE (name,relationship,email,archived) ON medivault.emergency_contacts TO {role}""")
    op.execute(f"GRANT SELECT ON medivault.timeline_entries TO {role}")


def downgrade():
    raise RuntimeError("Removing patient data requires separate approval")

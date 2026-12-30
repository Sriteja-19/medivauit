"""Local plan configuration and immutable mock billing history."""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_dev": "medivault_app", "medivault_test": "medivault_test_app"}[database]
    op.execute("""CREATE TABLE medivault.subscription_plans (
        code text PRIMARY KEY CHECK(code IN ('Basic','Plus','Clinic','Hospital')),
        price_inr integer NOT NULL CHECK(price_inr BETWEEN 0 AND 100000),
        trial_days integer NOT NULL CHECK(trial_days BETWEEN 0 AND 90),
        term_days integer NOT NULL CHECK(term_days BETWEEN 1 AND 365),
        claim_limit integer NOT NULL CHECK(claim_limit BETWEEN 0 AND 50),
        CHECK ((code='Basic')=(price_inr=0)),
        CHECK ((code IN ('Basic','Plus'))=(claim_limit>0)))""")
    op.execute("""INSERT INTO medivault.subscription_plans VALUES
        ('Basic',0,0,30,10),('Plus',149,7,30,20),
        ('Clinic',5000,7,30,0),('Hospital',25000,7,30,0)""")
    op.execute("""CREATE TABLE medivault.payment_events (
        id uuid PRIMARY KEY, actor uuid NOT NULL REFERENCES medivault.users,
        patient uuid REFERENCES medivault.patients,
        hospital uuid REFERENCES medivault.hospitals,
        CHECK(num_nonnulls(patient,hospital)=1),
        revision integer NOT NULL CHECK(revision>0),
        UNIQUE(patient,revision), UNIQUE(hospital,revision),
        request_key uuid NOT NULL, UNIQUE(actor,request_key),
        digest text NOT NULL,
        plan text NOT NULL REFERENCES medivault.subscription_plans,
        action text NOT NULL CHECK(action IN ('trial','checkout','cancel','refund')),
        amount integer NOT NULL CHECK(amount BETWEEN 0 AND 100000),
        started bigint NOT NULL, ends bigint NOT NULL,
        invoice uuid REFERENCES medivault.payment_events,
        CHECK (ends>=started))""")
    op.execute(f"""GRANT SELECT ON medivault.subscription_plans TO {role}""")
    op.execute(f"""GRANT SELECT,INSERT ON medivault.payment_events TO {role}""")


def downgrade():
    raise RuntimeError("Removing billing history requires separate approval")

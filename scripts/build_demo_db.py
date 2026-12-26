"""
Build the SQLite database that ships with the app. The Dockerfile runs this, and hosts that
run Python directly should add it to the end of their build command.

Loads all interaction data and adds a few invented orders, so the app has everything it
needs the moment it starts. Fails the build if anything is missing.

    python scripts/build_demo_db.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "fastapi"))

from sqlalchemy import text  # noqa: E402

from database import DdiCsvIngestManifest, DrugInteraction, Intake, SessionLocal, engine, init_db  # noqa: E402
from schemas.intake import IntakeCreate  # noqa: E402
from services import auth_service, intake_service  # noqa: E402
from services.interaction_engine import detect_interactions  # noqa: E402

MIN_INTERACTIONS = 190_000

# Every patient is invented. The statuses are the steps each order has been through.
ORDERS = [
    ({"patient_name": "Jordan Ellis", "patient_age": 67, "medications": "Ibuprofen 400 mg",
      "current_medications": "Warfarin 5 mg", "notes": "New prescription for knee pain."}, []),
    ({"patient_name": "Priya Nair", "patient_age": 54, "medications": "Clarithromycin 500 mg twice a day",
      "current_medications": "Simvastatin 40 mg", "notes": "Prescriber called about an alternative."},
     ["triage", "waiting_info"]),
    ({"patient_name": "Grace Kim", "patient_age": 29, "patient_allergies": "Penicillin",
      "medications": "Amoxicillin 500 mg"}, ["triage"]),
    ({"patient_name": "Marcus Lee", "patient_age": 45, "medications": "Metformin 500 mg",
      "current_medications": "Lisinopril 10 mg"}, ["triage", "ready_to_fill"]),
    ({"patient_name": "Elena Rossi", "patient_age": 61, "medications": "Potassium",
      "current_medications": "Lisinopril 20 mg"}, ["triage", "ready_to_fill", "filled"]),
    ({"patient_name": "Sam Whitfield", "patient_age": 38, "medications": "Hydrocodone",
      "current_medications": "Alprazolam 0.5 mg"},
     ["triage", "ready_to_fill", "filled", "dispensed", "completed"]),
]


def main() -> None:
    init_db()
    user = auth_service.get_or_create_demo_user()["username"]

    with SessionLocal() as db:
        total = db.query(DrugInteraction).count()
        manifest = db.get(DdiCsvIngestManifest, 1)
        if total < MIN_INTERACTIONS or manifest is None or manifest.ingest_complete != 1:
            sys.exit(f"Interaction data is incomplete: {total} rows")
        severe = detect_interactions(db, "clarithromycin", "simvastatin")
        if [item["severity"] for item in severe] != ["Contraindicated"]:
            sys.exit("Curated interactions were not applied")

        if db.query(Intake).count() == 0:
            for fields, steps in ORDERS:
                intake = intake_service.create_intake(db, IntakeCreate(**fields), created_by=user)
                for status in steps:
                    intake_service.update_status(db, intake.id, status, changed_by=user)
        orders = db.query(Intake).count()

    # One tidy file: no write-ahead log left beside it.
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text("PRAGMA wal_checkpoint(TRUNCATE)"))
        connection.execute(text("PRAGMA journal_mode=DELETE"))
        connection.execute(text("VACUUM"))
    engine.dispose()
    print(f"Demo database ready: {total} interactions, {orders} orders")


if __name__ == "__main__":
    main()

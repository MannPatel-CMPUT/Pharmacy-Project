"""Cases where a real interaction could be missed, or an unchecked medicine could look safe."""

import csv
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, Drug, DrugAlias, DrugInteraction
from schemas.intake import EvaluateIntakeRequest
from services.intake_service import evaluate_intake_interactions
from services.interaction_engine import detect_interactions, find_unrecognized
from services.normalization_service import normalize_token, split_medications

CURATED = Path(__file__).parent.parent / "fastapi" / "data" / "curated_interactions.csv"
KNOWN = list(csv.DictReader(CURATED.open()))


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(autoflush=False, bind=engine)()
    drugs = {}
    for name in sorted({row[side] for row in KNOWN for side in ("drug_a", "drug_b")} | {"metformin"}):
        drugs[name] = Drug(generic_name=name)
        session.add(drugs[name])
        session.flush()
        session.add(DrugAlias(drug_id=drugs[name].id, alias=name))
    for row in KNOWN:
        a, b = sorted((drugs[row["drug_a"]].id, drugs[row["drug_b"]].id))
        session.add(
            DrugInteraction(
                drug_a_id=a, drug_b_id=b, severity=row["severity"],
                description=row["clinical_effect"], source=row["source"],
            )
        )
    session.commit()
    yield session
    session.close()


def pairs(findings):
    return {frozenset((f["drug1"], f["drug2"])) for f in findings}


@pytest.mark.parametrize("row", KNOWN, ids=lambda r: f"{r['drug_a']}+{r['drug_b']}")
def test_known_interactions_are_found_with_their_severity(db, row):
    findings = detect_interactions(db, row["drug_a"], row["drug_b"])
    assert [f["severity"].lower() for f in findings] == [row["severity"]]


@pytest.mark.parametrize(
    "written",
    ["warfarin 5mg", "Warfarin 5 mg", "warfarin 2.5mg tablet", "warfarin 5 mg once daily",
     "warfarin 5mg po bid", "warfarin (5 mg)", "warfarin 5mg tablets twice a day"],
)
def test_a_dose_does_not_hide_an_interaction(db, written):
    assert pairs(detect_interactions(db, written, "ibuprofen 200 mg")) == {frozenset(("warfarin", "ibuprofen"))}


def test_new_medications_are_also_checked_against_each_other(db):
    found = pairs(detect_interactions(db, "warfarin, ibuprofen", "metformin"))
    assert found == {frozenset(("warfarin", "ibuprofen"))}


def test_numbers_that_belong_to_a_name_are_kept():
    assert split_medications("vitamin b12, omega-3, insulin human, technetium tc-99m") == [
        "vitamin b12", "omega-3", "insulin human", "technetium tc-99m",
    ]


def test_an_unknown_medicine_is_reported_instead_of_looking_safe(db):
    result = evaluate_intake_interactions(
        db, EvaluateIntakeRequest(patient_name="Test", medications="notarealdrug 10mg", current_medications="warfarin")
    )
    assert result["unrecognizedMedications"] == ["notarealdrug"]
    assert result["overallRisk"] == "Unknown"


def test_recognised_medicines_without_an_interaction_have_no_risk(db):
    result = evaluate_intake_interactions(
        db, EvaluateIntakeRequest(patient_name="Test", medications="metformin", current_medications="warfarin")
    )
    assert result["unrecognizedMedications"] == []
    assert result["overallRisk"] == "None"


def test_aspirin_is_found_under_its_other_name(db):
    acid = Drug(generic_name="acetylsalicylic acid")
    clopidogrel = Drug(generic_name="clopidogrel")
    db.add_all([Drug(generic_name="aspirin"), acid, clopidogrel])
    db.flush()
    a, b = sorted((acid.id, clopidogrel.id))
    db.add(DrugInteraction(drug_a_id=a, drug_b_id=b, severity="major", description="Bleeding", source="test"))
    db.commit()
    assert pairs(detect_interactions(db, "aspirin 81 mg", "clopidogrel")) == {frozenset(("aspirin", "clopidogrel"))}


def test_a_second_drug_in_one_entry_is_reported_not_dropped(db):
    assert find_unrecognized(db, "warfarin 5mg and ibuprofen 200mg") == ["warfarin and ibuprofen"]


def test_thousands_separator_is_not_a_new_medicine():
    assert split_medications("metformin 1,000 mg, warfarin") == ["metformin", "warfarin"]


def test_no_drug_in_the_dataset_is_renamed():
    path = CURATED.with_name("db_drug_interactions.csv")
    with path.open(encoding="utf-8-sig", newline="") as f:
        names = {row[side].lower() for row in csv.DictReader(f) for side in ("Drug 1", "Drug 2")}
    changed = [n for n in names if "," not in n and split_medications(n) != [normalize_token(n)]]
    assert len(names) > 1000
    assert changed == []

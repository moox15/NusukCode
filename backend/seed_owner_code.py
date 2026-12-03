"""Seed the owner's code as pending review, preserving attribution."""
from app.database import Base, SessionLocal, engine
from app.models import Code
from app.services import normalize_code, validate_code

OWNER_CODE = "NG-s6kI1KzY"
OWNER_LABEL = "Project owner"
Base.metadata.create_all(bind=engine)

if not validate_code(OWNER_CODE):
    raise SystemExit("Owner code does not match NG- plus 8 alphanumeric characters.")

with SessionLocal() as db:
    normalized = normalize_code(OWNER_CODE)
    existing = db.query(Code).filter_by(normalized_code=normalized).first()
    if existing:
        print("Owner code already exists; no changes made.")
    else:
        db.add(Code(code=OWNER_CODE, normalized_code=normalized, owner_label=OWNER_LABEL, status="pending"))
        db.commit()
        print("Owner code added with pending status.")

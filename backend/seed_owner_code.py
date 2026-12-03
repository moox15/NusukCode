"""Ensure the project owner's code exists and is publicly active."""
from app.database import Base, SessionLocal, engine
from app.models import Code
from app.services import normalize_code, validate_code

OWNER_CODE = "NG-s6kI1KzY"
OWNER_LABEL = "Project owner"

if not validate_code(OWNER_CODE):
    raise SystemExit("Owner code does not match NG- plus 8 alphanumeric characters.")

Base.metadata.create_all(bind=engine)

with SessionLocal() as db:
    normalized = normalize_code(OWNER_CODE)
    existing = db.query(Code).filter_by(normalized_code=normalized).first()
    if existing:
        existing.code = OWNER_CODE
        existing.owner_label = OWNER_LABEL
        existing.status = "active"
        db.commit()
        print("Owner code exists and is now active.")
    else:
        db.add(
            Code(
                code=OWNER_CODE,
                normalized_code=normalized,
                owner_label=OWNER_LABEL,
                status="active",
            )
        )
        db.commit()
        print("Owner code added and activated.")

import hashlib
import re
from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .database import get_db
from .models import Code, CodeEvent, Report
from .schemas import CodeCreate, CodeOut, CodeBulkCreate, CodeBulkResult, EventOut, ReportCreate
from .services import choose_fair_code, normalize_code, validate_code

router = APIRouter(prefix="/api/v1", tags=["codes"])

def visitor_hash(value: str | None) -> str | None:
    if value is None:
        return None
    if len(value) > 128 or not re.fullmatch(r"[A-Za-z0-9._:-]{8,128}", value):
        raise HTTPException(400, "Invalid visitor identifier.")
    return hashlib.sha256(value.encode()).hexdigest()

@router.get("/codes/rotate", response_model=CodeOut | None)
def rotate_code(x_visitor_id: str | None = Header(default=None), db: Session = Depends(get_db)):
    return choose_fair_code(db, visitor_hash(x_visitor_id))

@router.get("/codes", response_model=list[CodeOut])
def list_codes(db: Session = Depends(get_db)):
    return list(db.scalars(select(Code).where(Code.status == "active").order_by(Code.created_at.desc()).limit(100)).all())

@router.post("/codes", response_model=CodeOut, status_code=status.HTTP_201_CREATED)
def submit_code(payload: CodeCreate, db: Session = Depends(get_db)):
    value = payload.code.strip()
    if not validate_code(value):
        raise HTTPException(422, "Invalid code format. Expected NG- followed by 8 letters or digits.")
    normalized = normalize_code(value)
    if db.scalar(select(Code).where(Code.normalized_code == normalized)):
        raise HTTPException(409, "This code has already been submitted.")
    item = Code(code=value, normalized_code=normalized, owner_label=payload.owner_label, status="pending")
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This code has already been submitted.")
    db.refresh(item)
    return item


@router.post("/codes/bulk", response_model=CodeBulkResult, status_code=status.HTTP_201_CREATED)
def submit_codes_bulk(payload: CodeBulkCreate, db: Session = Depends(get_db)):
    # Extract exact NG-XXXXXXXX tokens from pasted messages or lists.
    matches = re.findall(r"(?i)(?<![A-Z0-9])NG-[A-Z0-9]+(?![A-Z0-9])", payload.text)
    if len(matches) > 50:
        raise HTTPException(422, "A maximum of 50 codes can be submitted at once.")
    unique: dict[str, str] = {}
    invalid = 0
    duplicates = 0
    for raw in matches:
        normalized = normalize_code(raw)
        if not validate_code(raw):
            invalid += 1
        elif normalized in unique:
            duplicates += 1
        else:
            unique[normalized] = raw.upper()

    submitted: list[Code] = []
    for normalized, raw in unique.items():
        exists = db.scalar(select(Code.id).where(Code.normalized_code == normalized))
        if exists:
            duplicates += 1
            continue
        item = Code(code=raw, normalized_code=normalized, owner_label=payload.owner_label, status="pending")
        db.add(item)
        submitted.append(item)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "One or more codes were submitted concurrently. Please retry the batch.")
    for item in submitted:
        db.refresh(item)
    return CodeBulkResult(
        found=len(matches),
        accepted=len(submitted),
        duplicates=duplicates,
        invalid=invalid,
        submitted=submitted,
    )

@router.post("/codes/{code_id}/copy", response_model=EventOut)
def record_copy(code_id: int, x_visitor_id: str | None = Header(default=None), db: Session = Depends(get_db)):
    item = db.get(Code, code_id)
    if not item or item.status != "active":
        raise HTTPException(404, "Active code not found.")
    item.copy_count += 1
    db.add(CodeEvent(code_id=code_id, event_type="copy", visitor_key=visitor_hash(x_visitor_id)))
    db.commit()
    return EventOut(ok=True, message="Copy event recorded; redemption is not confirmed.")

@router.post("/codes/{code_id}/reports", response_model=EventOut, status_code=201)
def report_code(code_id: int, payload: ReportCreate, x_visitor_id: str | None = Header(default=None), db: Session = Depends(get_db)):
    item = db.get(Code, code_id)
    if not item or item.status != "active":
        raise HTTPException(404, "Active code not found.")
    visitor_key = visitor_hash(x_visitor_id)
    if visitor_key and db.scalar(select(CodeEvent.id).where(
        CodeEvent.code_id == code_id,
        CodeEvent.event_type == "report",
        CodeEvent.visitor_key == visitor_key
    )):
        raise HTTPException(409, "You have already reported this code.")
    db.add(Report(code_id=code_id, reason=payload.reason.strip()))
    item.report_count += 1
    db.add(CodeEvent(code_id=code_id, event_type="report", visitor_key=visitor_key))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "You have already reported this code.")
    return EventOut(ok=True, message="Report submitted for review.")

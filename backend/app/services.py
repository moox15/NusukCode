import random
import re
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Code, CodeEvent

CODE_PATTERN = re.compile(r"^NG-[A-Za-z0-9]{8}$")

def normalize_code(value: str) -> str:
    return re.sub(r"\\s+", "", value).upper()

def validate_code(value: str) -> bool:
    return bool(CODE_PATTERN.fullmatch(value.strip()))

def choose_fair_code(db: Session) -> Code | None:
    candidates = list(db.scalars(select(Code).where(Code.status == "active")).all())
    if not candidates:
        return None
    minimum = min(item.shown_count for item in candidates)
    least_seen = [item for item in candidates if item.shown_count <= minimum + 1]
    chosen = random.choice(least_seen)
    chosen.shown_count += 1
    chosen.last_shown_at = datetime.now(timezone.utc)
    db.add(CodeEvent(code_id=chosen.id, event_type="shown"))
    db.commit()
    db.refresh(chosen)
    return chosen

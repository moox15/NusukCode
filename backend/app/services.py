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

def choose_fair_code(db: Session, visitor_key: str | None = None) -> Code | None:
    candidates = list(db.scalars(select(Code).where(Code.status == "active")).all())
    if not candidates:
        return None

    # Prefer codes this visitor has not previously seen or copied.
    if visitor_key:
        seen_ids = set(db.scalars(
            select(CodeEvent.code_id).where(
                CodeEvent.visitor_key == visitor_key,
                CodeEvent.event_type.in_(["shown", "copy"])
            )
        ).all())
        unseen = [item for item in candidates if item.id not in seen_ids]
        if unseen:
            candidates = unseen

    minimum = min(item.shown_count for item in candidates)
    least_seen = [item for item in candidates if item.shown_count <= minimum + 1]
    chosen = random.choice(least_seen)
    chosen.shown_count += 1
    chosen.last_shown_at = datetime.now(timezone.utc)
    db.add(CodeEvent(code_id=chosen.id, event_type="shown", visitor_key=visitor_key))
    db.commit()
    db.refresh(chosen)
    return chosen

"""Small local moderation helper; keep this off public API routes."""
import argparse
from sqlalchemy import select
from app.database import Base, SessionLocal, engine
from app.models import Code

parser = argparse.ArgumentParser(description="List pending codes or approve one by ID.")
parser.add_argument("--approve", type=int, help="Code ID to approve after manual review")
args = parser.parse_args()

Base.metadata.create_all(bind=engine)
with SessionLocal() as db:
    if args.approve is not None:
        item = db.get(Code, args.approve)
        if item is None:
            raise SystemExit("Code not found.")
        item.status = "active"
        db.commit()
        print(f"Approved code ID {item.id}.")
    else:
        items = db.scalars(select(Code).where(Code.status == "pending").order_by(Code.created_at.asc())).all()
        for item in items:
            print(f"ID={item.id} CODE={item.code} OWNER={item.owner_label or '-'} CREATED={item.created_at}")
        if not items:
            print("No pending codes.")

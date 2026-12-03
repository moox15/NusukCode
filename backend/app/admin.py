import os
import secrets
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .database import get_db
from .models import AdminAuditLog, Code, Report
from .schemas import AdminCodeStatus, AdminReportStatus, CodeOut

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])
bearer = HTTPBearer(auto_error=False)


def require_admin(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
    expected = os.getenv("ADMIN_API_KEY", "")
    if len(expected) < 32:
        raise HTTPException(status_code=503, detail="Admin access is not configured securely. Set ADMIN_API_KEY to a random secret of at least 32 characters.")
    if credentials is None or not secrets.compare_digest(credentials.credentials, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid admin credentials.")


@router.get("/stats", dependencies=[Depends(require_admin)])
def admin_stats(db: Session = Depends(get_db)):
    def count(model, *criteria):
        return db.scalar(select(func.count()).select_from(model).where(*criteria)) or 0

    return {
        "total_codes": count(Code),
        "pending_codes": count(Code, Code.status == "pending"),
        "active_codes": count(Code, Code.status == "active"),
        "rejected_codes": count(Code, Code.status == "rejected"),
        "open_reports": count(Report, Report.status == "open"),
        "total_copies": db.scalar(select(func.coalesce(func.sum(Code.copy_count), 0))) or 0,
        "total_views": db.scalar(select(func.coalesce(func.sum(Code.shown_count), 0))) or 0,
    }


@router.get("/codes/pending", response_model=list[CodeOut], dependencies=[Depends(require_admin)])
def pending_codes(db: Session = Depends(get_db)):
    return list(db.scalars(select(Code).where(Code.status == "pending").order_by(Code.created_at.asc()).limit(200)).all())


@router.patch("/codes/{code_id}/status", dependencies=[Depends(require_admin)])
def set_code_status(code_id: int, payload: AdminCodeStatus, request: Request, db: Session = Depends(get_db)):
    item = db.get(Code, code_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Code not found.")
    old_status = item.status
    item.status = payload.status
    db.add(AdminAuditLog(action="code.status_changed", target_type="code", target_id=item.id, old_value=old_status, new_value=item.status, client_ip=request.client.host if request.client else None))
    db.commit()
    return {"ok": True, "id": item.id, "status": item.status}


@router.get("/reports", dependencies=[Depends(require_admin)])
def list_reports(db: Session = Depends(get_db)):
    rows = db.execute(
        select(Report, Code.code).join(Code, Report.code_id == Code.id)
        .where(Report.status == "open").order_by(Report.created_at.asc()).limit(200)
    ).all()
    return [
        {"id": report.id, "code_id": report.code_id, "code": code, "reason": report.reason,
         "status": report.status, "created_at": report.created_at}
        for report, code in rows
    ]


@router.patch("/reports/{report_id}/status", dependencies=[Depends(require_admin)])
def set_report_status(report_id: int, payload: AdminReportStatus, request: Request, db: Session = Depends(get_db)):
    item = db.get(Report, report_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    old_status = item.status
    item.status = payload.status
    db.add(AdminAuditLog(action="report.status_changed", target_type="report", target_id=item.id, old_value=old_status, new_value=item.status, client_ip=request.client.host if request.client else None))
    db.commit()
    return {"ok": True, "id": item.id, "status": item.status}



@router.get("/audit-logs", dependencies=[Depends(require_admin)])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(AdminAuditLog).order_by(AdminAuditLog.created_at.desc()).limit(limit)
    ).all()
    return [
        {
            "id": row.id,
            "action": row.action,
            "target_type": row.target_type,
            "target_id": row.target_id,
            "old_value": row.old_value,
            "new_value": row.new_value,
            "client_ip": row.client_ip,
            "created_at": row.created_at,
        }
        for row in rows
    ]

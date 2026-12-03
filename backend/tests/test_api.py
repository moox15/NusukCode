from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models import Code, CodeEvent


def add_code(client, code: str, status: str = "active") -> int:
    # Insert through the dependency's test database session.
    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    item = Code(
        code=code,
        normalized_code=code.upper(),
        status=status,
        shown_count=0,
        copy_count=0,
        report_count=0,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    code_id = item.id
    try:
        next(generator)
    except StopIteration:
        pass
    return code_id


def test_submit_code_and_reject_duplicate(client):
    first = client.post("/api/v1/codes", json={"code": "NG-Ab12Cd34"})
    assert first.status_code == 201
    assert first.json()["status"] == "pending"

    duplicate = client.post("/api/v1/codes", json={"code": "NG-AB12CD34"})
    assert duplicate.status_code == 409


def test_bulk_extracts_codes_and_counts_duplicates_and_invalid(client):
    response = client.post(
        "/api/v1/codes/bulk",
        json={"text": "Use NG-Ab12Cd34 and NG-Zx98Yw76; repeated NG-AB12CD34 and NG-BAD"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["found"] == 4
    assert body["accepted"] == 2
    assert body["duplicates"] == 1
    assert body["invalid"] == 1


def test_bulk_rejects_more_than_50_matches(client):
    text = " ".join(f"NG-{i:08d}" for i in range(51))
    response = client.post("/api/v1/codes/bulk", json={"text": text})
    assert response.status_code == 422


def test_rotation_prefers_codes_not_seen_by_visitor(client):
    add_code(client, "NG-AAAA1111")
    add_code(client, "NG-BBBB2222")
    headers = {"X-Visitor-ID": "visitor-test-0001"}

    first = client.get("/api/v1/codes/rotate", headers=headers)
    second = client.get("/api/v1/codes/rotate", headers=headers)
    assert first.status_code == second.status_code == 200
    assert first.json()["id"] != second.json()["id"]


def test_invalid_visitor_identifier_is_rejected(client):
    response = client.get("/api/v1/codes/rotate", headers={"X-Visitor-ID": "bad"})
    assert response.status_code == 400


def test_report_is_deduplicated_per_visitor(client):
    code_id = add_code(client, "NG-CCCC3333")
    headers = {"X-Visitor-ID": "visitor-report-0001"}
    payload = {"reason": "Code does not work"}

    first = client.post(f"/api/v1/codes/{code_id}/reports", json=payload, headers=headers)
    second = client.post(f"/api/v1/codes/{code_id}/reports", json=payload, headers=headers)
    assert first.status_code == 201
    assert second.status_code == 409


def test_admin_requires_valid_bearer_key(client, admin_headers):
    assert client.get("/api/v1/admin/stats").status_code == 401
    response = client.get("/api/v1/admin/stats", headers=admin_headers)
    assert response.status_code == 200
    assert "total_codes" in response.json()


def test_admin_can_approve_pending_code(client, admin_headers):
    response = client.post("/api/v1/codes", json={"code": "NG-DDDD4444"})
    code_id = response.json()["id"]

    approved = client.patch(
        f"/api/v1/admin/codes/{code_id}/status",
        json={"status": "active"},
        headers=admin_headers,
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "active"


def test_database_prevents_duplicate_report_events_for_visitor(client):
    code_id = add_code(client, "NG-EEEE5555")
    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        db.add_all([
            CodeEvent(code_id=code_id, event_type="report", visitor_key="visitor-report-unique-0001"),
            CodeEvent(code_id=code_id, event_type="report", visitor_key="visitor-report-unique-0001"),
        ])
        try:
            db.commit()
            assert False, "Expected the database unique index to reject duplicate report events."
        except IntegrityError:
            db.rollback()
    finally:
        try:
            next(generator)
        except StopIteration:
            pass


def test_admin_rejects_weak_configured_secret(client, monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "too-short")
    response = client.get(
        "/api/v1/admin/stats",
        headers={"Authorization": "Bearer too-short"},
    )
    assert response.status_code == 503


def test_admin_status_changes_are_audited(client, admin_headers):
    submitted = client.post("/api/v1/codes", json={"code": "NG-FFFF6666"})
    code_id = submitted.json()["id"]

    changed = client.patch(
        f"/api/v1/admin/codes/{code_id}/status",
        json={"status": "active"},
        headers=admin_headers,
    )
    assert changed.status_code == 200

    logs = client.get("/api/v1/admin/audit-logs", headers=admin_headers)
    assert logs.status_code == 200
    assert any(
        row["action"] == "code.status_changed"
        and row["target_id"] == code_id
        and row["old_value"] == "pending"
        and row["new_value"] == "active"
        for row in logs.json()
    )

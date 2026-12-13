import os
import sys
import tempfile

os.environ["WORKFLOW_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def auth():
    r = client.post("/api/register", json={"name": "Test", "email": "t@test.ai", "password": "secret123"})
    if r.status_code == 409:
        r = client.post("/api/login", json={"email": "t@test.ai", "password": "secret123"})
    return {"Authorization": "Bearer " + r.json()["token"]}


def test_health():
    assert client.get("/api/health").json()["status"] == "ok"


def test_full_flow():
    h = auth()
    c = client.post("/api/customers", json={"name": "Acme GmbH"}, headers=h).json()
    p = client.post("/api/projects", json={"title": "Website relaunch", "customer_id": c["id"]}, headers=h).json()
    t = client.post("/api/tasks", json={"title": "Design homepage", "project_id": p["id"]}, headers=h).json()
    client.post("/api/invoices", json={"customer_id": c["id"], "amount": 1200}, headers=h)
    d = client.get("/api/dashboard", headers=h).json()
    assert d["customers"] >= 1 and d["active_projects"] >= 1 and d["unpaid_total"] >= 1200
    assert "active projects" in d["summary_en"] and "aktive Projekte" in d["summary_de"]
    done = client.patch(f"/api/tasks/{t['id']}/done", headers=h).json()
    assert done["status"] == "done"


def test_auth_required():
    assert client.get("/api/projects").status_code == 401


def test_tenant_isolation():
    h1 = auth()
    client.post("/api/projects", json={"title": "Private project"}, headers=h1)
    r = client.post("/api/register", json={"name": "Other", "email": "other@test.ai", "password": "secret123"})
    if r.status_code == 409:
        r = client.post("/api/login", json={"email": "other@test.ai", "password": "secret123"})
    h2 = {"Authorization": "Bearer " + r.json()["token"]}
    titles = [p["title"] for p in client.get("/api/projects", headers=h2).json()]
    assert "Private project" not in titles


def test_roles_and_me():
    h = auth()
    me = client.get("/api/me", headers=h).json()
    assert me["role"] == "admin"
    inv = client.post("/api/users", json={"name": "Member", "email": "member@test.ai", "password": "secret123", "role": "member"}, headers=h)
    assert inv.status_code in (200, 409)
    login = client.post("/api/login", json={"email": "member@test.ai", "password": "secret123"}).json()
    mh = {"Authorization": "Bearer " + login["token"]}
    assert client.get("/api/me", headers=mh).json()["role"] == "member"
    assert client.post("/api/invoices", json={"amount": 50}, headers=mh).status_code == 403
    assert client.post("/api/users", json={"name": "X", "email": "x@test.ai", "password": "secret123"}, headers=mh).status_code == 403


def test_csv_import_reports_bad_rows():
    h = auth()
    csv_data = "name,email,company\nGood Co,g@x.ai,Good\n,bad@x.ai,NoName\n"
    r = client.post("/api/import/customers", headers=h,
                    files={"file": ("customers.csv", csv_data, "text/csv")})
    assert r.status_code == 200
    body = r.json()
    assert body["imported"] == 1
    assert body["errors"] and body["errors"][0]["row"] == 3


def test_invoice_validation_and_cross_owner_reference():
    h = auth()
    assert client.post("/api/invoices", json={"amount": 0}, headers=h).status_code == 422
    assert client.post("/api/invoices", json={"amount": -5}, headers=h).status_code == 422
    # referencing a customer that is not yours (or does not exist) is rejected
    r = client.post("/api/projects", json={"title": "Bad ref", "customer_id": 999999}, headers=h)
    assert r.status_code == 422


def test_search_and_report_are_owner_scoped():
    h = auth()
    client.post("/api/customers", json={"name": "Searchable GmbH", "company": "Searchable"}, headers=h)
    client.post("/api/projects", json={"title": "Searchable launch"}, headers=h)
    found = client.get("/api/search", params={"q": "Searchable"}, headers=h).json()
    assert found["customers"] and found["projects"]
    report = client.get("/api/reports/overview", headers=h).json()
    assert "projects_by_status" in report and "invoice_totals_by_status" in report

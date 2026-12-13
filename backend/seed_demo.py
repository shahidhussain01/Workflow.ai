"""Create demo data through the public API logic for screenshots and demos."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
r = client.post("/api/register", json={"name": "Demo User", "email": "demo@workflow.ai", "password": "demo1234"})
if r.status_code == 409:
    r = client.post("/api/login", json={"email": "demo@workflow.ai", "password": "demo1234"})
h = {"Authorization": "Bearer " + r.json()["token"]}
c = client.post("/api/customers", json={"name": "Acme GmbH", "company": "Acme"}, headers=h).json()
p = client.post("/api/projects", json={"title": "Website relaunch", "customer_id": c["id"]}, headers=h).json()
client.post("/api/tasks", json={"title": "Design homepage", "project_id": p["id"]}, headers=h)
client.post("/api/tasks", json={"title": "Write API tests", "project_id": p["id"]}, headers=h)
client.post("/api/invoices", json={"customer_id": c["id"], "amount": 2400}, headers=h)
print(client.get("/api/dashboard", headers=h).json())

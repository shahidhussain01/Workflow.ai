"""WorkFlow AI v0.1 — business operations software.

Full-stack career project: FastAPI + SQLite (PostgreSQL-ready schema),
token auth with hashed passwords, projects/tasks/customers/invoices,
CSV import, dashboard statistics and a rule-based AI-style summary
in English and German.
"""
import csv
import hashlib
import io
import os
import secrets
import sqlite3
from contextlib import closing
from datetime import date

from fastapi import Depends, FastAPI, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

DB_PATH = os.environ.get("WORKFLOW_DB", os.path.join(os.path.dirname(__file__), "..", "workflow.db"))
FRONTEND = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")

app = FastAPI(title="WorkFlow AI", version="0.1.0")


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with closing(db()) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users(
                id INTEGER PRIMARY KEY, email TEXT UNIQUE, password_hash TEXT,
                name TEXT, role TEXT DEFAULT 'admin', token TEXT);
            CREATE TABLE IF NOT EXISTS customers(
                id INTEGER PRIMARY KEY, owner_id INTEGER, name TEXT, email TEXT, company TEXT);
            CREATE TABLE IF NOT EXISTS projects(
                id INTEGER PRIMARY KEY, owner_id INTEGER, customer_id INTEGER,
                title TEXT, status TEXT DEFAULT 'active', due_date TEXT);
            CREATE TABLE IF NOT EXISTS tasks(
                id INTEGER PRIMARY KEY, owner_id INTEGER, project_id INTEGER,
                title TEXT, status TEXT DEFAULT 'todo', due_date TEXT);
            CREATE TABLE IF NOT EXISTS invoices(
                id INTEGER PRIMARY KEY, owner_id INTEGER, customer_id INTEGER,
                amount REAL, status TEXT DEFAULT 'unpaid', due_date TEXT);
            CREATE TABLE IF NOT EXISTS audit_log(
                id INTEGER PRIMARY KEY, owner_id INTEGER, action TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            """
        )
        conn.commit()


init_db()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)  # unique salt per user
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    if "$" not in stored:  # legacy fixed-salt hash from early v0.1
        legacy = hashlib.pbkdf2_hmac("sha256", password.encode(), b"workflow-ai", 100_000).hex()
        return secrets.compare_digest(legacy, stored)
    salt, digest = stored.split("$", 1)
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return secrets.compare_digest(candidate, digest)


def audit(conn, owner_id, action):
    conn.execute("INSERT INTO audit_log(owner_id, action) VALUES (?, ?)", (owner_id, action))


class Register(BaseModel):
    name: str
    email: str
    password: str


class Login(BaseModel):
    email: str
    password: str


class Customer(BaseModel):
    name: str
    email: str = ""
    company: str = ""


class Project(BaseModel):
    title: str
    customer_id: int | None = None
    due_date: str = ""


class Task(BaseModel):
    title: str
    project_id: int | None = None
    due_date: str = ""


class Invoice(BaseModel):
    customer_id: int | None = None
    amount: float
    due_date: str = ""


class Invite(BaseModel):
    name: str
    email: str
    password: str
    role: str = "member"


def current_user(authorization: str = Header(default="")):
    token = authorization.replace("Bearer ", "").strip()
    if not token:
        raise HTTPException(401, "Login required")
    with closing(db()) as conn:
        row = conn.execute("SELECT * FROM users WHERE token=?", (token,)).fetchone()
    if not row:
        raise HTTPException(401, "Invalid token")
    return dict(row)


@app.get("/api/health")
def health():
    return {"status": "ok", "app": "WorkFlow AI", "version": "0.1.0"}


@app.post("/api/register")
def register(data: Register):
    token = secrets.token_hex(24)
    with closing(db()) as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users(email, password_hash, name, token) VALUES (?,?,?,?)",
                (data.email.lower(), hash_password(data.password), data.name, token),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Email already registered")
        audit(conn, cur.lastrowid, "register")
        conn.commit()
    return {"token": token, "name": data.name, "email": data.email.lower()}


@app.post("/api/login")
def login(data: Login):
    with closing(db()) as conn:
        row = conn.execute("SELECT * FROM users WHERE email=?", (data.email.lower(),)).fetchone()
        if not row or not verify_password(data.password, row["password_hash"]):
            raise HTTPException(401, "Wrong email or password")
        token = secrets.token_hex(24)
        conn.execute("UPDATE users SET token=? WHERE id=?", (token, row["id"]))
        audit(conn, row["id"], "login")
        conn.commit()
    return {"token": token, "name": row["name"], "email": row["email"]}


def create(table, fields, values, user):
    with closing(db()) as conn:
        cols = ",".join(fields)
        marks = ",".join("?" * len(fields))
        cur = conn.execute(f"INSERT INTO {table}({cols}) VALUES ({marks})", values)
        audit(conn, user["id"], f"create {table} #{cur.lastrowid}")
        conn.commit()
        row = conn.execute(f"SELECT * FROM {table} WHERE id=?", (cur.lastrowid,)).fetchone()
    return dict(row)


def list_rows(table, user):
    with closing(db()) as conn:
        rows = conn.execute(
            f"SELECT * FROM {table} WHERE owner_id=? ORDER BY id DESC", (user["id"],)
        ).fetchall()
    return [dict(r) for r in rows]


def require_owned(table, record_id, user):
    """A record may only reference the same owner's customers/projects."""
    if record_id is None:
        return
    with closing(db()) as conn:
        row = conn.execute(
            f"SELECT id FROM {table} WHERE id=? AND owner_id=?", (record_id, user["id"])).fetchone()
    if not row:
        raise HTTPException(422, f"{table[:-1].title()} not found for this account")


@app.get("/api/me")
def me(user=Depends(current_user)):
    return {"id": user["id"], "name": user["name"], "email": user["email"], "role": user["role"]}


@app.post("/api/users")
def invite_user(data: Invite, user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admin role required")
    if data.role not in ("admin", "member"):
        raise HTTPException(422, "Role must be admin or member")
    token = secrets.token_hex(24)
    with closing(db()) as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users(email, password_hash, name, role, token) VALUES (?,?,?,?,?)",
                (data.email.lower(), hash_password(data.password), data.name, data.role, token),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Email already registered")
        audit(conn, user["id"], f"invite user #{cur.lastrowid} as {data.role}")
        conn.commit()
    return {"id": cur.lastrowid, "name": data.name, "email": data.email.lower(), "role": data.role}


@app.post("/api/customers")
def add_customer(data: Customer, user=Depends(current_user)):
    return create("customers", ["owner_id", "name", "email", "company"],
                  [user["id"], data.name, data.email, data.company], user)


@app.get("/api/customers")
def get_customers(user=Depends(current_user)):
    return list_rows("customers", user)


@app.post("/api/projects")
def add_project(data: Project, user=Depends(current_user)):
    require_owned("customers", data.customer_id, user)
    return create("projects", ["owner_id", "customer_id", "title", "due_date"],
                  [user["id"], data.customer_id, data.title, data.due_date], user)


@app.get("/api/projects")
def get_projects(user=Depends(current_user)):
    return list_rows("projects", user)


@app.post("/api/tasks")
def add_task(data: Task, user=Depends(current_user)):
    require_owned("projects", data.project_id, user)
    return create("tasks", ["owner_id", "project_id", "title", "due_date"],
                  [user["id"], data.project_id, data.title, data.due_date], user)


@app.get("/api/tasks")
def get_tasks(user=Depends(current_user)):
    return list_rows("tasks", user)


@app.patch("/api/tasks/{task_id}/done")
def complete_task(task_id: int, user=Depends(current_user)):
    with closing(db()) as conn:
        cur = conn.execute(
            "UPDATE tasks SET status='done' WHERE id=? AND owner_id=?", (task_id, user["id"]))
        if cur.rowcount == 0:
            raise HTTPException(404, "Task not found")
        audit(conn, user["id"], f"complete task #{task_id}")
        conn.commit()
    return {"id": task_id, "status": "done"}


@app.post("/api/invoices")
def add_invoice(data: Invoice, user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admin role required for invoices")
    if data.amount <= 0:
        raise HTTPException(422, "Invoice amount must be positive")
    require_owned("customers", data.customer_id, user)
    amount = round(data.amount * 100) / 100  # store to exact cents
    return create("invoices", ["owner_id", "customer_id", "amount", "due_date"],
                  [user["id"], data.customer_id, amount, data.due_date], user)


@app.get("/api/invoices")
def get_invoices(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admin role required for invoices")
    return list_rows("invoices", user)


@app.post("/api/import/customers")
async def import_customers(file: UploadFile, user=Depends(current_user)):
    text = (await file.read()).decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    added = 0
    errors = []
    with closing(db()) as conn:
        for i, r in enumerate(rows, start=2):
            name = (r.get("name") or "").strip()
            if not name:
                errors.append({"row": i, "reason": "missing name"})
                continue
            conn.execute(
                "INSERT INTO customers(owner_id, name, email, company) VALUES (?,?,?,?)",
                (user["id"], name, r.get("email", ""), r.get("company", "")),
            )
            added += 1
        audit(conn, user["id"], f"csv import customers x{added}")
        conn.commit()
    return {"imported": added, "errors": errors}


@app.get("/api/search")
def search(q: str = "", user=Depends(current_user)):
    """Search customers, projects and tasks by text. Owner-scoped only."""
    term = f"%{q.strip()}%"
    with closing(db()) as conn:
        def rows(sql):
            return [dict(r) for r in conn.execute(sql, (user["id"], term, term)).fetchall()]
        return {
            "customers": rows("SELECT * FROM customers WHERE owner_id=? AND (name LIKE ? OR company LIKE ?) ORDER BY id DESC"),
            "projects": rows("SELECT * FROM projects WHERE owner_id=? AND (title LIKE ? OR status LIKE ?) ORDER BY id DESC"),
            "tasks": rows("SELECT * FROM tasks WHERE owner_id=? AND (title LIKE ? OR status LIKE ?) ORDER BY id DESC"),
        }


@app.get("/api/reports/overview")
def report_overview(user=Depends(current_user)):
    """Business report: project status, task status and invoice totals."""
    with closing(db()) as conn:
        def grouped(table, column):
            return {r[0]: r[1] for r in conn.execute(
                f"SELECT {column}, COUNT(*) FROM {table} WHERE owner_id=? GROUP BY {column}",
                (user["id"],)).fetchall()}
        invoice_totals = {r[0]: round(r[1], 2) for r in conn.execute(
            "SELECT status, COALESCE(SUM(amount),0) FROM invoices WHERE owner_id=? GROUP BY status",
            (user["id"],)).fetchall()}
        return {
            "projects_by_status": grouped("projects", "status"),
            "tasks_by_status": grouped("tasks", "status"),
            "invoice_totals_by_status": invoice_totals,
        }


@app.get("/api/dashboard")
def dashboard(user=Depends(current_user)):
    today = date.today().isoformat()
    with closing(db()) as conn:
        def count(sql, *args):
            return conn.execute(sql, args).fetchone()[0]
        stats = {
            "customers": count("SELECT COUNT(*) FROM customers WHERE owner_id=?", user["id"]),
            "active_projects": count(
                "SELECT COUNT(*) FROM projects WHERE owner_id=? AND status='active'", user["id"]),
            "open_tasks": count(
                "SELECT COUNT(*) FROM tasks WHERE owner_id=? AND status!='done'", user["id"]),
            "overdue_tasks": count(
                "SELECT COUNT(*) FROM tasks WHERE owner_id=? AND status!='done' AND due_date<? AND due_date!=''",
                user["id"], today),
            "unpaid_total": count(
                "SELECT COALESCE(SUM(amount),0) FROM invoices WHERE owner_id=? AND status='unpaid'",
                user["id"]),
        }
    stats["summary_en"] = (
        f"You have {stats['active_projects']} active projects, {stats['open_tasks']} open tasks "
        f"({stats['overdue_tasks']} overdue) and {stats['unpaid_total']:.2f} in unpaid invoices."
    )
    stats["summary_de"] = (
        f"Sie haben {stats['active_projects']} aktive Projekte, {stats['open_tasks']} offene Aufgaben "
        f"({stats['overdue_tasks']} überfällig) und {stats['unpaid_total']:.2f} an unbezahlten Rechnungen."
    )
    return stats


@app.get("/")
def index():
    return FileResponse(os.path.join(FRONTEND, "index.html"))


if os.path.isdir(FRONTEND):
    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")

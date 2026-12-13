# WorkFlow AI — Interview Explanation Notes

Simple answers Sahi can learn and say in his own words. Do not memorise
word-for-word; understand each idea, then explain it.

## 30-second introduction (English)

"WorkFlow AI is a full-stack business operations application I am building.
A company can register, log in, and manage customers, projects, tasks and
invoices. It also imports customers from a CSV file, shows dashboard
statistics, and creates a short business summary in English and German.
The backend is Python with FastAPI. I built a React and TypeScript
frontend, and I use automated tests, Docker and GitHub Actions."

## 30-second introduction (German, simple)

"WorkFlow AI ist eine Web-Anwendung für kleine Firmen. Eine Firma kann
Kunden, Projekte, Aufgaben und Rechnungen verwalten. Das Backend ist mit
Python und FastAPI gebaut. Ich habe auch ein Frontend mit React und
TypeScript gebaut. Ich benutze Tests, Docker und GitHub Actions."

## Questions an interviewer may ask

**Why did you build this?**
Small companies often keep customers, tasks and invoices in separate
files. WorkFlow AI puts them in one system and shows what needs attention:
open tasks, overdue tasks and unpaid invoices.

**How does login work?**
The password is never stored as plain text. It is hashed with PBKDF2
and a unique random salt for every user.
After login, the server gives the user a token. The frontend sends this
token with each request, so the server knows who is asking.

**What are admin and member roles?**
An admin can invite users and manage invoices. A member can work with
projects and tasks but cannot manage invoices or invite users. The API
returns HTTP 403 when a member tries an admin action. A test checks this.

**How do you protect one company's data from another?**
Every business record belongs to an owner, and queries filter by that
owner. A project or invoice can only reference your own customers, and a
task only your own projects. An automated tenant-isolation test proves
one user cannot see another user's data. Honest limit: an invited member
does not yet share the admin's workspace; a shared company model is a
later stage.

**What happens when a CSV file has bad rows?**
Good rows are imported. Bad rows are not silently lost: the API returns
each bad row number with the reason, for example a missing customer name.

**Why SQLite now and PostgreSQL later?**
SQLite keeps version 0.1 easy to run anywhere. PostgreSQL is the
deployment target and is already defined in Docker Compose with a health
check. I will not claim the PostgreSQL migration is finished until it is
run and tested live.

**Is the AI summary real AI?**
Honest answer: version 0.1 uses rules on aggregate numbers only, such as
counts of overdue tasks and the unpaid total. It never uses customer
names or emails. A learned model is a later stage, and the summary can
fall back to these rules if a model is unavailable.

**How do you know the code works?**
Seven automated pytest tests cover the full flow, login protection,
tenant isolation, role permissions, CSV error reporting, invoice
validation and cross-owner reference rejection. GitHub Actions runs
the tests and builds the Docker image on every push.

**What is not finished yet?**
PostgreSQL migration with Alembic, splitting the backend into modules,
serving the React frontend from the backend, React pages and components,
screenshots and a demo recording, and live deployment. The APIs support
create and list, plus completing a task; edit and delete are not built yet. Money is still stored as a float in version 0.1 and will move
to integer cents before production use.

**What would you build next?**
First PostgreSQL with migrations, then a cleaner React structure, then
deployment so anyone can open a live demo.

## Words to know

- **API**: the way the frontend and backend talk to each other.
- **REST**: API design using URLs and HTTP methods like GET and POST.
- **Hashing**: turning a password into a one-way code for safe storage.
- **Token**: a secret key the server gives after login.
- **403 Forbidden**: the server understood you, but you are not allowed.
- **Tenant**: one company using the system, separate from other companies.
- **CI (GitHub Actions)**: automatic tests and Docker build on every push.
- **Docker**: packaging the app so it runs the same on any computer.

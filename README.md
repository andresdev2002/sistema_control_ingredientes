# Ingredient Weighing Traceability System

[![CI](https://github.com/andresdev2002/sistema_control_ingredientes/actions/workflows/ci.yml/badge.svg)](https://github.com/andresdev2002/sistema_control_ingredientes/actions/workflows/ci.yml)

A full-stack web app that replaces a **paper ingredient-weighing record** (form FO-PFTO 0057) on a food-manufacturing production line. Every bag of raw material that is received, weighed and consumed is tracked from the warehouse to the signed production record, with role-based access and an audit trail.

I built it from a real problem I see every day working as a production operator: weights written by hand, lots copied from labels, stock balances kept on paper, and signatures collected at the end of the shift. This app captures each weighing at the moment it happens and keeps the stock balance of every bag up to date.

**Stack:** Python · FastAPI · PostgreSQL · SQLAlchemy · Alembic · JWT · pytest · React 18 · Vite · Material UI · GitHub Actions

---

## What it does

| Role | Can do |
|---|---|
| **Line leader** (`LIDER`) | Manage users and the material master, register incoming bags (each gets a barcode), open and close production orders, generate the weighing record for a closed order and sign it. |
| **Operator** (`OPERARIO`) | Scan a bag's barcode, see its material, lot and available quantity, and register the weight consumed for an open order. Read-only access to orders, stock, materials and receipts. |
| **Quality** (`CALIDAD`) | Review orders, consumptions and records, and add the quality sign-off after the leader has signed. |

Main flow:

1. The leader registers a **receipt** (material, SAP lot, supplier lot, expiry date, quantity). The system creates a **stock balance** for that bag with its own barcode.
2. The leader opens a **production order**.
3. The operator scans the bag and enters the weight. The backend rounds it to the scale's 0.02 kg step, subtracts it from the bag's balance and stores a **consumption record** with a snapshot of the lot data. A bag that reaches zero is marked `AGOTADO` (empty).
4. The leader closes the order and generates the **weighing record** (the digital FO-PFTO 0057).
5. The leader signs it, then Quality signs it. Status goes `PENDIENTE → FIRMADO_LIDER → COMPLETO`.

The home screen is different for each role: low-stock bags, bags about to expire, open orders, records waiting for a signature and today's consumption.

## Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI[React 18 + MUI SPA]
    end
    subgraph Backend [FastAPI]
        R[Routers /api/*] --> S[Services<br/>business rules]
        S --> M[SQLAlchemy models]
        D[deps.py<br/>JWT + require_rol] --> R
    end
    UI -- JSON over HTTP<br/>Bearer token --> R
    M --> DB[(PostgreSQL)]
    A[Alembic] --> DB
```

```mermaid
erDiagram
    material_maestro ||--o{ recepciones : "received as"
    recepciones ||--|| saldos : "creates"
    saldos ||--o{ registros_consumo : "consumed in"
    ordenes_produccion ||--o{ registros_consumo : "groups"
    ordenes_produccion ||--o| formatos_fo_pfto_0057 : "documented by"
    usuarios ||--o{ registros_consumo : "weighs"
```

Backend layout (`backend/app`): one model, one schema, one service and one router per entity. Routers only handle HTTP; all business rules live in `services/`. Permissions are declared per endpoint with `require_rol(...)`.

Frontend layout (`frontend/src`): `api/` (one module per resource on top of a small `fetch` client), `context/` (auth), `components/`, `pages/` and `utils/`.

## Key design decisions

- **Audit snapshot.** Each consumption stores a copy of the SAP code, lots and expiry date at the moment of weighing, instead of only foreign keys. The signed record must not change if master data is edited later.
- **Traceability of balances.** Every stock balance points to the receipt it came from (`origen_recepcion_id`), so any consumption can be traced back to the original bag and supplier lot.
- **Weight rounding confirmed with the plant.** `round(weight / 0.02) * 0.02` with `ROUND_HALF_UP`, using `Decimal`, never floats. The scale only prints even hundredths, so the system matches the device.
- **Row locking.** Registering a consumption locks the order and then the balance (`SELECT ... FOR UPDATE`, always in that order) inside one transaction, to prevent two operators from driving a balance negative.
- **Derived status.** The record status is computed from the two signature flags, so it can never get out of sync with them.
- **Roles enforced on the server.** The UI hides what a role cannot do, but the backend decides (403). Passwords are hashed with bcrypt and never returned.
- **Isolated tests.** Each test runs inside a transaction that is rolled back at the end, against a real PostgreSQL database.

## Run it locally

Requirements: Python 3.12+, Node 22, PostgreSQL 14+.

### 1. Database and backend

```bash
createdb ingredientes                     # or create it from pgAdmin
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env`:

```
DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/ingredientes
SECRET_KEY=any-long-random-string
```

Create the schema, mark Alembic as up to date, load demo data and start the API:

```bash
python -m scripts.init_db
alembic stamp head
python -m scripts.seed_demo               # optional, fictional demo data
uvicorn app.main:app --reload             # http://127.0.0.1:8000/docs
```

Demo users created by `seed_demo` (password `demo1234`): `1001` leader, `2001` and `2002` operators, `3001` quality. All names, materials and lots are fictional.

### 2. Frontend

```bash
cd frontend
cp .env.example .env.local                # VITE_API_URL=http://127.0.0.1:8000/api
npm install
npm run dev                               # http://localhost:5173
```

If the frontend runs on another origin, add it to the backend's `CORS_ORIGINS` variable (comma-separated).

## Tests and CI

```bash
cd backend && pytest -q                   # 74 tests, needs DATABASE_URL and SECRET_KEY
cd frontend && npm run lint && npm run build
```

GitHub Actions runs both on every push to `main` and on every pull request: the backend suite against a PostgreSQL 16 service container, and lint plus a production build for the frontend.

## API overview

All routes are under `/api`; interactive docs at `/docs`.

| Resource | Endpoints |
|---|---|
| Auth | `POST /auth/login` |
| Users | `GET/POST /usuarios`, `GET /usuarios/me`, `PATCH /usuarios/{id}` |
| Material master | `GET/POST /material-maestro`, `GET/PATCH /material-maestro/{codigo_sap}` |
| Receipts | `GET/POST /recepciones` |
| Stock balances | `GET /saldos`, `GET /saldos/{codigo_barras}` |
| Production orders | `GET/POST /ordenes-produccion`, `GET/PATCH /ordenes-produccion/{id}` |
| Consumptions | `GET/POST /consumos` |
| Weighing records | `GET/POST /formatos`, `GET /formatos/{id}`, `POST /formatos/{id}/firmar-lider`, `POST /formatos/{id}/firmar-calidad` |

## Known limitations and future work

- **PDF export** of the signed record is not implemented yet (`pdf_path` stays empty).
- **Leftover re-labeling:** the data model has fields for creating a new child balance from what is left in a bag, but the flow is not built; consumptions only decrease the existing balance.
- **No pagination:** the home screen and stock page load full lists and compute indicators in the browser. With real volumes this should move to a summary endpoint or paginated queries.
- **Concurrency not load-tested:** row locking is in place, but there is no test with two real parallel transactions.
- **Alert thresholds are assumptions:** "low stock" (≤ 20 % of the received quantity) and "about to expire" (≤ 30 days) still need confirmation from the plant.
- **No frontend automated tests** yet; the frontend is checked with lint, build and a manual test checklist per role (see `CLAUDE.md`).
- The first Alembic migration assumes the tables already existed, so a fresh database is created with `scripts/init_db.py` and then stamped.

## Author

**Andrés Calderón** · Systems Engineering student and software development technologist, moving into data engineering.
[LinkedIn](https://www.linkedin.com/in/agco2002)

# Ingredient Weighing Traceability System

[![CI](https://github.com/andresdev2002/sistema_control_ingredientes/actions/workflows/ci.yml/badge.svg)](https://github.com/andresdev2002/sistema_control_ingredientes/actions/workflows/ci.yml)

> **En español:** Soy operario de producción en una planta de alimentos y construí esta aplicación web para reemplazar el formato en papel donde se registra el pesaje de ingredientes. Cada bulto de materia prima queda trazado desde que llega al almacén hasta que se consume en una orden, y el registro queda firmado por el líder y por calidad. Backend en FastAPI y PostgreSQL, frontend en React. El resto de este documento está en inglés.

---

## Why I built this

I work as a production operator at a food plant. Before a batch starts, someone has to weigh every ingredient that goes into it and write it down: the material, the lot printed on the bag, the weight on the scale, the shift. All of that goes on a paper form. At the end of the shift the line leader signs it, and later the quality team signs it too.

I saw the same problems almost every day:

- Weights and lot numbers are copied by hand, so one typo can break the traceability of a whole batch.
- Nobody really knows how much is left in an open bag until someone weighs it again.
- When quality asks "which supplier lot went into this order?", the answer is in a folder somewhere.
- Signatures happen at the end, so mistakes are found late.

So I decided to build the tool I wished we had. The idea is simple: **capture each weighing at the moment it happens, keep the balance of every bag up to date, and turn the paper form into a record that can be reviewed and signed in the app.**

## How it works, in plain words

There are three kinds of users, the same three that handle the paper form today:

| Who | What they do in the app |
|---|---|
| **Line leader** | Registers the bags that arrive (each one gets its own barcode), opens and closes production orders, manages users and materials, and signs the final record. |
| **Operator** | Scans a bag, sees what it is and how much is left, puts it on the scale and registers the weight for the current order. |
| **Quality** | Reviews orders and weighings, and adds the final sign-off once the leader has signed. |

A normal day looks like this:

1. A bag of raw material arrives. The leader registers it: material, lot, supplier lot, expiry date and quantity. The app gives it a barcode.
2. The leader opens a production order for the shift.
3. The operator scans the bag, the app shows the material and the quantity left, and the operator enters the weight from the scale. The app subtracts it from the bag. When a bag reaches zero, it is marked as empty and can't be used again.
4. When the order is done, the leader closes it and generates the digital version of the weighing form.
5. The leader signs it, then quality signs it. The record moves from *pending* to *signed by leader* to *complete*.

Each role also gets a home screen with what matters to them: bags running low, bags close to expiry, open orders, records waiting for a signature and what was weighed today.

## Screenshots

All data in these screenshots is test data I entered while building the app.

**Home screen for the line leader.** Bags running low, bags close to expiry, open orders and the latest weighings.

![Home screen for the line leader](docs/capturas/01-inicio.png)

**Registering a weighing.** The operator picks the order and shift, scans the bag and types the weight from the scale.

![Registering a weighing](docs/capturas/02-registrar-consumo.png)

**Weighing history.** Each row keeps the lot data, the weight captured, the rounded weight and what was left in the bag.

![Weighing history](docs/capturas/04-consumos.png)

**Bag balances.** How much is left in each bag; red rows are expired.

![Bag balances](docs/capturas/08-saldos.png)

The other screens (orders, signed records, materials, receipts and users) are in [docs/capturas](docs/capturas).

## What I learned

This is my first full project built around a real process I know from the inside. A few things were harder than I expected:

- **Rounding is a business rule, not a detail.** The scale only prints even hundredths (0.02 kg steps). I confirmed the rule with the plant and implemented it with `Decimal`, never floats, so the app matches what the scale prints.
- **An audit record must not change later.** Each weighing stores a copy of the lot data at that moment, so editing a material later doesn't rewrite history.
- **Two people can scan the same bag at the same time.** I used row locks in the database so a bag's balance can't go negative.
- **The data is the real product.** Once every weighing is stored with its lot, order, shift and user, a question like "where did this supplier lot go?" becomes a simple query. That is a big part of why I'm moving toward data engineering.

---

## Technical overview

**Stack:** Python, FastAPI, PostgreSQL, SQLAlchemy, Alembic, JWT auth with bcrypt, pytest, React 18, Vite, Material UI, GitHub Actions.

### Architecture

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

### Data model

```mermaid
erDiagram
    material_maestro ||--o{ recepciones : "received as"
    recepciones ||--|| saldos : "creates"
    saldos ||--o{ registros_consumo : "consumed in"
    ordenes_produccion ||--o{ registros_consumo : "groups"
    ordenes_produccion ||--o| formatos_fo_pfto_0057 : "documented by"
    usuarios ||--o{ registros_consumo : "weighs"
```

Table and field names are in Spanish because they follow the words used on the production floor.

### How the code is organized

- `backend/app`: one model, one schema, one service and one router per entity. Routers only deal with HTTP, and business rules live in `services/`. Each endpoint declares which roles can use it with `require_rol(...)`.
- `frontend/src`: `api/` (one module per resource on top of a small `fetch` client), `context/` (login state), `components/`, `pages/` and `utils/`.

### Design decisions

- **Snapshot for auditing.** Each weighing keeps a copy of the SAP code, lots and expiry date, not only foreign keys.
- **Traceable balances.** Every bag balance points to the receipt it came from, so any weighing can be traced back to the supplier lot.
- **Rounding.** `round(weight / 0.02) * 0.02` with `ROUND_HALF_UP`, using `Decimal`. The backend rounds; the UI only shows what the server returns.
- **Row locking.** A weighing locks the order first and then the bag (`SELECT ... FOR UPDATE`, always in that order) inside a single transaction.
- **Derived status.** The record status is calculated from the two signatures, so it can't get out of sync with them.
- **The server decides permissions.** The UI hides buttons a role can't use, but the backend is the one that answers 403. Passwords are stored with bcrypt and never returned.
- **Tests on a real database.** Each test runs inside a transaction against PostgreSQL and is rolled back at the end.

### Run it locally

You need Python 3.12+, Node 22 and PostgreSQL 14+.

**Backend**

```bash
createdb ingredientes
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env`:

```
DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/ingredientes
SECRET_KEY=any-long-random-string
```

Then create the tables, load demo data and start the API:

```bash
python -m scripts.init_db
alembic stamp head
python -m scripts.seed_demo               # optional, fictional demo data
uvicorn app.main:app --reload             # docs at http://127.0.0.1:8000/docs
```

The demo script creates these users, all with the password `demo1234`: `1001` (leader), `2001` and `2002` (operators) and `3001` (quality). Every name, material and lot in the demo data is made up.

**Frontend**

```bash
cd frontend
cp .env.example .env.local                # VITE_API_URL=http://127.0.0.1:8000/api
npm install
npm run dev                               # http://localhost:5173
```

If you serve the frontend from another address, add it to the backend's `CORS_ORIGINS` variable (comma-separated).

### Tests and CI

```bash
cd backend && pytest -q                   # 74 tests, needs DATABASE_URL and SECRET_KEY
cd frontend && npm run lint && npm run build
```

GitHub Actions runs all of this on every push to `main` and on every pull request: the backend tests against a PostgreSQL 16 container, and lint plus a production build for the frontend.

### API

All routes are under `/api`, with interactive docs at `/docs`.

| Resource | Endpoints |
|---|---|
| Auth | `POST /auth/login` |
| Users | `GET/POST /usuarios`, `GET /usuarios/me`, `PATCH /usuarios/{id}` |
| Materials | `GET/POST /material-maestro`, `GET/PATCH /material-maestro/{codigo_sap}` |
| Receipts | `GET/POST /recepciones` |
| Bag balances | `GET /saldos`, `GET /saldos/{codigo_barras}` |
| Production orders | `GET/POST /ordenes-produccion`, `GET/PATCH /ordenes-produccion/{id}` |
| Weighings | `GET/POST /consumos` |
| Weighing records | `GET/POST /formatos`, `GET /formatos/{id}`, `POST /formatos/{id}/firmar-lider`, `POST /formatos/{id}/firmar-calidad` |

## What's still missing

- **PDF export** of the signed record isn't built yet.
- **Leftovers:** the model is ready to give a leftover bag its own new barcode, but the flow isn't implemented.
- **No pagination.** The home screen and the stock page load full lists. With real plant volumes this should move to a summary endpoint.
- **Concurrency isn't load-tested.** The locks are there, but I haven't tested two real transactions running in parallel.
- **Alert thresholds are my assumptions.** "Low stock" (20 % or less of the received quantity) and "close to expiry" (30 days) still need to be confirmed with the plant.
- **No automated frontend tests** yet. The frontend is checked with lint, build and a manual test list per role.
- The first Alembic migration assumes the tables already existed, so a new database is created with `scripts/init_db.py` and then stamped.

## About me

I'm **Andrés Calderón**, a production operator, Systems Engineering student and software development technologist. I'm moving into data engineering, with SQL and PostgreSQL as my base and Python as my next focus. If you have feedback on this project, I'd be glad to hear it.

[LinkedIn](https://www.linkedin.com/in/agco2002)

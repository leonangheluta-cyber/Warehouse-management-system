# Warehouse Management API

A small warehouse management backend built with **FastAPI**, **Pydantic**, **SQLAlchemy** (ORM) and **PostgreSQL**
(schema managed with **Alembic** migrations), designed around what I saw every day in 10 years of warehouse work.

> **Status: work in progress.** Version 1 (items, loading, picking) and version 2
> (operators, stock movement history, authentication and roles) are complete.
> The project started on SQLite and has been moved to PostgreSQL with Alembic migrations,
> and the API can now run in a Docker container. The tests run automatically on GitHub Actions
> at every push and pull request.
> Next steps are in the [roadmap](#roadmap).

## What it does

- **Items catalogue**: create, list (with filters by name, category, max price, max quantity and insertion date), read, update and delete items
- **Loading and picking**: add or remove stock from an item
- **Stock adjustment**: a manager sets the quantity actually counted on the shelf when it doesn't match the system
- **Users with roles**: *operators* (`addetto`) move the goods, *managers* (`responsabile`) control everything
- **Login and logout with session tokens**: every request except login must carry a valid token;
  logout deletes the session, so the token stops working at once
- **Movement history**: every loading and picking is recorded with *who*, *what*, *how many*, *when*
  and the *stock left after the movement*
- **Manager view**: a single endpoint that returns the full history with operator and item names
- **Movement type filter**: the full history and the operator report can be filtered by movement type
- **Operator report**: all movements of one operator, filterable by type and day
- **Item history**: all movements of one item, filterable by day

## Design choices

These are the decisions I'm most interested in, because they come from real warehouse situations.

### Warehouse logic

- **The history records what was actually picked, not what was requested.**
  If an operator asks for 10 pieces but only 3 are on the shelf, the movement records 3
  and the response reports the 7 missing pieces.
- **Each movement stores a snapshot of the stock after it.**
  The current stock in the items table only tells you how many pieces there are *now*;
  to know how many there were after a movement last Tuesday, the value has to be saved
  at the moment it happens.
- **Movements store codes, not names**, and are linked to items and operators with
  **foreign keys**, always enforced by PostgreSQL. An operator or item that doesn't exist
  cannot be used, and a movement can never point to nothing.
- **History is never deleted.** An item or a user that already has movements cannot be
  deleted: the API answers `409 Conflict` with a clear message.
  The only exception is an item that was never moved: its only movement is the automatic
  `nuovo articolo` record, so it can be deleted together with that record (e.g. an item
  inserted by mistake). The check and the deletions happen in the same transaction: if a
  real movement is found, the `409` stops the request and nothing is deleted.
- **The initial stock is part of the history.** Creating an item also records a
  `nuovo articolo` movement with the starting quantity, in the same commit.
- **Stock adjustments record the difference, not the counted quantity.** When the stock on the
  shelf doesn't match the system (the classic inventory difference), a manager enters the quantity
  actually counted. The item takes that quantity and a `rettifica` movement records the signed
  difference: system 10, counted 7 → `-3`, so the history shows at a glance how many pieces were
  missing. If the counted quantity is the same as the stock, nothing changes and no movement is recorded.
  A counted quantity of `0` (everything is gone) is allowed, a negative one is rejected with `422`.
- **All-or-nothing writes.** Stock update and movement record are committed together,
  once, at the end of the request: if one of the two fails, nothing is saved.

### HTTP methods

The method of each endpoint is chosen by what the operation does, so that a client knows from the
method alone whether a request can be safely repeated:

- **`PATCH` for operations that set a value** and are therefore **idempotent**: sending the same
  request twice gives the same result. Updating an item or a user, and the stock adjustment, which
  sets an absolute quantity (repeating it finds the quantity already set and records nothing).
- **`POST` for operations that create something or add/remove a quantity**, which are **not
  idempotent**: loading 5 pieces twice loads 10. Loading and picking return `201 Created`, since
  each call creates a new movement. A client (or a proxy) must never retry them automatically.

### Security

- **Passwords are never stored**: only their **Argon2** hash (with a random salt), via `pwdlib`.
- **Session tokens stored in a table, not JWT.** At login a random token (`secrets`) is created
  with an 8-hour expiry (one work shift). A token in a table can be revoked immediately by
  deleting its row (that's what logout does).
- **Tokens are stored as a hash.** The `sessioni` table keeps only the **SHA-256** hash of each
  token, never the token itself. At every request the token from the header is hashed again and
  looked up. If the table leaked, the hashes couldn't be used to log in.
- **Expired sessions are cleaned up at startup**: the app's `lifespan` deletes every session
  past its expiry, so the table doesn't keep growing.
- **Authentication and roles are FastAPI dependencies.** Each protected endpoint declares
  in its signature who can call it, through a chain of dependencies:
  `HTTPBearer` (reads the `Authorization: Bearer` header) → token check (`401`) → role check (`403`).
  A check cannot be forgotten inside the function body, and `/docs` shows the **Authorize** button.
  The role checks are declared once as `Annotated` aliases (`AddettoDep`, `ResponsabileDep`),
  so a route just asks for `id_utente: AddettoDep`.
- **Checks always run in the same order**: who you are (`401`) → what you can do (`403`) →
  the data (`404` / `400` / `409`). An operator can't use a `404` vs `403` difference
  to find out which users exist.
- **Login doesn't reveal which usernames exist**: wrong username and wrong password give
  the same `401` with the same message.
- **Users are created only by a manager**, so nobody can register themselves as `responsabile`.
  The first manager is created at startup, with the password read from an environment variable
  (a `.env` file kept outside the project).
- **The app connects to the database with a least-privilege user.** Not the PostgreSQL superuser:
  a dedicated role that can only read and write rows (`SELECT`, `INSERT`, `UPDATE`, `DELETE` on the
  tables, `USAGE` on the id sequences). It cannot create, alter or drop tables, and it has no access
  to `alembic_version`, the migrations registry. Migrations run with a different user, the owner of
  the tables. If the app's credentials leaked, the damage would stay limited to the rows.
- **No SQL built by hand**: every query goes through the SQLAlchemy ORM (`select(...).where(...)`),
  which sends the values as bound parameters, never as text pasted into the SQL, against SQL injection.

### Code organization

The project is split into modules, one per responsibility:

```
app/
├── gestionale.py          # creates the FastAPI app, its lifespan (startup code) and mounts the routers
├── database.py            # engine, ORM models (one class per table), SessionDep
├── dependencies.py        # "find or 404" dependencies for items and users (ArticoloDep, UtenteDep)
├── schemas.py             # Pydantic models: what the API accepts (input) and returns (response_model)
├── security.py            # password hashing, token check (401) and role checks (403: AddettoDep, ResponsabileDep)
├── seed.py                # creates the first manager (called once at startup)
├── pulizia_sessioni.py    # deletes expired sessions (called once at startup)
├── routers/
│   ├── login.py           # login, returns a session token
│   ├── logout.py          # logout, deletes the session
│   ├── catalogo.py        # items, loading, picking, item history
│   ├── utenti.py          # users
│   └── movimenti.py       # movement history
├── services/
│   └── catalogo.py        # warehouse rules: new item, loading, picking, stock adjustment, movement records
└── test_gestionale_orm.py # tests
alembic/
└── versions/              # database migrations (the first one creates all the tables)
.github/workflows/
└── tests.yaml             # runs the tests on GitHub Actions at every push and pull request
Dockerfile                 # builds the image of the API
.dockerignore              # what never goes into the image (.venv, .env, .git, databases, caches)
```

- **Each group of endpoints is an `APIRouter`** with its own prefix and tag, mounted in
  `gestionale.py` with `include_router`.
- **Routers handle HTTP, services handle the warehouse rules.** The endpoints that change the stock
  (new item, loading, picking, adjustment) only deal with the request and the response: dependencies,
  status codes, `response_model`. The logic (how much can really be picked, the signed difference of an
  adjustment, the movement to record) lives in `app/services/catalogo.py`. The service functions take a
  plain SQLAlchemy `Session` instead of FastAPI dependencies, so they can be called and tested without HTTP.
- **Dependencies between modules go in one direction only**: `database.py` is the lowest layer
  and imports nothing from the project; `security.py`, `seed.py` and the routers import from it.
  This avoids circular imports. Every import uses the `app.` prefix, so each module is loaded once.
- **The schema is managed by Alembic, not by the app.** Tables are created and changed only through
  migration files in `alembic/versions/` (applied with `alembic upgrade head`); the app no longer calls
  `create_all`, so there is a single source of truth for the database structure.
- **Startup code runs at startup, not at import.** The seed of the first manager
  runs in the app's `lifespan` (before its `yield`), once, when the server starts. Importing a module
  (as the tests do) no longer touches the database: the test `TestClient` doesn't run the lifespan, so
  the tests never write to the real database. The seed is idempotent: it creates the manager only if
  it doesn't exist yet, and hashes the password only in that case.
- **One database session per request**, opened by a `yield` dependency and closed automatically
  at the end of the request. The dependency is declared once in `database.py` as
  `SessionDep = Annotated[Session, Depends(apri_db)]`, so every route and check just asks for
  `session: SessionDep`. FastAPI caches dependencies within a request, so the route and all
  its checks (token, role, item lookup) share the same session and are saved by a single `commit`.
- **"Find or 404" lookups are reusable dependencies.** `ArticoloDep` and `UtenteDep`
  (`Annotated[..., Depends(...)]`) read the id from the path, load the row and answer `404`
  if it doesn't exist, before the route body runs. Routes just ask for `articolo: ArticoloDep`.
- **Allowed movement types are defined once.** The `tipo_movimento` filters of both history
  endpoints check the value against a single list (`TIPI_MOVIMENTO`) and answer `400` for an
  unknown type, so adding a new type means changing one line.
- **List filters are a Pydantic model.** The five optional filters of `GET /catalogo` are declared in
  one model (`FiltriCatalogo`) read from the query string with `Annotated[FiltriCatalogo, Query()]`:
  each filter adds a `.where()` to the same query, and invalid values (e.g. a negative quantity)
  are rejected with `422` by Pydantic before the route runs.
- **Input models are unpacked, not copied field by field.** A new item is built with
  `ArticoloORM(**data.model_dump(), ...)` (the category is lowercased first, the dates are added
  separately). The item `PATCH` uses `model_dump(exclude_unset=True)`, so only the fields the client
  actually sent are written with `setattr`; a field sent as `null` is skipped instead of erasing the
  stored value, and the category is always saved in lowercase.
- **Every endpoint declares its response shape with `response_model`.** Routes return the ORM
  objects and FastAPI filters them through Pydantic `...Out` models (`schemas.py`), keeping
  only the declared fields: internal fields like the password hash can never end up in a
  response, and every response shape is documented in `/docs`. Responses with more than one
  part use nested models (e.g. item + movement), and the full movement history follows the
  ORM relationships to include the operator and the item.

## Endpoints

All endpoints except `/login` require the header `Authorization: Bearer <token>`.

| Method | Path | Who | Description |
|---|---|---|---|
| `POST` | `/login` | everyone | Returns a session token (`401` on wrong credentials) |
| `DELETE` | `/logout` | logged-in users | Deletes the current session (`401` if the token is missing, unknown or expired) |
| `POST` | `/utenti` | manager | Add a user with role `addetto` or `responsabile` (`409` if the username is taken) |
| `GET` | `/utenti` | manager | List all users |
| `GET` | `/utenti/{id_utente}` | manager | Read one user |
| `DELETE` | `/utenti/{id_utente}` | manager | Delete a user (`409` if they have movements) |
| `POST` | `/catalogo` | operator, manager | Add a new item and record its initial stock as a `nuovo articolo` movement |
| `GET` | `/catalogo` | operator, manager | List items, optional filters `nome` (partial, case-insensitive), `categoria`, `prezzo_massimo`, `quantita_massima` (both inclusive, `quantita_massima` must be ≥ 0) and `data_inserimento` (YYYY-MM-DD or a prefix like YYYY-MM) |
| `GET` | `/catalogo/{id_prodotto}` | operator, manager | Read one item |
| `PATCH` | `/catalogo/{id_prodotto}` | manager | Update name, price or category: only the fields sent are changed, `null` values are ignored |
| `DELETE` | `/catalogo/{id_prodotto}` | manager | Delete an item (`409` if it has movements other than `nuovo articolo`) |
| `POST` | `/catalogo/{id_prodotto}/carico` | operator, manager | Load stock (records a movement, `201`) |
| `POST` | `/catalogo/{id_prodotto}/prelievo` | operator, manager | Pick stock (records a movement, reports missing pieces, `201`) |
| `PATCH` | `/catalogo/{id_prodotto}/rettifica_quantita` | manager | Stock adjustment: set the counted quantity (≥ 0); records a `rettifica` movement with the signed difference, or nothing if the quantity is unchanged |
| `GET` | `/movimenti` | manager | Full movement history with operator and item names (through ORM relationships), optional filters `tipo_movimento` and `data` (YYYY-MM-DD) |
| `GET` | `/movimenti/{id_utente}` | manager | Movements of one operator, optional filters `tipo_movimento` and `data` |
| `GET` | `/catalogo/{id_prodotto}/movimenti` | manager | Movements of one item, optional filter `data` (`404` if the item doesn't exist) |

`tipo_movimento` accepts `nuovo articolo`, `carico`, `prelievo` or `rettifica` (`400` otherwise).

## Response shapes

All ids are returned as `id`. The main shapes:

- **User** (`UtenteOut`): `id`, `nome`, `username`, `ruolo` (never the password hash)
- **Item** (`ArticoloOut`): `id`, `nome`, `categoria`, `prezzo`, `quantita`, `data_inserimento`, `data_ultimo_movimento`
- **Movement** (`MovimentoOut`): `id`, `id_utente`, `id_articolo`, `quantita`, `tipo`, `data`, `giacenza_dopo_movimento`
- **New item / loading / stock adjustment** (`ArticoloConMovimento`): `{"articolo": {...}, "movimento": {...}}`;
  for an adjustment that changes nothing, `"movimento"` is `null`
- **Picking** (`ArticoloPrelevatoOut`): same as above plus `da_prelevare`, the pieces that were requested but missing
- **Full history** (`GET /movimenti`, `MovimentoCompletoOut`): each movement with
  `"utente": {"id", "nome"}` and `"articolo": {"nome"}` nested inside

## Database

Four tables in **PostgreSQL**, defined as SQLAlchemy models and created by the first **Alembic** migration:

- `articoli`: id, name, price, category, quantity, insertion date, last movement date
- `utenti`: id, name, username (unique, lowercase), role, password hash
- `movimenti`: id, operator id, item id, quantity, type (`nuovo articolo` / `carico` / `prelievo` / `rettifica`), date, stock after movement
- `sessioni`: token, user id, expiry (deleted together with their user, via cascade)

Two database users, two connection strings:

- the **owner** of the tables (used only by Alembic to run migrations)
- the **app user**, with row-level permissions only (used by the running API)

## Run it locally

You need **PostgreSQL** installed and running (with pgAdmin or `psql`).

**1. Install the dependencies**, from the project folder (the one that contains `app/`):

```bash
pip install -r requirements.txt
```

**2. Create the database and the app user.** As the PostgreSQL superuser, create an empty database
(e.g. `gestionale_magazzino`) and a login role for the app (any name, e.g. `app_gestionale`):

```sql
CREATE ROLE app_gestionale WITH LOGIN PASSWORD 'choose_a_password';
```

**3. Create the `.env` file** in `~/Secret/.env` (outside the project, never committed) with three variables:

```
PASSWORD_RESPONSABILE=password_of_the_first_manager
POSTGRE_GESTIONALE=postgresql+psycopg://owner_user:owner_password@localhost:5432/gestionale_magazzino
POSTGRE_GESTIONALE_ADDETTO=postgresql+psycopg://app_gestionale:app_password@localhost:5432/gestionale_magazzino
```

`POSTGRE_GESTIONALE` is read by Alembic (`alembic/env.py`) to create the tables;
`POSTGRE_GESTIONALE_ADDETTO` is read by the app (`app/database.py`).

**4. Create the tables** with the migrations:

```bash
alembic upgrade head
```

**5. Give the app user its permissions**, after the tables exist (`ON ALL TABLES` only covers
the tables that exist at that moment), connected to `gestionale_magazzino` as the owner:

```sql
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_gestionale;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO app_gestionale;
REVOKE ALL ON alembic_version FROM app_gestionale;
```

The sequence grant is needed because every `INSERT` takes the new id from the table's sequence,
which is a separate object with its own permissions.

**6. Start the server**:

```bash
fastapi dev app/gestionale.py
```

Open http://127.0.0.1:8000/docs, call `POST /login` with the first manager's username
(set in `app/seed.py`) and password, copy the token, click **Authorize** and paste it:
from then on every endpoint can be tried from the browser.

## Run it with Docker

The API can run in a container, using the `Dockerfile` in the project folder. The database stays
in the PostgreSQL installed on the host machine (steps 2-5 above).

**1. Build the image**, from the project folder:

```bash
docker build -t gestionale .
```

**2. Create an env file for the container**, outside the project (e.g. `~/Secret/.env.docker`),
with the app connection string. Inside a container `localhost` is the container itself, so the
host machine is reached with `host.docker.internal` (Docker Desktop):

```
POSTGRE_GESTIONALE_ADDETTO=postgresql+psycopg://app_gestionale:app_password@host.docker.internal:5432/gestionale_magazzino
```

No quotes around the value.

**3. Start a container**:

```bash
docker run --name gestionale_container -p 8002:8000 --env-file ~/Secret/.env.docker -d gestionale
```

Inside the container uvicorn listens on port `8000` on all addresses (`--host 0.0.0.0`, so that the
requests forwarded by Docker reach it); `-p 8002:8000` makes Docker listen on port `8002` of the host
and forward to it. Open http://localhost:8002/docs. If the container stops right away,
`docker logs gestionale_container` shows the error.

**Secrets never go into the image**: `.env` files are excluded by `.dockerignore` and the connection
string is passed when the container is created. Changing the code or the `Dockerfile` needs a new
`docker build`; changing the env file only needs a new container (`docker rm` + `docker run`).

## Tests

From the project folder:

```bash
python -m pytest
```

Use `python -m pytest` rather than plain `pytest`: it adds the current folder to `sys.path`,
so the `app.` imports are found wherever the tests are started from.
`POSTGRE_GESTIONALE_ADDETTO` must be set (from `~/Secret/.env`), because `app/database.py`
stops at import if it is missing, even though the tests never connect to PostgreSQL.

The tests run on a separate **SQLite** database file (no PostgreSQL needed to run them): `app.dependency_overrides` replaces the session
dependency with one connected to a test database, which a pytest fixture drops, recreates
and fills with known data before every test, so each test starts from the same state and
never touches the real one. Foreign keys are enabled on the test database too (with `PRAGMA foreign_keys = ON`, since SQLite has them off by default), and a
dedicated test checks that the database really rejects a movement pointing to a missing
item (`IntegrityError` on commit). They cover the
normal cases and the edge ones: missing, invalid and expired tokens, wrong role,
validation errors, missing resources, deletion of items and users with movements, the
list filters (each filter test is checked to fail when the filter is removed) and the stock
adjustment (positive, negative, to zero, unchanged). The "unchanged" test counts the movements
before and after the request instead of relying on a fixed number, and was checked to fail when
a movement is recorded anyway.

**Continuous integration**: `.github/workflows/tests.yaml` runs the same tests on GitHub Actions
(Ubuntu, with the pip cache) at every push and pull request. The environment variables come from
the repository's **GitHub secrets**, never from files in the repository.

## Roadmap

- [x] Movement history with filters (by operator, type, date)
- [x] Block the deletion of items and users that have movements (`409`)
- [x] Automated tests (pytest)
- [x] Login with session tokens and hashed passwords
- [x] Roles (operator / manager)
- [x] Authentication as FastAPI dependencies (`Depends` + `HTTPBearer`)
- [x] Operator role check as a dependency too
- [x] Database session as a `yield` dependency (one session per request, closed automatically)
- [x] Migration to SQLAlchemy ORM (endpoints and tests)
- [x] `requirements.txt`
- [x] Record the initial stock of a new item as a movement
- [x] Movement history of a single item
- [x] Test that foreign keys are really enforced by the database
- [x] Refactoring into modules (routers, security, schemas, seed, dependencies) with a shared `SessionDep`
- [x] Name and insertion-date filters on the item list
- [x] `response_model` on every endpoint (Pydantic output models instead of hand-built dictionaries)
- [x] `Annotated` dependency aliases for item/user lookups and role checks
- [x] Startup code with `lifespan` (table creation and seed of the first manager)
- [x] Pydantic model for the list filters, `quantita_massima` filter
- [x] PostgreSQL with Alembic migrations and a least-privilege database user
- [x] Stock adjustment (`rettifica`) as a new movement type
- [x] Movement type filter on the full history
- [x] HTTP methods by idempotency: loading and picking moved from `PATCH` to `POST`
- [x] `Dockerfile` for the API
- [x] Logout and cleanup of expired sessions
- [x] Session tokens stored as SHA-256 hashes
- [x] Continuous integration with GitHub Actions
- [x] Service layer for the stock operations (`app/services/catalogo.py`)
- [ ] Tests on PostgreSQL too
- [ ] docker compose (API + PostgreSQL together)

## Tech stack

Python · FastAPI · Pydantic · SQLAlchemy · PostgreSQL (psycopg) · Alembic · pwdlib (Argon2) · python-dotenv · pytest · SQLite (tests) · Docker · GitHub Actions

# RoundUp Jar API

A backend service that passively builds savings by rounding up simulated transactions to the nearest ₹10 and depositing the difference into virtual jars.

No frontend. No real money movement. Just a clean, heavily-tested Django REST Framework implementation built to demonstrate fintech-grade backend engineering patterns.

## Architecture & Decisions

This is a portfolio project. I prioritized correctness over speed, specifically focusing on how financial data should be handled in a concurrent relational database.

- **`DecimalField` exclusively:** Float arithmetic produces precision errors (₹2.9999999 ≠ ₹3). Every monetary value in this system is stored and calculated using fixed-precision decimals.
- **Row-level locking:** The system uses `select_for_update()` inside an `atomic()` block during transactions. This prevents a race condition where two simultaneous ₹5 roundups could read the same `old_balance` and corrupt the final total.
- **Database-level math:** Instead of fetching a balance into Python and adding to it, the system uses Django's `F("balance") + amount` expressions. This forces the addition to happen safely inside PostgreSQL.
- **Object-level permissions:** Jar IDs are sequential integers. Without `IsJarOwner`, User B could read User A's data just by changing the URL ID.
- **Pushing aggregation to the DB:** The `/summary/` endpoint groups and sums transaction histories by month. This is done entirely via `annotate(Sum, Count, Max)` in the database rather than looping over QuerySets in Python, ensuring the endpoint remains fast even with thousands of rows.

## Tech Stack

- **Framework:** Django 6.0 + Django REST Framework 3.16
- **Database:** PostgreSQL 13+ (via `psycopg2-binary`)
- **Authentication:** JWT (`djangorestframework-simplejwt`)
- **Testing:** `pytest` + `pytest-django` (74 passing tests using an in-memory SQLite override)

## Local Setup

Requires Python 3.10+ and PostgreSQL.

```bash
# 1. Clone & environment
git clone https://github.com/Shreyas-GN/roundup-jar-api.git
cd roundup-jar-api
python -m venv venv
# Windows: .\venv\Scripts\activate | Unix: source venv/bin/activate
pip install -r requirements.txt

# 2. Database setup (ensure Postgres is running)
# Create a database named roundup_jar via psql or pgAdmin
cp .env.example .env
# Edit .env with your local DB credentials!

# 3. Migrate & run
python manage.py migrate
python manage.py runserver
```

You can run the full test suite locally without needing Postgres configured (it automatically swaps to SQLite in memory):
```bash
pytest -v
```

## Exploring the API

The easiest way to see the system at work is via Postman.

1. Import the collection file located at `postman/RoundUpJar.postman_collection.json`.
2. Create a Postman environment with the variable `base_url` set to `http://localhost:8000/api`.
3. Run the requests in order. 

The collection includes automated test scripts that automatically capture the JWT token on login and inject it into the `Authorization: Bearer` headers of all subsequent requests. It also dynamically sets the correct Jar ID.

### Core Endpoints

*Detailed payload examples are available within the Postman collection.*

| Method | Endpoint | Description | Auth |
|---|---|---|---|
| `POST` | `/api/auth/register/` | Create a new user account | Public |
| `POST` | `/api/auth/login/` | Receive JWT access token | Public |
| `POST` | `/api/jars/` | Create a new savings jar (balance: ₹0.00) | Bearer JWT |
| `POST` | `/api/jars/<id>/transact/` | Log a purchase, returning the rounded difference | Bearer JWT |
| `GET`  | `/api/jars/<id>/` | View jar balance and flat transaction history | Bearer JWT |
| `GET`  | `/api/jars/<id>/summary/` | View transaction history pre-aggregated by month | Bearer JWT |

## Limitations (v1)
- Cannot link real bank accounts (strictly a ledger simulation).
- Limited to INR currency handling rules.
- Single user ownership per jar (no joint jars).

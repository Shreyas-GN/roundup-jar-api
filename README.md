# RoundUp Jar

> *"Save without thinking about it."*

A micro-savings backend API that automatically rounds every logged purchase up to the nearest ₹10 and deposits the difference into a named virtual savings jar.

Built as a portfolio project demonstrating fintech-grade backend engineering with Django REST Framework, PostgreSQL, and JWT authentication.

---

## How it works

```
You spend ₹237 on Zomato.
RoundUp Jar rounds it up to ₹240.
₹3 goes silently into your "Vacation Fund" jar.

Over time, small round-ups compound into real savings — passively.
```

No real money moves. No bank integration. No friction.

---

## Tech stack

| Layer | Technology | Why |
|---|---|---|
| API framework | Django REST Framework | Production-grade, clean serializer pattern |
| Database | PostgreSQL | ACID compliance — required for financial data |
| Authentication | JWT (`simplejwt`) | Stateless, industry-standard for REST APIs |
| Business logic | Python `services.py` | Separated from views — independently testable |
| Testing | pytest + pytest-django | Unit + integration coverage |
| API client | Postman | Recruiter-friendly demo interface |

---

## Project structure

```
roundup_jar/
├── manage.py
├── requirements.txt
├── pytest.ini
├── .env.example              ← copy to .env and fill in values
│
├── config/
│   ├── settings.py           ← all secrets via python-decouple; no hardcoding
│   ├── test_settings.py      ← SQLite override for pytest (no Postgres needed for tests)
│   ├── urls.py               ← /api/auth/ and /api/jars/ routing
│   └── wsgi.py
│
├── jars/
│   ├── models.py             ← Jar + Transaction (DecimalField for all money)
│   ├── serializers.py        ← one serializer per responsibility
│   ├── permissions.py        ← IsJarOwner — prevents IDOR attacks on jar IDs
│   ├── services.py           ← calculate_roundup() pure function
│   ├── admin.py              ← Django admin registration
│   ├── auth_urls.py          ← /register/ + /login/
│   ├── urls.py               ← jar CRUD routes
│   │
│   ├── views/
│   │   ├── auth_views.py     ← RegisterView + LoginView
│   │   └── jar_views.py      ← JarCreateView, JarDetailView, TransactionView, JarSummaryView
│   │
│   └── tests/
│       ├── test_auth.py      ← 10 auth integration tests
│       ├── test_services.py  ← 24 pure unit tests for services.py
│       └── test_views.py     ← 37 integration tests for all jar endpoints
```

---

## Prerequisites

- Python 3.10+
- PostgreSQL 13+
- Postman (for the demo)

---

## Local setup

### 1. Clone and create virtual environment

```bash
git clone https://github.com/your-username/roundup-jar.git
cd roundup-jar

python -m venv venv
# Windows
.\venv\Scripts\activate
# macOS / Linux
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in your values:

```env
SECRET_KEY=your-django-secret-key-here
DEBUG=True

DB_NAME=roundup_jar
DB_USER=postgres
DB_PASSWORD=your-postgres-password
DB_HOST=localhost
DB_PORT=5432
```

### 4. Create the database

```sql
-- In psql or pgAdmin
CREATE DATABASE roundup_jar;
```

### 5. Run migrations

```bash
python manage.py migrate
```

### 6. Start the development server

```bash
python manage.py runserver
```

The API is now live at `http://localhost:8000/api/`.

---

## Running tests

Tests use an in-memory SQLite database — no live Postgres required.

```bash
pytest
```

Expected output:

```
74 passed in ~20s
```

To run a specific test file:

```bash
pytest jars/tests/test_services.py -v    # pure unit tests — no DB
pytest jars/tests/test_auth.py -v        # auth endpoints
pytest jars/tests/test_views.py -v       # jar + transaction + summary endpoints
```

---

## API reference

All endpoints under `/api/`. Protected endpoints require:

```
Authorization: Bearer <access_token>
```

### Auth endpoints

#### `POST /api/auth/register/`

```json
// Request
{
  "username": "shreyas",
  "email": "shreyas@example.com",
  "password": "securepass123"
}

// Response 201
{
  "id": 1,
  "username": "shreyas",
  "message": "Account created successfully."
}
```

#### `POST /api/auth/login/`

```json
// Request
{
  "username": "shreyas",
  "password": "securepass123"
}

// Response 200
{
  "access": "eyJhbGciOiJIUzI1NiIsInR5...",
  "token_type": "Bearer"
}
```

---

### Jar endpoints *(auth required)*

#### `POST /api/jars/`

```json
// Request
{ "name": "Vacation Fund" }

// Response 201
{
  "id": 1,
  "name": "Vacation Fund",
  "balance": "0.00",
  "created_at": "2026-03-15T10:00:00Z"
}
```

#### `POST /api/jars/{id}/transact/`

```json
// Request
{
  "merchant": "Zomato",
  "amount": 237
}

// Response 200
{
  "merchant": "Zomato",
  "amount": "237.00",
  "rounded_up_to": "240.00",
  "roundup_amount": "3.00",
  "jar_balance": "3.00",
  "message": "₹3.00 added to Vacation Fund."
}
```

#### `GET /api/jars/{id}/`

```json
// Response 200
{
  "id": 1,
  "name": "Vacation Fund",
  "balance": "33.00",
  "total_transactions": 5,
  "transactions": [
    {
      "id": 5,
      "merchant": "Grocery",
      "amount": "461.00",
      "rounded_up_to": "470.00",
      "roundup_amount": "9.00",
      "created_at": "2026-03-15T14:00:00Z"
    }
  ]
}
```

#### `GET /api/jars/{id}/summary/`

```json
// Response 200
{
  "jar": "Vacation Fund",
  "total_balance": "33.00",
  "summary": [
    {
      "month": "March 2026",
      "total_saved": "33.00",
      "transaction_count": 5,
      "largest_roundup": "9.00"
    }
  ]
}
```

---

## HTTP error reference

| Code | When |
|---|---|
| `400` | Missing/invalid fields, negative or zero amount |
| `401` | No Authorization header |
| `403` | Authenticated, but accessing another user's jar |
| `404` | Jar ID does not exist |
| `409` | Duplicate username or email on register |

---

## Key engineering decisions

These are the decisions to call out in an interview:

| Decision | Why |
|---|---|
| `DecimalField` for all money | Float arithmetic has precision errors — ₹2.9999999 ≠ ₹3. Unacceptable in any financial system. |
| `select_for_update()` inside `atomic()` | Locks the jar row before reading `old_balance`, preventing concurrent requests from corrupting the balance. |
| `F("balance") + roundup_amount` | Balance increment happens in PostgreSQL, not Python — the only correct approach for concurrent financial writes. |
| `IsJarOwner` permission class | Jar IDs are sequential. Without object-level access control, user B can read user A's jar by guessing ID=1. |
| Business logic in `services.py` | `calculate_roundup()` is a pure function — no HTTP context, fully unit-testable in isolation. |
| ORM aggregation in summary | `Sum`, `Count`, `Max` via `annotate()` — database handles grouping. Python loops over QuerySets would not scale. |

---

## Demo script (Postman — 3 minutes)

The Postman collection at `postman/RoundUpJar.postman_collection.json` includes all requests in the correct order. Import it, set the `base_url` environment variable to `http://localhost:8000`, and run in sequence.

---

## Scope — v1

This is a **tracker**, not a bank:

- No real money movement
- No bank integration
- Single user per jar
- INR only
- API-only (no frontend)

See the PRD for planned v2 enhancements including goal targets, withdrawal simulation, and a Next.js dashboard.

---

*Built by Shreyas GN — portfolio project for fintech engineering roles.*

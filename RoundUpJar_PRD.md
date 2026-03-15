# RoundUp Jar — Product Requirements Document

> "Save without thinking about it"

**Version:** 1.0
**Author:** Shreyas GN
**Status:** Active Development
**Last Updated:** March 2026

---

## 1. Executive Summary

RoundUp Jar is a micro-savings API that eliminates the friction of intentional saving.
Every purchase a user logs gets rounded up to the nearest ₹10, and the difference
is deposited into a named virtual savings jar. Over time, small round-ups compound
into meaningful savings — completely passively.

The system handles the full savings lifecycle — from jar creation to transaction
logging to milestone notifications — using a clean REST API, PostgreSQL for
reliable financial data storage, and n8n for automated milestone alerts.

No real money moves. This is a tracker and habit-builder, not a bank.

---

## 2. Problem Statement

### Current State

Most people want to save but find it hard to set aside money intentionally.
This creates the following recurring problems:

- Saving requires a conscious decision every time — most people skip it
- Small daily expenses (₹237 on Zomato, ₹54 on auto) feel trivial but add up to thousands
- There is no passive, zero-effort way to save from everyday spending
- People have no visibility into how much they could have saved if they rounded up
- Existing savings apps require bank integration, which raises privacy concerns

### Desired State

A system where a user logs what they spent, and the savings happen automatically
in the background — no decisions, no friction, no bank access required.

---

## 3. Goals & Non-Goals

### Goals

- Automatically calculate and save round-up amounts on every logged purchase
- Allow users to create multiple named jars for different savings goals
- Provide a monthly summary showing how micro-savings compound over time
- Send milestone notifications via n8n when a jar crosses a savings threshold
- Demonstrate secure, fintech-grade backend engineering practices

### Non-Goals

- Real money movement or bank integration (v1 is a tracker only)
- Mobile app (API only, Postman as demo interface)
- Complex investment or interest calculations
- Multi-currency support
- Social or shared jar features (v1: single user per jar)

---

## 4. System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     CLIENT LAYER                            │
│                                                             │
│   Postman Collection (Demo Interface)                       │
│   - Register user / Login                                   │
│   - Create jar                                              │
│   - Log transactions                                        │
│   - View jar detail and monthly summary                     │
└──────────────────────────┬──────────────────────────────────┘
                           ↓ HTTPS REST calls
┌─────────────────────────────────────────────────────────────┐
│                      API LAYER                              │
│                                                             │
│   Django REST Framework                                     │
│   - POST /auth/register/       → Create user account       │
│   - POST /auth/login/          → Get JWT token             │
│   - POST /jars/                → Create savings jar        │
│   - POST /jars/{id}/transact/  → Log purchase + round-up  │
│   - GET  /jars/{id}/           → Get jar detail            │
│   - GET  /jars/{id}/summary/   → Get monthly breakdown     │
└──────────────────────────┬──────────────────────────────────┘
                           ↓ reads/writes
┌─────────────────────────────────────────────────────────────┐
│                    BUSINESS LOGIC LAYER                     │
│                                                             │
│   services.py                                               │
│   - calculate_roundup(amount) → pure function              │
│   - Separated from views — independently testable          │
│   - Called by transact view, never directly by user        │
└──────────────────────────┬──────────────────────────────────┘
                           ↓ persists to
┌─────────────────────────────────────────────────────────────┐
│                    STORAGE LAYER                            │
│                                                             │
│   PostgreSQL                                                │
│   - users (Django built-in)                                │
│   - jars                                                    │
│   - transactions                                            │
└──────────────────────────┬──────────────────────────────────┘
                           ↓ triggers on milestone
┌─────────────────────────────────────────────────────────────┐
│                   AUTOMATION LAYER                          │
│                                                             │
│   n8n                                                       │
│   - Workflow 1: Milestone Alert (jar crosses ₹50/₹100/₹500)│
│   - Workflow 2: Weekly savings digest (optional v1 bonus)  │
└─────────────────────────────────────────────────────────────┘
```

---

## 5. Tech Stack

| Layer | Technology | Justification |
|---|---|---|
| API Framework | Django REST Framework | Already on resume, production-grade, clean serializer pattern |
| Database | PostgreSQL | ACID compliance — correct choice for any financial data |
| Auth | JWT (djangorestframework-simplejwt) | Stateless, industry standard for REST APIs |
| Business Logic | Python (services.py) | Separated from views — testable in isolation |
| Automation | n8n (self-hosted or Railway) | Already used in Gatherly project, visual workflows |
| Testing | pytest + pytest-django | Already on resume, unit + integration tests |
| API Client | Postman | Demo interface for recruiters |
| Version Control | Git + GitHub | Clean commits per milestone |

---

## 6. Data Models

### 6.1 User
```
Django's built-in User model — no modifications needed
Fields: id, username, email, password (hashed by Django)
```

### 6.2 Jar Object
```json
{
  "id": 1,
  "user_id": 3,
  "name": "Vacation Fund",
  "balance": "33.00",
  "created_at": "2026-03-15T10:00:00Z"
}
```

| Field | Type | Notes |
|---|---|---|
| id | AutoField | Primary key |
| user | ForeignKey → User | on_delete=CASCADE |
| name | CharField(100) | User-defined — "Emergency Fund", "Vacation" etc. |
| balance | DecimalField(10, 2) | Never FloatField — financial precision required |
| created_at | DateTimeField | auto_now_add=True |

### 6.3 Transaction Object
```json
{
  "id": 7,
  "jar_id": 1,
  "merchant": "Zomato",
  "amount": "237.00",
  "rounded_up_to": "240.00",
  "roundup_amount": "3.00",
  "created_at": "2026-03-15T10:05:00Z"
}
```

| Field | Type | Notes |
|---|---|---|
| id | AutoField | Primary key |
| jar | ForeignKey → Jar | on_delete=CASCADE |
| merchant | CharField(100) | e.g. "Zomato", "Auto", "Grocery" |
| amount | DecimalField(10, 2) | What the user actually spent |
| rounded_up_to | DecimalField(10, 2) | Next multiple of 10 |
| roundup_amount | DecimalField(10, 2) | rounded_up_to − amount = amount saved |
| created_at | DateTimeField | auto_now_add=True |

---

## 7. API Endpoints — Detailed Spec

### 7.1 POST `/auth/register/`
**Purpose:** Create a new user account

**Input:**
```json
{
  "username": "shreyas",
  "email": "shreyas@example.com",
  "password": "securepass123"
}
```

**Logic:**
1. Validate all required fields present
2. Check username and email not already taken → 409 if duplicate
3. Hash password via Django's auth system — never stored plain
4. Create User record
5. Return success with user id

**Response 201:**
```json
{
  "id": 1,
  "username": "shreyas",
  "message": "Account created successfully"
}
```

**Error cases:**
- Missing fields → 400 Bad Request
- Duplicate username or email → 409 Conflict

---

### 7.2 POST `/auth/login/`
**Purpose:** Authenticate user and return JWT token

**Input:**
```json
{
  "username": "shreyas",
  "password": "securepass123"
}
```

**Logic:**
1. Validate credentials against database
2. On success, generate JWT access token via simplejwt
3. Return token — client must include this in all subsequent requests

**Response 200:**
```json
{
  "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "Bearer"
}
```

**Error cases:**
- Wrong credentials → 401 Unauthorized
- Missing fields → 400 Bad Request

---

### 7.3 POST `/jars/`
**Purpose:** Create a named savings jar

**Auth:** Required (JWT Bearer token)

**Input:**
```json
{
  "name": "Vacation Fund"
}
```

**Logic:**
1. Extract user from JWT token
2. Validate name — required, non-blank, max 100 chars
3. Create Jar record with balance = 0.00
4. Return created jar

**Response 201:**
```json
{
  "id": 1,
  "name": "Vacation Fund",
  "balance": "0.00",
  "created_at": "2026-03-15T10:00:00Z"
}
```

**Error cases:**
- Missing or blank name → 400 Bad Request
- No token → 401 Unauthorized

---

### 7.4 POST `/jars/{id}/transact/`
**Purpose:** Log a purchase and trigger the round-up

**Auth:** Required (JWT Bearer token)

**Input:**
```json
{
  "merchant": "Zomato",
  "amount": 237
}
```

**Logic:**
1. Extract user from JWT — verify jar belongs to this user → 403 if not
2. Validate merchant — required, non-blank string
3. Validate amount — required, numeric, must be > 0 → 400 if not
4. Call `calculate_roundup(amount)` from services.py
5. Create Transaction record with all computed values
6. Update Jar.balance — add roundup_amount using atomic DB operation
7. Check milestone thresholds (₹50, ₹100, ₹500) — if crossed, POST to n8n webhook
8. Return transaction result with new jar balance

**Response 200:**
```json
{
  "merchant": "Zomato",
  "amount": "237.00",
  "rounded_up_to": "240.00",
  "roundup_amount": "3.00",
  "jar_balance": "3.00",
  "message": "₹3.00 added to Vacation Fund"
}
```

**Error cases:**
- amount ≤ 0 → 400 `{"error": "amount must be greater than 0"}`
- amount is negative → 400 `{"error": "amount must be greater than 0"}`
- amount is non-numeric → 400 `{"error": "amount must be a valid number"}`
- jar belongs to another user → 403 Forbidden
- jar not found → 404 Not Found

---

### 7.5 GET `/jars/{id}/`
**Purpose:** Get full jar details with all transactions

**Auth:** Required (JWT Bearer token)

**Logic:**
1. Extract user from JWT — verify jar ownership → 403 if not owner
2. Load jar with all related transactions ordered by created_at descending
3. Return jar summary + full transaction list

**Response 200:**
```json
{
  "id": 1,
  "name": "Vacation Fund",
  "balance": "33.00",
  "total_transactions": 5,
  "transactions": [
    {
      "merchant": "Grocery",
      "amount": "461.00",
      "roundup_amount": "9.00",
      "created_at": "2026-03-15T14:00:00Z"
    },
    {
      "merchant": "Chai",
      "amount": "22.00",
      "roundup_amount": "8.00",
      "created_at": "2026-03-15T12:00:00Z"
    }
  ]
}
```

**Error cases:**
- Jar belongs to another user → 403 Forbidden
- Jar not found → 404 Not Found

---

### 7.6 GET `/jars/{id}/summary/`
**Purpose:** Monthly savings breakdown — the recruiter wow moment

**Auth:** Required (JWT Bearer token)

**Logic:**
1. Verify jar ownership → 403 if not owner
2. Query transactions grouped by month using Django ORM `TruncMonth` + `annotate`
3. For each month compute: total saved, transaction count, largest single round-up
4. Return grouped summary — never use Python loops over QuerySets for this

**Response 200:**
```json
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

**Error cases:**
- Jar belongs to another user → 403 Forbidden
- Jar not found → 404 Not Found

---

## 8. Business Logic — services.py

This is the heart of the application. All round-up logic lives here and nowhere else.

### 8.1 calculate_roundup(amount)

```python
import math
from decimal import Decimal

def calculate_roundup(amount: Decimal) -> dict:
    """
    Rounds amount up to the nearest 10 and returns
    the rounded value and the round-up amount saved.

    Args:
        amount: Decimal — the purchase amount (e.g. Decimal('237.00'))

    Returns:
        dict with keys:
            rounded_up_to   — next multiple of 10
            roundup_amount  — difference saved into jar
    """
    rounded_up_to = Decimal(math.ceil(amount / 10) * 10)
    roundup_amount = rounded_up_to - amount
    return {
        "rounded_up_to": rounded_up_to,
        "roundup_amount": roundup_amount
    }
```

### 8.2 check_milestone(old_balance, new_balance) → optional

```python
MILESTONES = [Decimal('50'), Decimal('100'), Decimal('500'), Decimal('1000')]

def check_milestone(old_balance: Decimal, new_balance: Decimal):
    """
    Returns the first milestone crossed between old and new balance.
    Returns None if no milestone was crossed.
    Used to trigger n8n milestone notification.
    """
    for milestone in MILESTONES:
        if old_balance < milestone <= new_balance:
            return milestone
    return None
```

### 8.3 Test Cases — pytest (test_services.py)

| Input (₹) | rounded_up_to | roundup_amount | Notes |
|---|---|---|---|
| 237 | 240 | 3.00 | Standard case |
| 100 | 100 | 0.00 | Exact multiple — no round-up |
| 501 | 510 | 9.00 | Just past a multiple |
| 9 | 10 | 1.00 | Small amount |
| 237.50 | 240 | 2.50 | Amount with paise |
| 9999 | 10000 | 1.00 | Large amount |
| 0.50 | 10 | 9.50 | Very small amount |

---

## 9. n8n Workflows — Detailed Spec

### 9.1 Workflow 1 — Jar Milestone Alert

**Trigger:** Webhook POST from transact view when a milestone is crossed
**Purpose:** Notify the user that their jar has crossed a savings milestone

**Nodes:**

```
1. Webhook Node
   Receives: {
     "jar_name": "Vacation Fund",
     "milestone": "100",
     "current_balance": "103.50",
     "user_email": "shreyas@example.com"
   }

2. Gmail Node — Send milestone email
   To: user_email
   Subject: "Your {jar_name} just crossed ₹{milestone}!"
   Body:
     Congratulations! Your {jar_name} jar has reached ₹{milestone}.
     Current balance: ₹{current_balance}
     Keep it up — small round-ups add up faster than you think.

3. Respond to Webhook Node
   Return 200 OK
```

**Milestone thresholds:** ₹50, ₹100, ₹500, ₹1000

---

### 9.2 Workflow 2 — Weekly Savings Digest (Bonus)

**Trigger:** n8n Schedule node — every Sunday 9AM IST
**Purpose:** Remind user how much they saved this week

```
1. Schedule Node — Every Sunday 9AM IST

2. HTTP Request Node
   GET /jars/{id}/summary/ with service account token

3. Function Node
   Extract this week's savings from summary response

4. Gmail Node — Weekly digest email
   Subject: "Your RoundUp Jar week in review"
   Body:
     This week you saved ₹{weekly_total} across {count} purchases.
     Your {jar_name} balance is now ₹{balance}.
```

---

## 10. Permissions — permissions.py

A custom permission class ensures users can only access their own jars.

```python
from rest_framework.permissions import BasePermission

class IsJarOwner(BasePermission):
    """
    Only allows access to the jar if the requesting
    user is the owner of the jar.
    Returns 403 Forbidden for all other users.
    """
    def has_object_permission(self, request, view, obj):
        return obj.user == request.user
```

This is applied on all jar-level endpoints. This is the access control decision
to call out explicitly in interviews — data isolation between users is
non-negotiable in any financial system.

---

## 11. Input Validation Rules

Every endpoint must reject bad input with a clear error message and HTTP status.

### POST `/jars/`
| Field | Rule | HTTP Status |
|---|---|---|
| name | Required | 400 |
| name | Non-blank, not just whitespace | 400 |
| name | Max 100 characters | 400 |

### POST `/jars/{id}/transact/`
| Field | Rule | HTTP Status |
|---|---|---|
| merchant | Required, string | 400 |
| merchant | Non-blank | 400 |
| merchant | Max 100 characters | 400 |
| amount | Required | 400 |
| amount | Must be a valid number | 400 |
| amount | Must be > 0 | 400 |
| amount | Must not be negative | 400 |
| jar id | Must belong to authenticated user | 403 |
| jar id | Must exist | 404 |

---

## 12. Error Handling Strategy

| Error Type | Handling |
|---|---|
| Unauthenticated request | 401 Unauthorized — "Authentication credentials were not provided" |
| Wrong user accessing jar | 403 Forbidden — DRF default message |
| Jar not found | 404 Not Found |
| Invalid amount (negative/zero) | 400 with specific field error message |
| Invalid amount (non-numeric) | 400 with specific field error message |
| Blank jar name | 400 with specific field error message |
| n8n webhook failure | Log error, continue — milestone notification is non-critical |
| DB write failure | 500 Internal Server Error — let Django handle it |

**Key principle:** n8n webhook failure must never cause the transaction to fail.
The round-up is the critical operation. The notification is a bonus.

---

## 13. Security Decisions

These are the decisions to explain in an interview — each one has a reason.

| Decision | Why |
|---|---|
| DecimalField for all money | Float arithmetic has precision errors. ₹2.9999999 ≠ ₹3. Unacceptable in financial data. |
| JWT on every endpoint | User identity must be verified on every request — no session state on the server |
| IsJarOwner permission class | Jar ID is sequential — without this, user 2 can read user 1's jar by guessing ID=1 |
| Business logic in services.py | Separated from views so it can be unit-tested independently and reused |
| ORM aggregation in summary | Database handles grouping — not Python loops. Correct and scalable. |
| Passwords hashed by Django | Never stored or logged in plain text |
| n8n webhook non-blocking | Notification failure must never break a financial operation |

---

## 14. Project Folder Structure

```
roundup_jar/
├── manage.py
├── requirements.txt
├── README.md
├── REQUIREMENTS.md
├── PRD.md
│
├── config/                     ← Django project settings
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
└── jars/                       ← Main Django app
    ├── __init__.py
    ├── models.py                ← Jar + Transaction models
    ├── serializers.py           ← DRF serializers
    ├── views.py                 ← API views (thin — no business logic)
    ├── urls.py                  ← App-level URL routing
    ├── services.py              ← calculate_roundup() + check_milestone()
    ├── permissions.py           ← IsJarOwner custom permission
    └── tests/
        ├── __init__.py
        ├── test_services.py     ← Unit tests for services.py
        └── test_views.py        ← Integration tests for endpoints
```

---

## 15. Sample API Responses — Full Set

### Successful transaction
```json
POST /api/jars/1/transact/
{
  "merchant": "Zomato",
  "amount": 237
}

Response 200:
{
  "merchant": "Zomato",
  "amount": "237.00",
  "rounded_up_to": "240.00",
  "roundup_amount": "3.00",
  "jar_balance": "3.00",
  "message": "₹3.00 added to Vacation Fund"
}
```

### Exact multiple — no round-up
```json
POST /api/jars/1/transact/
{
  "merchant": "BookMyShow",
  "amount": 300
}

Response 200:
{
  "merchant": "BookMyShow",
  "amount": "300.00",
  "rounded_up_to": "300.00",
  "roundup_amount": "0.00",
  "jar_balance": "3.00",
  "message": "No round-up — ₹300.00 is already a round number"
}
```

### Invalid amount
```json
POST /api/jars/1/transact/
{
  "merchant": "Zomato",
  "amount": -50
}

Response 400:
{
  "error": "amount must be greater than 0"
}
```

### Unauthorized jar access
```json
GET /api/jars/1/     (with a different user's token)

Response 403:
{
  "detail": "You do not have permission to perform this action."
}
```

### Monthly summary
```json
GET /api/jars/1/summary/

Response 200:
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

## 16. Build Order & Milestones

### Milestone 1 — Setup & Auth (Day 1)
- [ ] Create Django project and `jars` app
- [ ] Configure PostgreSQL connection in settings.py
- [ ] Install and configure djangorestframework-simplejwt
- [ ] Build `/auth/register/` endpoint — test in Postman
- [ ] Build `/auth/login/` endpoint — verify JWT token returned
- [ ] Confirm JWT protected endpoint returns 401 without token

### Milestone 2 — Core Models & Round-Up (Day 2)
- [ ] Build Jar model (DecimalField for balance)
- [ ] Build Transaction model (all three money fields as DecimalField)
- [ ] Run migrations — verify tables in PostgreSQL
- [ ] Write `calculate_roundup()` in services.py
- [ ] Write `check_milestone()` in services.py
- [ ] Write all pytest unit tests in test_services.py — all passing

### Milestone 3 — Jar & Transaction Endpoints (Day 3)
- [ ] Build `POST /jars/` — create jar
- [ ] Build `IsJarOwner` permission class in permissions.py
- [ ] Build `POST /jars/{id}/transact/` — full validation + round-up + balance update
- [ ] Build `GET /jars/{id}/` — jar detail with transaction list
- [ ] Test all three in Postman — verify balance updates correctly
- [ ] Test 403 — attempt to access another user's jar

### Milestone 4 — Summary & n8n (Day 4)
- [ ] Build `GET /jars/{id}/summary/` using ORM aggregation
- [ ] Verify monthly grouping works correctly in Postman
- [ ] Set up n8n (Railway or local)
- [ ] Build milestone alert workflow in n8n
- [ ] Connect transact view → n8n webhook on milestone cross
- [ ] Test: log transactions until ₹50 is crossed → verify email arrives

### Milestone 5 — Tests, README & Demo (Day 5)
- [ ] Write integration tests in test_views.py for all endpoints
- [ ] Write README.md with setup instructions
- [ ] Build Postman collection with all 8 requests in correct order
- [ ] Run full demo script end to end — screenshot every step
- [ ] Push to GitHub with clean, descriptive commit messages
- [ ] No secrets or hardcoded credentials in any file

---

## 17. Demo Script (Postman — 3 minutes)

Run in this exact order. Steps 7 and 8 are what separate you from every other fresher.

```
Step 1 — Register user
  POST /auth/register/
  Body: {"username": "shreyas", "email": "s@test.com", "password": "test1234"}
  Expected: 201, user created

Step 2 — Login and save token
  POST /auth/login/
  Body: {"username": "shreyas", "password": "test1234"}
  Copy the "access" token — paste into Authorization header for all steps below

Step 3 — Create a jar
  POST /jars/
  Body: {"name": "Vacation Fund"}
  Expected: 201, balance 0.00

Step 4 — Log 5 purchases (run all 5)
  POST /jars/1/transact/  {"merchant": "Zomato",   "amount": 237}  → saves ₹3
  POST /jars/1/transact/  {"merchant": "Swiggy",   "amount": 183}  → saves ₹7
  POST /jars/1/transact/  {"merchant": "Auto",     "amount": 54}   → saves ₹6
  POST /jars/1/transact/  {"merchant": "Chai",     "amount": 22}   → saves ₹8
  POST /jars/1/transact/  {"merchant": "Grocery",  "amount": 461}  → saves ₹9
  Running total saved: ₹33

Step 5 — View jar detail
  GET /jars/1/
  Show balance = ₹33.00, all 5 transactions listed with merchant names

Step 6 — View monthly summary
  GET /jars/1/summary/
  Show March 2026: ₹33.00 saved, 5 transactions, largest round-up ₹9

Step 7 — Show validation (this is what separates you)
  POST /jars/1/transact/  {"merchant": "Test", "amount": -50}
  Expected: 400 — "amount must be greater than 0"

Step 8 — Show access control (this is the fintech moment)
  Register a second user, login, get their token
  GET /jars/1/ with second user's token
  Expected: 403 Forbidden
```

---

## 18. What to Say in the Interview

When asked "walk me through this project" — answer in this order:

**1. The problem (10 seconds)**
"People lose small amounts passively through daily spending without realising it.
Micro-savings products like Fi's round-up solve this. I built the backend engine
that powers that logic."

**2. The fintech decision (15 seconds)**
"All monetary values are stored as DecimalField, not FloatField.
Float arithmetic has precision errors — ₹2.9999999 instead of ₹3.
In a system tracking money that belongs to a user, that is not acceptable."

**3. The architecture decision (15 seconds)**
"The round-up logic lives in services.py, completely separate from the view.
Business logic should not live inside request handlers — it needs to be
independently testable and reusable. That separation is what production
code looks like."

**4. The security decision (15 seconds)**
"Every jar is owner-scoped via a custom permission class. Even if someone
guesses a jar ID, they receive a 403. In fintech, data isolation between
users is not optional."

**5. The trade-off you made (10 seconds)**
"I chose PostgreSQL over a simpler option because transactions on financial
data need ACID compliance. A round-up that deducted the amount but failed
to update the balance would be a silent bug — PostgreSQL's atomic transactions
prevent that."

---

## 19. Definition of Done

A feature is complete when:

- [ ] All success cases return the correct HTTP status and response format
- [ ] All error cases return the correct HTTP status and message
- [ ] Data is saved correctly in PostgreSQL with correct types
- [ ] Business logic is in services.py, not views.py
- [ ] pytest tests written and passing
- [ ] Postman request added to demo collection
- [ ] No hardcoded secrets in any file
- [ ] Code committed to GitHub with a meaningful commit message

---

## 20. Future Enhancements (v2 Scope)

- Withdraw from jar (mark a goal as reached)
- Goal target — set ₹5000 goal for a jar, track progress percentage
- Multiple round-up rules — nearest ₹5, nearest ₹50 (user configurable)
- Spending insights — which merchant triggered the most savings
- Public jar sharing — share your jar progress with a friend
- CSV export of all transactions
- Simple Next.js dashboard to visualise jar growth over time

---

*This document is the single source of truth for RoundUp Jar v1.*
*All implementation decisions should reference this document.*
*Built by Shreyas GN — portfolio project for fintech engineering roles.*

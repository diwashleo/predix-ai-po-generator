# Predix - AI PO Generator

**Predix helps Shopify stores reorder stock before it runs out.** It spots products that are about to sell out, works out how many to order, and prepares a purchase order for each vendor, ready to review and send.

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

This repository contains the backend API. The frontend is a separate project and is not included.

[Example](#example) · [How it works](#how-it-works) · [Features](#features) · [Architecture](#architecture) · [Tech stack](#tech-stack) · [Local setup](#local-setup) · [My role](#my-role)

## Example

A demo store in December has four products. Predix flags the ones running low:

| Product | In stock | Sold per day | Days left | Risk | Suggested order |
|---|---:|---:|---:|---|---:|
| Merino Wool Beanie | 25 | 6.1 | 4 | High | **400** |
| Insulated Winter Jacket | 18 | 3.9 | 5 | High | **250** |
| Steel Water Bottle | 60 | 4.9 | 12 | Medium | **105** |
| Trail Running Socks | 400 | 4.9 | 82 | Safe | Not needed |

The beanie and jacket quantities are higher because December is peak season for winter products. The water bottle is only a medium risk, but it comes from the same vendor, so it joins the same order.

Once approved, this becomes one purchase order for $14,151, which the vendor can open from a link or download as a PDF.

*These results come from running the project's own code on made-up sample data. Product seasons were set by hand, with no live AI call.*

## How it works

1. **Sync:** pulls products, stock, costs and the last 30 days of orders from Shopify, every hour or on request.
2. **Classify:** an AI model labels each new product as seasonal or year-round and picks its peak months.
3. **Score:** calculates average daily sales, trend, volatility and days of stock left.
4. **Draft:** groups high-risk products by vendor and adds that vendor's medium-risk products.
5. **Review:** the merchant adjusts quantities, then turns the draft into a purchase order.
6. **Share:** the vendor gets a PDF or a link that expires after 30 days, with no login needed.

### Where AI is used

AI handles the parts that need judgement. A formula handles the numbers, so every quantity can be checked.

| Task | Handled by |
|---|---|
| Deciding if a product is seasonal, and when it peaks | AI |
| Answering questions like "Why is this quantity so high?" | AI |
| Risk levels and order quantities | Formula |

```
order quantity = (daily sales × trend × season × days to cover)
               + safety stock
               − current stock
```

- **Season** is 2.0 in a peak month, 1.5 in the month before one, and 1.0 otherwise.
- **Safety stock** covers 5 to 10 extra days, depending on how unpredictable sales are.
- The result is rounded up to fit the product's minimum order quantity, or to the nearest 5.

## Features

**Inventory and ordering**
- Shopify sync for products, stock, costs and orders
- High, medium and safe risk levels, with a low-confidence flag
- Draft orders rebuilt automatically after each sync
- Purchase orders with numbering, delivery dates, PDF export and vendor links
- AI chat that explains a product or draft in plain language
- Dashboard with risk counts and estimated revenue at risk

**Platform**
- Email and password or Google sign-in, with password reset by email
- Shopify subscription billing with a free trial
- Admin API for users, stores, analytics and system health
- Encrypted Shopify tokens, signature-checked webhooks and rate limiting

## Architecture

```mermaid
flowchart LR
    Shopify[Shopify] --> Sync[Sync service]
    Scheduler[Hourly scheduler] --> Sync
    Sync --> AI[AI client<br/>Groq or Claude]
    Sync --> Risk[Risk calculator]
    Risk --> Draft[Auto-draft service]
    Draft --> DB[(PostgreSQL)]
    DB --> API[FastAPI]
    API --> AI
    API --> Merchant[Merchant frontend]
    API --> Vendor[Vendor link and PDF]
```

```
app/
├── main.py          App entry point and routers
├── config.py        Settings from environment variables
├── api/v1/          API endpoints, including admin/
├── db/models/       Database tables
├── models/          Request and response schemas
└── services/        Shopify, AI, calculations, drafts, orders, email, scheduler
alembic/             Database migrations
scripts/             Setup and maintenance scripts
tests/               Tests
```

## Tech stack

| Area | Tools |
|---|---|
| API | Python, FastAPI, Pydantic |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| AI | Groq or Anthropic Claude (switch with one setting) |
| Shopify | GraphQL Admin API, OAuth, webhooks, billing |
| Background jobs and rate limits | APScheduler, SlowAPI, Redis |
| Security | JWT, bcrypt, Fernet encryption |
| PDF and email | ReportLab, Resend |
| Deployment | Docker, Docker Compose |

## Local setup

**You need:** Python 3.11, a PostgreSQL database, and Redis if rate limiting is on. Shopify, Google, Resend and AI features also need their own API keys.

**1. Install**

```bash
git clone https://github.com/diwashleo/predix-ai-po-generator.git
cd predix-ai-po-generator
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

**2. Add your settings**

```bash
cp .env.example .env          # Windows: copy .env.example .env
python scripts/generate_encryption_key.py
```

Copy the generated key into `ENCRYPTION_KEY` and fill in the rest of `.env`. Start `DATABASE_URL` with `postgresql+psycopg2://`, because plain `postgresql://` fails with recent SQLAlchemy versions.

Then add these required settings, which are missing from `.env.example`. Use any placeholder for services you aren't using:

```env
GROQ_MODEL=llama-3.3-70b-versatile
ANTHROPIC_API_KEY=placeholder
ANTHROPIC_MODEL=placeholder
GOOGLE_CLIENT_ID=placeholder
GOOGLE_CLIENT_SECRET=placeholder
GOOGLE_REDIRECT_URI=http://localhost:8000/api/v1/auth/google/callback
BACKEND_URL=http://localhost:8000
RATE_LIMIT_ENABLED=false
RATE_LIMIT_PRODUCTS=100/minute
RATE_LIMIT_DRAFTS=30/minute
```

**3. Create the database tables** (new database only)

```bash
python scripts/create_tables.py
alembic stamp head
```

**4. Start the API**

```bash
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs to explore and try the API.

**Using Docker instead of step 4:** `docker compose up -d --build` starts the API and Redis. You still need your own PostgreSQL database.

### Tests

```bash
pytest tests/test_risk_calculator.py tests/test_models.py tests/test_reorder_engine.py
```

These cover the calculations and data validation, and need no database or real AI key. The other tests need live services, and some API tests are out of date.

## Known limitations

- Only the first variant of each Shopify product is synced.
- Some debug and manual-sync endpoints have no login check. Protect or remove them before deploying.

## My role

I built the backend: the API, Shopify integration, AI features, risk and reorder calculations, purchase order workflow, authentication and billing.

Other contributors set up the initial database models and migrations, and the Docker configuration.

## License

All rights reserved. No open-source license is granted.

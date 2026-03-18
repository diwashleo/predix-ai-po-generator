# 🔮 Predix — AI-Powered Stockout Guard for Shopify D2C Brands

Predix is a **FastAPI** backend that connects to Shopify stores, analyses inventory & sales velocity, and uses AI to automatically generate Purchase Orders (POs) before stockouts happen.

---

## ✨ Features

| Domain                  | Highlights                                                      |
| ----------------------- | --------------------------------------------------------------- |
| **Shopify Integration** | OAuth install flow, product/order/inventory sync, webhooks      |
| **AI Chat**             | AI-powered PO recommendation chat (Groq · Anthropic switchable) |
| **Inventory Analytics** | Risk scoring, volatility detection, demand forecasting          |
| **Purchase Orders**     | Draft generation, vendor management, PDF export                 |
| **Auth**                | Email/password + Google OAuth, JWT access/refresh tokens        |
| **Admin Panel**         | User, store, analytics & system management endpoints            |
| **Billing**             | Subscription & usage billing endpoints                          |
| **Rate Limiting**       | Per-endpoint limits via SlowAPI                                 |
| **Background Jobs**     | APScheduler for periodic inventory sync                         |
| **Email**               | Transactional email via Resend                                  |

---

## 🏗️ Tech Stack

- **Runtime** — Python 3.11, FastAPI, Uvicorn
- **Database** — PostgreSQL (Neon cloud), SQLAlchemy ORM, Alembic migrations
- **Cache** — Redis 7
- **AI** — Groq (`llama-3.3-70b-versatile`) / Anthropic Claude (switchable)
- **Auth** — JWT (python-jose), bcrypt, Google OAuth
- **Infra** — Docker, Docker Compose

---

## 📁 Project Structure

```
Predix_BE/
├── app/
│   ├── main.py            # FastAPI app entry point, middleware, routers
│   ├── config.py          # Pydantic settings (env vars)
│   ├── api/
│   │   └── v1/            # Route handlers (auth, products, sync, chat, …)
│   │       └── admin/     # Admin-only endpoints
│   ├── db/                # Database session & base models
│   ├── models/            # SQLAlchemy ORM models
│   └── services/          # Business logic, AI, scheduler, rate limiter
├── alembic/               # Database migration scripts
├── scripts/               # Utility & maintenance scripts
├── tests/                 # Pytest test suite
├── requirements.txt
├── entrypoint.sh          # Container startup: runs migrations then starts uvicorn
├── Dockerfile
├── docker-compose.yml
├── alembic.ini
└── .env.example
```

---

## ⚙️ Environment Variables

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

| Variable               | Description                                   |
| ---------------------- | --------------------------------------------- |
| `DATABASE_URL`         | Neon PostgreSQL connection string             |
| `REDIS_URL`            | Redis URL (e.g. `redis://localhost:6379/0`)   |
| `JWT_SECRET_KEY`       | Secret key for JWT signing (32+ chars)        |
| `ENCRYPTION_KEY`       | Key for encrypting Shopify tokens (32+ chars) |
| `AI_PROVIDER`          | `groq` or `anthropic`                         |
| `GROQ_API_KEY`         | Groq API key                                  |
| `ANTHROPIC_API_KEY`    | Anthropic API key (if using Claude)           |
| `SHOPIFY_API_KEY`      | Shopify Partner app API key                   |
| `SHOPIFY_API_SECRET`   | Shopify Partner app secret                    |
| `SHOPIFY_REDIRECT_URI` | OAuth callback URL                            |
| `GOOGLE_CLIENT_ID`     | Google OAuth client ID                        |
| `GOOGLE_CLIENT_SECRET` | Google OAuth client secret                    |
| `GOOGLE_REDIRECT_URI`  | Google OAuth redirect URI                     |
| `RESEND_API_KEY`       | Resend email API key                          |
| `MAIL_FROM`            | Sender email address                          |
| `FRONTEND_URL`         | Frontend origin (CORS)                        |
| `BACKEND_URL`          | Backend public URL                            |
| `ENVIRONMENT`          | `development` or `production`                 |
| `RATE_LIMIT_ENABLED`   | `true` / `false`                              |

> See `.env.example` for the full list including rate limit defaults.

---

## 🚀 Local Setup (without Docker)

### Prerequisites

- Python 3.11+
- Redis running locally (`redis-server`)
- A [Neon](https://neon.tech) PostgreSQL database

### Steps

```bash
# 1. Clone the repo
git clone <repo-url>
cd Predix_BE

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env with your actual values

# 5. Run database migrations
alembic upgrade head

# 6. Start the development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at **http://localhost:8000**

---

## 🐳 Docker Setup

> Make sure Docker and Docker Compose v2 are installed.

```bash
# 1. Configure environment
cp .env.example .env
# Edit .env — set DATABASE_URL, API keys, etc.
# REDIS_URL is automatically set to the Redis container

# 2. Build and start all services (API + Redis)
docker compose up -d --build

# 3. View logs
docker compose logs -f api
```

> **Migrations run automatically** — `entrypoint.sh` executes `alembic upgrade head` every time the container starts before launching the server.

To stop:

```bash
docker compose down
```

> **Note:** PostgreSQL is hosted on Neon (external), so no local Postgres container is needed. Just ensure `DATABASE_URL` is correct in `.env`.

---

## 🗄️ Database Migrations (Alembic)

```bash
# Apply all pending migrations
alembic upgrade head

# Create a new migration (after changing models)
alembic revision --autogenerate -m "describe your change"

# Rollback one step
alembic downgrade -1

# Check current migration version
alembic current
```

---

## 🧪 Running Tests

```bash
pytest tests/ -v
```

---

## 📡 API Documentation

Once the server is running, interactive docs are available at:

| URL                                  | Description                |
| ------------------------------------ | -------------------------- |
| `http://localhost:8000/docs`         | Swagger UI (interactive)   |
| `http://localhost:8000/redoc`        | ReDoc (readable)           |
| `http://localhost:8000/health`       | Health check               |
| `http://localhost:8000/debug/routes` | List all registered routes |

### API Modules (`/api/v1/`)

| Prefix             | File                 | Description                             |
| ------------------ | -------------------- | --------------------------------------- |
| `/auth`            | `auth.py`            | Shopify OAuth install & callback        |
| `/auth`            | `auth_user.py`       | Email/password register, login, refresh |
| `/auth`            | `auth_google.py`     | Google OAuth login                      |
| `/products`        | `products.py`        | Product listing & risk analysis         |
| `/sync`            | `sync.py`            | Trigger Shopify data sync               |
| `/chat`            | `chat.py`            | AI chat for PO recommendations          |
| `/vendors`         | `vendors.py`         | Vendor CRUD                             |
| `/vendor-drafts`   | `vendor_drafts.py`   | AI-generated PO drafts                  |
| `/purchase-orders` | `purchase_orders.py` | Purchase order management               |
| `/webhooks`        | `webhooks.py`        | Shopify webhook handlers                |
| `/billing`         | `billing.py`         | Subscription & billing                  |
| `/public`          | `public.py`          | Public-facing endpoints                 |
| `/admin/*`         | `admin/`             | Admin: users, stores, analytics, system |

---

## 🛠️ Utility Scripts

Located in `scripts/`:

| Script                       | Purpose                                      |
| ---------------------------- | -------------------------------------------- |
| `create_admin.py`            | Create an admin user                         |
| `set_admin_password.py`      | Reset admin password                         |
| `generate_encryption_key.py` | Generate a secure `ENCRYPTION_KEY`           |
| `migrate_encrypt_tokens.py`  | Encrypt existing plaintext tokens            |
| `hmac_generator.py`          | Generate HMAC for Shopify webhook validation |

Run any script with:

```bash
python scripts/<script_name>.py
```

---

## 🔐 Security Notes

- All Shopify access tokens are **encrypted at rest** using `ENCRYPTION_KEY`
- JWT tokens use HS256 with configurable expiry
- Passwords are hashed with bcrypt
- The Docker container runs as a **non-root user**
- Rate limiting is enforced per-endpoint

---

## 📄 License

Private — All rights reserved.

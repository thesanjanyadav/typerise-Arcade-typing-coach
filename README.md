# TypeRise

**TypeRise** is an arcade-meets-SaaS typing coach web application built with **FastAPI**, **SQLAlchemy**, **SQLite**, and vanilla **HTML / CSS / JavaScript**. Practice typing with live telemetry, earn coins on spotless personal bests with a Pro subscription, redeem official merch, and manage Pro memberships via manual UPI QR verification.

---

## Features

- **Typing Coach (Free for everyone):**
  - 7 curated passages with randomized selection (`New passage`) and instant restart.
  - Real-time character highlighting (green correct, red mistake with shake animation, blinking cyan caret) that never blocks typing flow.
  - Live stats bar updating every 100 ms (WPM, accuracy, streak, timer).
  - History page with a **Chart.js** WPM progression line chart and **Commonly Mistyped Letters** top-5 breakdown.
- **Pro Coin Engine:**
  - Active Pro members earn coins when achieving **100% accuracy**:
    - First attempt at 100% accuracy: **10 coins**.
    - Subsequent 100% accuracy runs faster than the previous attempt: `max(5, round((WPM - previous_WPM) * 2))` coins.
  - Confetti burst and animated coin count-up on coin rewards.
- **Pro Merch Store:**
  - Locked/blurred preview for free users with an **Unlock Pro** CTA.
  - Seeded merch catalog (`Water Bottle`, `Hoodie`, `Tote Bag`, `Pen`, `Pencil`, `Umbrella`) with stock tracking, atomic purchases, sold-out overlays, and **My Orders** history.
- **Manual UPI QR Pro Flow & Admin Console:**
  - Scan `/static/qr.png`, pay ₹100/month, and submit the unique UPI transaction ID, payer name, and phone number.
  - Admin console (`/admin`, enforced on both frontend and backend) with atomic approve/reject workflows, Pro extension (`max(now, current_pro_expiry) + 30 days`), and review history filters.

---

## Setup Steps

1. **Create and activate a virtual environment (Python 3.11+):**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set strong values for:
   - `SECRET_KEY` (e.g. generate with `python -c "import secrets; print(secrets.token_hex(32))"`)
   - `ADMIN_EMAIL`
   - `ADMIN_PASSWORD`

4. **Seed default data & create the Admin user:**
   ```bash
   python -m app.seed
   ```
   This initializes `typerise.db`, seeds the typing passages and store products, and creates or promotes the admin user from `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env`.

5. **Run the development server:**
   ```bash
   uvicorn app.main:app --reload
   ```
   Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser.

## Deploying to Vercel

Vercel detects the FastAPI application in `app/main.py`; no custom build command or
`vercel.json` is required. Before deploying, add these environment variables in
**Project Settings → Environment Variables**:

- `SECRET_KEY`: a long, random secret (do not use the example value).
- `DATABASE_URL`: a persistent PostgreSQL connection URL from your database provider.
  Vercel serverless filesystems are ephemeral, so the default SQLite database is not
  suitable for deployment. Standard `postgres://` and `postgresql://` URLs are supported.
- `ADMIN_EMAIL` and `ADMIN_PASSWORD`: credentials for the admin account.
- `COOKIE_SECURE`: set to `true` for the deployed HTTPS site.

Apply the variables to the Production environment (and Preview if needed), then
redeploy. If the deployment still returns a 500, check **Deployments → [deployment] →
Functions → Logs** for the startup exception; missing `SECRET_KEY` or an invalid/
non-persistent `DATABASE_URL` prevents the app from starting.

---

## Replacing the UPI QR Image

The Go Pro page renders the QR image from `static/qr.png`.
To use your own UPI QR code:
1. Export or save your UPI QR code image as a PNG file named `qr.png`.
2. Replace `static/qr.png` with your new image (recommended square dimensions, e.g. `512x512` px).
3. Refresh `/gopro` in your browser.

---

## Running Tests

Run the full `pytest` suite:
```bash
pytest -v
```

---

## Folder Structure

```text
typerise/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app, lifespan seeding, static & SPA routes
│   ├── config.py            # Environment-backed configuration (.env)
│   ├── database.py          # SQLAlchemy engine & session dependency
│   ├── models.py            # User, Passage, Attempt, Product, Purchase, Payment
│   ├── schemas.py           # Pydantic request/response schemas
│   ├── auth.py              # Password hashing, httpOnly cookies, auth routes & guards
│   ├── seed.py              # Passages/products seeding & admin CLI
│   ├── routers/
│   │   ├── typing.py        # Passages, attempts, history, top mistakes
│   │   ├── store.py         # Pro merch store & atomic purchases
│   │   ├── payments.py      # Go Pro pricing & manual UPI submissions
│   │   └── admin.py         # Admin payment queue & atomic approve/reject
│   └── services/
│       ├── metrics.py       # WPM, accuracy, streak & mistake aggregation
│       └── coins.py         # Pro expiry & coin reward calculations
├── static/
│   ├── index.html           # SPA shell
│   ├── qr.png               # UPI QR code image
│   ├── css/
│   │   └── styles.css       # Arcade-meets-SaaS glassmorphic theme (dark + light)
│   └── js/
│       ├── confetti.js      # Confetti canvas & count-up animation
│       ├── api.js           # Fetch API client
│       └── app.js           # Router, typing engine, Chart.js, store, admin UI
├── tests/
│   ├── conftest.py
│   ├── test_metrics.py
│   ├── test_coins.py
│   ├── test_auth_and_admin.py
│   ├── test_payments.py
│   ├── test_store.py
│   └── test_typing.py
├── .env.example
├── requirements.txt
└── README.md
```

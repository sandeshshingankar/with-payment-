# vector.io Hackathon — Python + FastAPI Backend

## Stack
| Layer     | Tech                         |
|-----------|------------------------------|
| Backend   | Python 3.11+ · FastAPI       |
| Payments  | Razorpay (₹249 / team)       |
| Server    | Uvicorn (ASGI)               |
| Storage   | JSON flat-file (zero-setup)  |

---

## File Structure
```
vector-hackathon/
├── main.py               ← FastAPI app (all routes)
├── requirements.txt      ← Python dependencies
├── .env.example          ← Config template
├── .env                  ← Your actual keys (DO NOT commit)
├── .gitignore
├── registrations.json    ← Auto-created on first registration
└── public/
    ├── index.html        ← Frontend (served by FastAPI)
    └── image.png         ← Copy your college banner here
```

---

## Quick Start (3 steps)

### Step 1 — Install Python dependencies
```bash
# Create and activate a virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# Install packages
pip install -r requirements.txt
```

### Step 2 — Configure environment
```bash
cp .env.example .env
```
Open `.env` and paste your Razorpay keys:
```
RAZORPAY_KEY_ID=rzp_test_xxxxxxxxxxxxxxxxxxxx
RAZORPAY_KEY_SECRET=xxxxxxxxxxxxxxxxxxxxxxxx
ADMIN_KEY=pick_something_strong
```

### Step 3 — Run
```bash
uvicorn main:app --reload --port 8000
```
Open **http://localhost:8000** — the registration page loads instantly.

---

## Get Razorpay Keys (free, 5 minutes)

1. Sign up at [razorpay.com](https://razorpay.com) (free account)
2. **Settings → API Keys → Generate Test Key**
3. Copy the **Key ID** (`rzp_test_...`) and **Key Secret**
4. Paste both into your `.env`
5. **Test payments** — in the Razorpay popup use:
   - UPI ID: `success@razorpay`
   - Any future card expiry, any CVV
6. Switch to **Live keys** (`rzp_live_...`) before the event goes public

---

## API Reference

### `POST /api/create-order`
Creates a Razorpay order for ₹249.

**Request body:**
```json
{
  "team_name": "ByteForce",
  "leader_name": "Rahul Sharma",
  "team_size": "3 Members",
  "email": "rahul@example.com",
  "phone": "9876543210",
  "college": "NMIET Talegaon",
  "idea": "AI-powered attendance system"
}
```
**Response:**
```json
{
  "order_id": "order_Pxxxxxxxxxxxxxxx",
  "amount": 24900,
  "currency": "INR",
  "razorpay_key_id": "rzp_test_..."
}
```

---

### `POST /api/verify-payment`
Verifies Razorpay signature and marks registration as paid.

**Request body:**
```json
{
  "razorpay_order_id": "order_Pxxxxxxxxxxxxxxx",
  "razorpay_payment_id": "pay_Pxxxxxxxxxxxxxxx",
  "razorpay_signature": "<hmac_sha256_signature>"
}
```

---

### `GET /api/registrations?key=YOUR_ADMIN_KEY`
Returns all confirmed (paid) registrations.

```bash
curl "http://localhost:8000/api/registrations?key=vector_admin_2026"
```

---

### `GET /api/stats`
Public count of registrations.

---

### `GET /docs`
Auto-generated interactive API docs (FastAPI's built-in Swagger UI).

---

## Deploy to Production

### Option A — Render.com (free tier, easiest)
1. Push project to GitHub
2. New **Web Service** → connect repo
3. **Build command:** `pip install -r requirements.txt`
4. **Start command:** `uvicorn main:app --host 0.0.0.0 --port 8000`
5. Add env vars (`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `ADMIN_KEY`) in Render dashboard
6. That's it — Render gives you a public URL

### Option B — VPS (DigitalOcean / Hostinger / any Linux server)
```bash
pip install -r requirements.txt
# Run with gunicorn for production
pip install gunicorn
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```
Point your Nginx reverse proxy at port 8000.

### Option C — Docker
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## ⚠️ Before Going Live Checklist
- [ ] Replace test Razorpay keys with live keys
- [ ] Change `ADMIN_KEY` to something strong and secret
- [ ] Enable HTTPS on your server (Render does this automatically)
- [ ] Tighten CORS in `main.py`: change `allow_origins=["*"]` to your actual domain
- [ ] Back up `registrations.json` regularly (or migrate to PostgreSQL)

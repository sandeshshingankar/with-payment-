import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

import razorpay
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr, field_validator

# ── Config ────────────────────────────────────────────────────────────────────
RAZORPAY_KEY_ID     = os.getenv("RAZORPAY_KEY_ID",     "rzp_test_REPLACE_WITH_YOUR_KEY_ID")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "REPLACE_WITH_YOUR_KEY_SECRET")
ADMIN_KEY           = os.getenv("ADMIN_KEY",           "vector_admin_2026")
REGISTRATION_FEE    = 24900   # ₹249 in paise
DB_FILE             = Path("registrations.json")

# ── Razorpay client ───────────────────────────────────────────────────────────
rzp_client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))

# ── FastAPI app ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="vector.io Hackathon API",
    description="Registration + Razorpay payment backend for vector.io Hackathon 2026",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # tighten in production to your domain
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Flat-file DB helpers ──────────────────────────────────────────────────────
def load_db() -> list[dict]:
    if not DB_FILE.exists():
        DB_FILE.write_text("[]")
    try:
        return json.loads(DB_FILE.read_text())
    except Exception:
        return []

def save_db(data: list[dict]) -> None:
    DB_FILE.write_text(json.dumps(data, indent=2))

# ── Pydantic models ───────────────────────────────────────────────────────────
class RegistrationRequest(BaseModel):
    team_name   : str
    leader_name : str
    team_size   : str
    email       : EmailStr
    phone       : str
    college     : str
    idea        : Optional[str] = ""

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        digits = v.replace(" ", "").replace("-", "")
        if not digits.isdigit() or len(digits) != 10:
            raise ValueError("Phone must be a 10-digit number.")
        return digits

    @field_validator("team_name", "leader_name", "college", "team_size")
    @classmethod
    def not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("This field cannot be empty.")
        return v.strip()


class PaymentVerifyRequest(BaseModel):
    razorpay_order_id   : str
    razorpay_payment_id : str
    razorpay_signature  : str


# ── API routes ────────────────────────────────────────────────────────────────

@app.post("/api/create-order", summary="Create a Razorpay order for ₹249 registration")
async def create_order(data: RegistrationRequest):
    db = load_db()

    # Duplicate check
    existing = next(
        (r for r in db if r["email"].lower() == data.email.lower() and r["paid"]), None
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail="This email is already registered with a confirmed payment.",
        )

    # Create Razorpay order
    try:
        order = rzp_client.order.create(
            {
                "amount"  : REGISTRATION_FEE,
                "currency": "INR",
                "receipt" : f"vec_{int(time.time())}",
                "notes"   : {
                    "team_name"  : data.team_name,
                    "leader_name": data.leader_name,
                    "email"      : data.email,
                    "phone"      : data.phone,
                    "college"    : data.college,
                },
            }
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Razorpay error: {str(e)}")

    # Persist pending registration
    record = {
        "id"          : str(uuid.uuid4()),
        "order_id"    : order["id"],
        "team_name"   : data.team_name,
        "leader_name" : data.leader_name,
        "team_size"   : data.team_size,
        "email"       : data.email,
        "phone"       : data.phone,
        "college"     : data.college,
        "idea"        : data.idea or "",
        "paid"        : False,
        "payment_id"  : None,
        "created_at"  : datetime.utcnow().isoformat(),
        "paid_at"     : None,
    }
    db.append(record)
    save_db(db)

    return {
        "order_id"       : order["id"],
        "amount"         : order["amount"],
        "currency"       : order["currency"],
        "razorpay_key_id": RAZORPAY_KEY_ID,
    }


@app.post("/api/verify-payment", summary="Verify Razorpay signature and confirm registration")
async def verify_payment(data: PaymentVerifyRequest):
    # HMAC-SHA256 signature verification
    body      = f"{data.razorpay_order_id}|{data.razorpay_payment_id}"
    expected  = hmac.new(
        RAZORPAY_KEY_SECRET.encode(),
        body.encode(),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected, data.razorpay_signature):
        raise HTTPException(status_code=400, detail="Payment verification failed: signature mismatch.")

    # Mark registration as paid
    db  = load_db()
    idx = next((i for i, r in enumerate(db) if r["order_id"] == data.razorpay_order_id), None)

    if idx is None:
        raise HTTPException(status_code=404, detail="Order not found.")

    db[idx]["paid"]       = True
    db[idx]["payment_id"] = data.razorpay_payment_id
    db[idx]["paid_at"]    = datetime.utcnow().isoformat()
    save_db(db)

    print(f"✅  Payment confirmed — {db[idx]['team_name']} ({db[idx]['email']})")
    return {"success": True, "registration": db[idx]}


@app.get("/api/registrations", summary="Admin: list all paid registrations")
async def list_registrations(key: str = Query(..., description="Admin secret key")):
    if key != ADMIN_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized.")
    db   = load_db()
    paid = [r for r in db if r["paid"]]
    return {"count": len(paid), "registrations": paid}


@app.get("/api/stats", summary="Public: registration counts")
async def stats():
    db = load_db()
    return {
        "total_registered": sum(1 for r in db if r["paid"]),
        "total_pending"   : sum(1 for r in db if not r["paid"]),
    }


# ── Serve frontend (public/) ──────────────────────────────────────────────────
PUBLIC_DIR = Path("public")
if PUBLIC_DIR.exists():
    app.mount("/static", StaticFiles(directory="public"), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_index():
        return FileResponse("public/index.html")

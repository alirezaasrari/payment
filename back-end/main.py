# main.py
import os
from datetime import datetime

import requests
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import Column, DateTime, Float, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

# --- Load Environment Variables ---
load_dotenv()

# --- Configuration ---
ZARRINPAL_MERCHANT_ID = os.getenv("ZARRINPAL_MERCHANT_ID")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./payments.db") # Default to SQLite if not set

# URLs for ZarinPal
ZP_REQUEST_URL = "https://api.zarinpal.com/pg/v4/payment/request.json"
ZP_VERIFY_URL = "https://api.zarinpal.com/pg/v4/payment/verify.json"
ZP_STARTPAY = "https://www.zarinpal.com/pg/StartPay/{}" # Format with authority

# Application URLs (adjust if running on different ports/domains)
# Make sure your callback URL is correctly registered with ZarinPal if not localhost
CALLBACK_URL = "http://localhost:8000/verify" 
BASE_URL = "http://localhost:8000" # Your backend base URL

# --- Database Setup ---
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# --- Database Models ---
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String, unique=True, index=True)
    wallet_balance = Column(Float, default=0.0) # Using Float for currency, though Decimal is better for production

class Payment(Base):
    __tablename__ = "payments"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, index=True)
    authority = Column(String, unique=True, index=True) # Authority is unique per transaction
    amount = Column(Float) # Amount in smallest currency unit (e.g., Rials)
    status = Column(String, default="pending", index=True) # pending, paid, failed, canceled
    ref_id = Column(String, nullable=True) # Reference ID from ZarinPal
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# Create tables if they don't exist
Base.metadata.create_all(bind=engine)

# --- Dependency for DB Session ---
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- Pydantic Models for Request/Response ---
class PaymentCreateRequest(BaseModel):
    user_id: int
    amount: Float

class PaymentCreateResponse(BaseModel):
    pay_url: str

class WalletRechargeResponse(BaseModel):
    status: str
    message: str | None = None
    ref_id: str | None = None
    new_wallet_balance: Float | None = None

# --- FastAPI Application ---
app = FastAPI(title="Payment Gateway Service")

# --- Routes ---

@app.post("/create-payment", response_model=PaymentCreateResponse)
async def create_payment(
    payment_request: PaymentCreateRequest,
    db: Session = Depends(get_db)
):
    """
    Initiates a payment process.
    Saves a pending payment record and returns a URL to redirect the user.
    """
    if not ZARRINPAL_MERCHANT_ID or ZARRINPAL_MERCHANT_ID == "YOUR_MERCHANT_ID_HERE":
        raise HTTPException(status_code=500, detail="Merchant ID not configured.")

    user = db.query(User).filter(User.id == payment_request.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    if payment_request.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive.")

    # Prepare data for ZarinPal API
    payload = {
        "merchant_id": ZARRINPAL_MERCHANT_ID,
        "amount": int(payment_request.amount), # ZarinPal expects integer amount (e.g., Rials)
        "callback_url": CALLBACK_URL,
        "description": f"Wallet recharge for user {payment_request.user_id}",
        "metadata": {"user_id": str(payment_request.user_id)} # Optional: send user_id in metadata
    }

    try:
        response = requests.post(ZP_REQUEST_URL, json=payload)
        response.raise_for_status() # Raise HTTPError for bad responses (4xx or 5xx)
        result = response.json()

        if result.get("data", {}).get("code") == 100:
            authority = result["data"]["authority"]

            # ✅ Save pending payment in DB BEFORE redirecting user
            new_payment = Payment(
                user_id=payment_request.user_id,
                authority=authority,
                amount=payment_request.amount,
                status="pending",
                ref_id=None # Not available yet
            )
            db.add(new_payment)
            db.commit()
            db.refresh(new_payment) # Refresh to get the ID if needed later

            pay_url = ZP_STARTPAY.format(authority)
            return PaymentCreateResponse(pay_url=pay_url)
        else:
            # Log the error from ZarinPal
            error_message = result.get("errors", {}).get("message", "Unknown ZarinPal error")
            raise HTTPException(status_code=400, detail=f"Payment initiation failed: {error_message}")

    except requests.exceptions.RequestException as e:
        print(f"Error contacting ZarinPal API: {e}")
        raise HTTPException(status_code=500, detail="Error communicating with payment gateway.")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@app.get("/verify")
async def verify_payment(
    authority: str,
    status: str,
    db: Session = Depends(get_db)
):
    """
    Callback endpoint for ZarinPal. Verifies the payment and updates user wallet.
    """
    if not ZARRINPAL_MERCHANT_ID or ZARRINPAL_MERCHANT_ID == "YOUR_MERCHANT_ID_HERE":
        return RedirectResponse(url=f"{BASE_URL}/payment-status?message=Server not configured")

    # ✅ Find payment in DB using authority
    payment = db.query(Payment).filter(Payment.authority == authority).first()

    if not payment:
        # Log this: someone might be trying to use an invalid authority
        print(f"Verification called with unknown authority: {authority}")
        return RedirectResponse(url=f"{BASE_URL}/payment-status?message=Invalid payment transaction.")

    # ✅ Prevent double charging or re-verification
    if payment.status == "paid":
        print(f"Payment already verified for authority: {authority}")
        # Redirect to a status page, potentially showing already paid
        return RedirectResponse(url=f"{BASE_URL}/payment-status?message=Payment already successful! Ref ID: {payment.ref_id}")
        
    if payment.status == "failed" or payment.status == "canceled":
        print(f"Payment was previously {payment.status} for authority: {authority}")
        return RedirectResponse(url=f"{BASE_URL}/payment-status?message=Payment was cancelled or failed.")

    # If status is not OK from ZarinPal
    if status.lower() != "ok":
        payment.status = "canceled"
        db.commit()
        print(f"Payment canceled by user for authority: {authority}")
        return RedirectResponse(url=f"{BASE_URL}/payment-status?message=Payment was cancelled.")

    # ✅ Now, perform the actual verification with ZarinPal
    # Use the amount stored in our DB to prevent tampering
    payload = {
        "merchant_id": ZARRINPAL_MERCHANT_ID,
        "authority": authority,
        "amount": int(payment.amount), # Must match the amount requested
    }

    try:
        response = requests.post(ZP_VERIFY_URL, json=payload)
        response.raise_for_status()
        result = response.json()

        if result.get("data", {}).get("code") == 100:
            # Payment successful!
            ref_id = str(result["data"]["ref_id"])
            
            # Update payment status and save ref_id
            payment.status = "paid"
            payment.ref_id = ref_id
            
            # ✅ Charge user's wallet
            user = db.query(User).filter(User.id == payment.user_id).first()
            if user:
                user.wallet_balance += payment.amount
                db.commit() # Commit wallet update and payment status update

                print(f"Payment successful. Authority: {authority}, Ref ID: {ref_id}, User ID: {payment.user_id}, Amount: {payment.amount}, New Balance: {user.wallet_balance}")
                
                # Redirect to a success page on your frontend
                # Pass necessary info for the frontend to display
                return RedirectResponse(url=f"{BASE_URL}/payment-status?status=success&ref_id={ref_id}&balance={user.wallet_balance}")
            else:
                # This case is unlikely if User model exists and payment was saved correctly
                print(f"Error: User {payment.user_id} not found during verification for authority {authority}")
                payment.status = "failed" # Mark payment as failed if user is missing
                db.commit()
                return RedirectResponse(url=f"{BASE_URL}/payment-status?message=Payment verified, but user not found. Please contact support.")

        else:
            # Verification failed from ZarinPal's side
            payment.status = "failed"
            db.commit()
            error_message = result.get("errors", {}).get("message", "Verification failed")
            print(f"ZarinPal verification failed for authority {authority}: {error_message}")
            return RedirectResponse(url=f"{BASE_URL}/payment-status?message=Verification failed: {error_message}")

    except requests.exceptions.RequestException as e:
        print(f"Error contacting ZarinPal verification API: {e}")
        payment.status = "failed" # Mark as failed if API call fails
        db.commit()
        return RedirectResponse(url=f"{BASE_URL}/payment-status?message=Error communicating with payment gateway during verification.")
    except Exception as e:
        print(f"An unexpected error occurred during verification: {e}")
        payment.status = "failed"
        db.commit()
        return RedirectResponse(url=f"{BASE_URL}/payment-status?message=An internal server error occurred during verification.")

# --- Example Route to Add Initial Users/Check Balance (for testing) ---
# You'd typically have a more robust user management system
@app.post("/users")
async def add_user(username: str, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == username).first():
        raise HTTPException(status_code=400, detail="Username already exists")
    new_user = User(username=username, wallet_balance=0.0)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "User created", "user_id": new_user.id, "username": new_user.username}

@app.get("/users/{user_id}/balance")
async def get_user_balance(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user_id": user.id, "username": user.username, "wallet_balance": user.wallet_balance}

# --- Running the Server ---
# To run: uvicorn main:app --reload

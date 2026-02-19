"""
Module 9: Security Layer
JWT authentication, RBAC, data masking, and action logging.
"""
import os
import re
from datetime import datetime, timedelta
from typing import Optional, List

import bcrypt
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel
from dotenv import load_dotenv

from backend.db import get_db, User, get_db_session

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "sar-super-secret-key")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 480))

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ─── Pydantic Models ──────────────────────────────────────────────────────────

class TokenData(BaseModel):
    username: Optional[str] = None
    role: Optional[str] = None
    user_id: Optional[int] = None


class Token(BaseModel):
    access_token: str
    token_type: str
    role: str
    full_name: str


# ─── Password Utilities ───────────────────────────────────────────────────────

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8")
        )
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


# ─── JWT Utilities ────────────────────────────────────────────────────────────

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> TokenData:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        role = payload.get("role")
        user_id = payload.get("user_id")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return TokenData(username=username, role=role, user_id=user_id)
    except JWTError:
        raise HTTPException(status_code=401, detail="Could not validate credentials")


# ─── Auth Functions ───────────────────────────────────────────────────────────

def authenticate_user(username: str, password: str) -> Optional[User]:
    db = get_db_session()
    try:
        user = db.query(User).filter(User.username == username, User.is_active == True).first()
        if not user or not verify_password(password, user.hashed_password):
            return None
        return user
    finally:
        db.close()


async def get_current_user(token: str = Depends(oauth2_scheme)) -> TokenData:
    return decode_token(token)


def require_roles(allowed_roles: List[str]):
    """FastAPI dependency factory for role-based access control."""
    async def role_checker(current_user: TokenData = Depends(get_current_user)):
        if current_user.role not in allowed_roles and current_user.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {allowed_roles}. Your role: {current_user.role}"
            )
        return current_user
    return role_checker


# Convenience role dependencies
require_analyst = require_roles(["analyst"])
require_manager = require_roles(["manager"])
require_auditor = require_roles(["auditor"])
require_analyst_or_manager = require_roles(["analyst", "manager"])


# ─── Data Masking ─────────────────────────────────────────────────────────────

def mask_account_number(account_number: str) -> str:
    """Mask account number showing only last 4 digits."""
    if not account_number or len(account_number) <= 4:
        return "****"
    return "*" * (len(account_number) - 4) + account_number[-4:]


def mask_sensitive_fields(data: dict, role: str) -> dict:
    """
    Mask sensitive fields based on user role.
    Analysts see masked accounts; managers/auditors see full data.
    """
    if role in ("manager", "auditor", "admin"):
        return data  # Full access

    masked = data.copy()
    # Mask account numbers for analysts
    if "account_details" in masked:
        acct = masked["account_details"].copy()
        if "account_number" in acct:
            acct["account_number"] = mask_account_number(acct["account_number"])
        masked["account_details"] = acct

    # Mask transaction counterparty details
    if "transaction_history" in masked:
        txns = []
        for txn in masked["transaction_history"]:
            t = txn.copy()
            if "counterparty" in t:
                parts = t["counterparty"].split()
                if len(parts) > 1:
                    t["counterparty"] = parts[0] + " " + "*" * len(parts[-1])
            txns.append(t)
        masked["transaction_history"] = txns

    return masked


def sanitize_sar_text(text: str) -> str:
    """Remove any accidentally included raw account numbers from SAR text."""
    # Mask patterns like 12-digit account numbers
    text = re.sub(r'\b\d{10,16}\b', lambda m: mask_account_number(m.group()), text)
    return text

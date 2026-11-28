
import os
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
from passlib.context import CryptContext
from jose import jwt, JWTError
from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlmodel import Session, select

from database import engine, create_db_and_tables
from models import Train, User, Booking, RevokedToken


# ============================================================
# CONFIGURATION
# ============================================================

SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY is not set. Set it in PowerShell before starting the server."
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

legacy_pwd_context = CryptContext(
    schemes=["pbkdf2_sha256"],
    deprecated="auto"
)

oauth2_scheme = HTTPBearer()

app = FastAPI(title="CivicPulse Railway API")


# ============================================================
# DATABASE
# ============================================================

create_db_and_tables()


def get_session():
    with Session(engine) as session:
        yield session


# ============================================================
# PASSWORD FUNCTIONS
# ============================================================

def hash_password(password: str) -> str:
    password_bytes = password.encode("utf-8")

    if len(password_bytes) > 72:
        raise HTTPException(
            status_code=400,
            detail="Password cannot exceed 72 bytes."
        )

    hashed = bcrypt.hashpw(
        password_bytes,
        bcrypt.gensalt()
    )

    return hashed.decode("utf-8")


def verify_bcrypt_password(password: str, hashed_password: str) -> bool:
    try:
        password_bytes = password.encode("utf-8")

        if len(password_bytes) > 72:
            return False

        return bcrypt.checkpw(
            password_bytes,
            hashed_password.encode("utf-8")
        )
    except (ValueError, TypeError):
        return False


# ============================================================
# JWT FUNCTIONS
# ============================================================

def create_access_token(user_id: int):
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    token_id = str(uuid.uuid4())

    payload = {
        "sub": str(user_id),
        "exp": expire,
        "jti": token_id
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


# ============================================================
# CURRENT USER / TOKEN VALIDATION
# ============================================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(oauth2_scheme),
    session: Session = Depends(get_session)
):
    credentials_exception = HTTPException(
        status_code=401,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("sub")
        jti = payload.get("jti")

        if user_id is None or jti is None:
            raise credentials_exception

        user_id = int(user_id)

    except (JWTError, ValueError, TypeError):
        raise credentials_exception

    revoked = session.exec(
        select(RevokedToken).where(
            RevokedToken.jti == jti
        )
    ).first()

    if revoked:
        raise HTTPException(
            status_code=401,
            detail="Token has been revoked",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user = session.get(User, user_id)

    if user is None:
        raise credentials_exception

    return user


# ============================================================
# ADMIN AUTHORIZATION
# ============================================================

def require_admin(
    current_user: User = Depends(get_current_user)
):
    if not current_user.is_admin:
        raise HTTPException(
            status_code=403,
            detail="Admin privileges required"
        )

    return current_user

# ============================================================
# HOME & HEALTH
# ============================================================

@app.get("/")
def home():
    return {"message": "Welcome to CivicPulse Railway API"}


@app.get("/health")
def health():
    return {"status": "healthy"}


# ============================================================
# TRAINS
# ============================================================

@app.post("/trains")
def add_train(
    train: Train,
    current_user: User = Depends(require_admin),
    session: Session = Depends(get_session)
):
    existing_train = session.exec(
        select(Train).where(
            Train.train_number == train.train_number
        )
    ).first()

    if existing_train:
        raise HTTPException(
            status_code=400,
            detail="Train number already exists"
        )

    if train.total_seats <= 0:
        raise HTTPException(
            status_code=400,
            detail="Total seats must be greater than zero"
        )

    train.available_seats = train.total_seats

    session.add(train)
    session.commit()
    session.refresh(train)

    return train

@app.put("/trains/{train_id}")
def update_train(
    train_id: int,
    updated_train: Train,
    current_user: User = Depends(require_admin),
    session: Session = Depends(get_session)
):
    train = session.get(Train, train_id)

    if not train:
        raise HTTPException(
            status_code=404,
            detail="Train not found"
        )

    if updated_train.total_seats <= 0:
        raise HTTPException(
            status_code=400,
            detail="Total seats must be greater than zero"
        )

    if updated_train.available_seats < 0 or updated_train.available_seats > updated_train.total_seats:
        raise HTTPException(
            status_code=400,
            detail="Invalid available seats"
        )

    train.train_number = updated_train.train_number
    train.train_name = updated_train.train_name
    train.source = updated_train.source
    train.destination = updated_train.destination
    train.departure_time = updated_train.departure_time
    train.arrival_time = updated_train.arrival_time
    train.fare = updated_train.fare
    train.total_seats = updated_train.total_seats
    train.available_seats = updated_train.available_seats

    session.add(train)
    session.commit()
    session.refresh(train)

    return train

@app.patch("/trains/{train_id}/deactivate")
def deactivate_train(
    train_id: int,
    current_user: User = Depends(require_admin),
    session: Session = Depends(get_session)
):
    train = session.get(Train, train_id)

    if not train:
        raise HTTPException(
            status_code=404,
            detail="Train not found"
        )

    if not train.is_active:
        raise HTTPException(
            status_code=400,
            detail="Train is already deactivated"
        )

    train.is_active = False

    session.add(train)
    session.commit()
    session.refresh(train)

    return {
        "message": "Train deactivated successfully",
        "train_id": train.id,
        "train_number": train.train_number,
        "is_active": train.is_active
    }

@app.get("/trains")
def get_trains(
    session: Session = Depends(get_session)
):
    trains = session.exec(
        select(Train).where(Train.is_active == True)
    ).all()

    return trains


@app.get("/search-trains")
def search_trains(
    source: str,
    destination: str,
    session: Session = Depends(get_session)
):
    trains = session.exec(
        select(Train).where(
            Train.is_active == True,
            Train.source.ilike(source),
            Train.destination.ilike(destination)
        )
    ).all()

    if not trains:
        raise HTTPException(
            status_code=404,
            detail="No active trains found for this route"
        )

    return trains

# ============================================================
# REGISTER
# ============================================================

@app.post("/register")
def register(
    user: User,
    session: Session = Depends(get_session)
):
    if not user.username.strip():
        raise HTTPException(
            status_code=400,
            detail="Username cannot be empty"
        )

    if not user.email.strip():
        raise HTTPException(
            status_code=400,
            detail="Email cannot be empty"
        )

    existing_username = session.exec(
        select(User).where(
            User.username == user.username
        )
    ).first()

    if existing_username:
        raise HTTPException(
            status_code=400,
            detail="Username already exists"
        )

    existing_email = session.exec(
        select(User).where(
            User.email == user.email
        )
    ).first()

    if existing_email:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    user.hashed_password = hash_password(user.hashed_password)

    session.add(user)
    session.commit()
    session.refresh(user)

    return {
        "message": "Registration successful",
        "id": user.id,
        "username": user.username,
        "email": user.email
    }


# ============================================================
# LOGIN
# ============================================================

@app.post("/login")
def login(
    login_data: dict,
    session: Session = Depends(get_session)
):
    username = login_data.get("username")
    password = login_data.get("password")

    if not username or not password:
        raise HTTPException(
            status_code=400,
            detail="Username and password are required"
        )

    user = session.exec(
        select(User).where(
            User.username == username
        )
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    stored_hash = user.hashed_password

    if stored_hash.startswith("$2"):
        password_valid = verify_bcrypt_password(
            password,
            stored_hash
        )

    else:
        try:
            password_valid = legacy_pwd_context.verify(
                password,
                stored_hash
            )
        except (ValueError, TypeError):
            password_valid = False

        if password_valid:
            user.hashed_password = hash_password(password)
            session.add(user)
            session.commit()

    if not password_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    access_token = create_access_token(user.id)

    return {
        "message": "Login successful",
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.id,
        "username": user.username
    }


# ============================================================
# USER PROFILE
# ============================================================

@app.get("/profile")
def get_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email
    }


# ============================================================
# LOGOUT / TOKEN REVOCATION
# ============================================================

@app.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        jti = payload.get("jti")
        exp = payload.get("exp")

        if not jti or not exp:
            raise HTTPException(
                status_code=401,
                detail="Invalid token"
            )

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )

    existing_revocation = session.exec(
        select(RevokedToken).where(
            RevokedToken.jti == jti
        )
    ).first()

    if existing_revocation:
        raise HTTPException(
            status_code=401,
            detail="Token already revoked"
        )

    revoked_token = RevokedToken(
        jti=jti,
        expires_at=int(exp)
    )

    session.add(revoked_token)
    session.commit()

    return {
        "message": "Logout successful. Token revoked."
    }


# ============================================================
# BOOKING
# ============================================================

@app.post("/bookings")
def book_train(
    booking_data: dict,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    import secrets
    import string

    train_id = booking_data.get("train_id")
    seats_booked = booking_data.get("seats_booked")

    if train_id is None or seats_booked is None:
        raise HTTPException(
            status_code=400,
            detail="train_id and seats_booked are required"
        )

    try:
        train_id = int(train_id)
        seats_booked = int(seats_booked)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="train_id and seats_booked must be integers"
        )

    if seats_booked <= 0:
        raise HTTPException(
            status_code=400,
            detail="Seats booked must be greater than zero"
        )

    train = session.get(Train, train_id)

    if not train:
        raise HTTPException(
            status_code=404,
            detail="Train not found"
        )

    if not train.is_active:
        raise HTTPException(
            status_code=400,
            detail="This train is inactive and cannot be booked"
        )

    if train.available_seats < seats_booked:
        raise HTTPException(
            status_code=400,
            detail="Not enough seats available"
        )

    # Generate a unique PNR
    characters = string.ascii_uppercase + string.digits

    while True:
        pnr = "CP" + "".join(
            secrets.choice(characters) for _ in range(8)
        )

        existing_pnr = session.exec(
            select(Booking).where(Booking.pnr == pnr)
        ).first()

        if not existing_pnr:
            break

    train.available_seats -= seats_booked

    booking = Booking(
        user_id=current_user.id,
        train_id=train.id,
        seats_booked=seats_booked,
        status="CONFIRMED",
        pnr=pnr
    )

    session.add(train)
    session.add(booking)

    session.commit()
    session.refresh(booking)

    return {
        "message": "Booking successful",
        "booking_id": booking.id,
        "pnr": booking.pnr,
        "user_id": booking.user_id,
        "train_id": booking.train_id,
        "seats_booked": booking.seats_booked,
        "status": booking.status,
        "remaining_seats": train.available_seats
    }
# ============================================================
# MY BOOKINGS
# ============================================================

@app.get("/my-bookings")
def my_bookings(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    bookings = session.exec(
        select(Booking).where(
            Booking.user_id == current_user.id
        )
    ).all()

    return bookings


# ============================================================
# CANCEL BOOKING
# ============================================================

@app.post("/cancel-booking/{booking_id}")
def cancel_booking(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    booking = session.get(Booking, booking_id)

    if not booking:
        raise HTTPException(
            status_code=404,
            detail="Booking not found"
        )

    if booking.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot cancel another user's booking"
        )

    if booking.status == "CANCELLED":
        raise HTTPException(
            status_code=400,
            detail="Booking is already cancelled"
        )

    train = session.get(Train, booking.train_id)

    if not train:
        raise HTTPException(
            status_code=404,
            detail="Associated train not found"
        )

    train.available_seats += booking.seats_booked
    booking.status = "CANCELLED"

    session.add(train)
    session.add(booking)

    session.commit()
    session.refresh(booking)

    return {
        "message": "Booking cancelled successfully",
        "booking_id": booking.id,
        "status": booking.status,
        "seats_released": booking.seats_booked,
        "available_seats": train.available_seats
    }



@app.post("/reset-password")
def reset_password(data: dict):
    reset_token = data.get("reset_token")
    new_password = data.get("new_password")

    if not reset_token or not new_password:
        raise HTTPException(
            status_code=400,
            detail="Reset token and new password are required"
        )

    if len(new_password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters long"
        )

    try:
        payload = jwt.decode(
            reset_token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        if payload.get("purpose") != "password_reset":
            raise HTTPException(
                status_code=401,
                detail="Invalid reset token"
            )

        user_id = int(payload.get("sub"))

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired reset token"
        )
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid reset token"
        )

    with Session(engine) as session:
        user = session.get(User, user_id)

        if not user:
            raise HTTPException(
                status_code=404,
                detail="User not found"
            )

        user.hashed_password = bcrypt.hashpw(
            new_password.encode("utf-8"),
            bcrypt.gensalt()
        ).decode("utf-8")

        session.add(user)
        session.commit()

        return {"message": "Password reset successful"}
@app.post("/forgot-password")

    
def forgot_password(data: dict):
    email = data.get("email")

    if not email:
        raise HTTPException(status_code=400, detail="Email is required")

    with Session(engine) as session:
        user = session.exec(
            select(User).where(User.email == email)
        ).first()

        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        reset_token = jwt.encode(
            {
                "sub": str(user.id),
                "purpose": "password_reset",
                "exp": datetime.now(timezone.utc) + timedelta(minutes=15)
            },
            SECRET_KEY,
            algorithm=ALGORITHM
        )

        return {
            "message": "Password reset token generated",
            "reset_token": reset_token
        }

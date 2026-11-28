from typing import Optional
from sqlmodel import SQLModel, Field


class Train(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    train_number: str = Field(unique=True, index=True)
    train_name: str
    source: str
    destination: str

    departure_time: str = Field(default="06:00 AM")
    arrival_time: str = Field(default="12:00 PM")
    fare: float = Field(default=500.0)

    total_seats: int
    available_seats: int

    is_active: bool = Field(default=True)
    
class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    username: str = Field(unique=True, index=True)
    email: str = Field(unique=True, index=True)
    hashed_password: str

    is_admin: bool = Field(default=False)


class Booking(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    user_id: int = Field(foreign_key="user.id")
    train_id: int = Field(foreign_key="train.id")

    seats_booked: int
    status: str = Field(default="CONFIRMED")

    pnr: str = Field(unique=True, index=True)

class RevokedToken(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    jti: str = Field(unique=True, index=True)
    expires_at: int
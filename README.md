# CivicPulse - Railway Reservation API

CivicPulse is a railway reservation backend API built using FastAPI and SQLite. It provides passenger authentication, train management, train search, booking, cancellation and admin functionality.

## Features

- Passenger registration and login
- JWT authentication and logout
- Password hashing
- Password reset
- Passenger profile
- Admin-protected train management
- Train search by source and destination
- Train timings and fares
- Seat availability
- Booking with PNR generation
- Passenger booking history
- Booking cancellation
- Seat restoration after cancellation
- Duplicate cancellation protection

## Tech Stack

- Python
- FastAPI
- SQLModel
- SQLite
- Pydantic
- JWT
- bcrypt
- Uvicorn

## Run Locally

1. Clone the repository.
2. Create and activate a Python virtual environment.
3. Install dependencies.
4. Start the backend server.

## API Documentation

FastAPI Swagger documentation is available at:

http://127.0.0.1:8000/docs

## Project Purpose

This project demonstrates REST API development, authentication, database operations, train management and reservation logic.

## Project Screenshots

### 1. API Documentation
![Swagger Overview](screenshots/01-swagger-overview.png)

### 2. Passenger Registration
![Registration](screenshots/02-registration.png)

### 3. Admin Train Management
![Admin Trains](screenshots/03-admin-trains.png)

### 4. Train Search
![Train Search](screenshots/04-train-search.png)

### 5. Ticket Booking
![Ticket Booking](screenshots/05-ticket-booking.png)

### 6. Ticket Cancellation
![Cancellation](screenshots/06-cancellation.png)

import sqlite3

conn = sqlite3.connect("civicpulse.db")
cursor = conn.cursor()

columns = {
    row[1] for row in cursor.execute("PRAGMA table_info(train)").fetchall()
}

if "departure_time" not in columns:
    cursor.execute(
        "ALTER TABLE train ADD COLUMN departure_time TEXT NOT NULL DEFAULT '06:00 AM'"
    )

if "arrival_time" not in columns:
    cursor.execute(
        "ALTER TABLE train ADD COLUMN arrival_time TEXT NOT NULL DEFAULT '12:00 PM'"
    )

if "fare" not in columns:
    cursor.execute(
        "ALTER TABLE train ADD COLUMN fare REAL NOT NULL DEFAULT 500.0"
    )

conn.commit()
conn.close()

print("Train table migration successful!")
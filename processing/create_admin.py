import os
import sqlite3
import secrets
import string

from processing.auth_manager import (
    hash_password
)

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
if not ADMIN_PASSWORD:
    print(
        "ERROR: Set ADMIN_PASSWORD environment variable before running."
    )
    exit(1)

if len(ADMIN_PASSWORD) < 12:
    print(
        "ERROR: ADMIN_PASSWORD must be at least 12 characters."
    )
    exit(1)

conn = sqlite3.connect(
    "database/users.db"
)

cursor = conn.cursor()

password = hash_password(
    ADMIN_PASSWORD
)

cursor.execute(
    """
    INSERT OR IGNORE INTO users
    (
        username,
        password,
        role
    )
    VALUES
    (
        ?,
        ?,
        ?
    )
    """,
    (
        "admin",
        password,
        "Admin"
    )
)

conn.commit()

conn.close()

print(
    "Admin Created"
)
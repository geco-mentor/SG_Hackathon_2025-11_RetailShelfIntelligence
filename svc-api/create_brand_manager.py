#!/usr/bin/env python3
"""
Create Brand Manager User
"""
import sqlite3
import uuid
import bcrypt
from datetime import datetime

def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    password_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode('utf-8')

def create_brand_manager():
    conn = sqlite3.connect('metadata.db')
    cursor = conn.cursor()

    # Generate user ID
    user_id = f"USR{uuid.uuid4().hex[:8].upper()}"

    # Hash password
    hashed_password = hash_password("password123")

    # Insert brand manager user
    cursor.execute("""
        INSERT INTO users (
            user_id,
            email,
            password_hash,
            name,
            role,
            is_active,
            created_at,
            updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user_id,
        "brand@retail.com",
        hashed_password,
        "Lisa Martinez",
        "brand_manager",
        1,
        datetime.now().isoformat(),
        datetime.now().isoformat()
    ))

    conn.commit()

    print(f"✅ Brand Manager created successfully!")
    print(f"   User ID: {user_id}")
    print(f"   Email: brand@retail.com")
    print(f"   Password: password123")
    print(f"   Name: Lisa Martinez")
    print(f"   Role: brand_manager")

    # Verify creation
    cursor.execute("SELECT user_id, email, name, role FROM users WHERE email = 'brand@retail.com'")
    result = cursor.fetchone()
    print(f"\n✅ Verified in database: {result}")

    conn.close()

if __name__ == "__main__":
    create_brand_manager()

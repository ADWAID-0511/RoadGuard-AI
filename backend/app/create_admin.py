"""
create_admin.py – Interactive CLI to provision the first admin account.

Run from the repo root:
    python -m backend.app.create_admin

Nothing is hardcoded.  You are prompted for name, email, and password.
If the email already exists and is a citizen, it is promoted to admin.
"""
from __future__ import annotations

import getpass
import sys

from .auth import hash_password, verify_password
from .database import get_connection, init_db


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Provision RoadGuard AI Admin Account")
    parser.add_argument("--name", help="Admin name")
    parser.add_argument("--email", help="Admin email")
    parser.add_argument("--password", help="Admin password (min 8 chars)")
    args = parser.parse_args()

    init_db()
    print("=" * 50)
    print("  RoadGuard AI – Admin Account Setup")
    print("=" * 50)

    name = args.name or input("Admin name: ").strip()
    email = (args.email or input("Admin email: ").strip()).lower()
    
    if args.password:
        password = args.password
    else:
        password = getpass.getpass("Admin password (min 8 chars): ")
        if len(password) < 8:
            sys.exit("Password too short – must be at least 8 characters.")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            sys.exit("Passwords do not match.")

    if len(password) < 8:
        sys.exit("Password too short – must be at least 8 characters.")

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id, role FROM users WHERE email = ?", (email,)
        ).fetchone()

        if existing:
            if existing["role"] == "admin":
                print(f"\n[info] {email} is already an admin. No changes made.")
                return
            # promote citizen → admin
            conn.execute(
                "UPDATE users SET role = 'admin', name = ? WHERE email = ?",
                (name, email),
            )
            conn.commit()
            print(f"\n[ok] Existing account {email} promoted to admin.")
        else:
            conn.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
                (name, email, hash_password(password)),
            )
            conn.commit()
            print(f"\n[ok] Admin account created for {email}.")

    print("You can now log in at POST /api/auth/login")


if __name__ == "__main__":
    main()

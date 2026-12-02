"""Create the first DehadiQ administrator from a trusted local terminal.
Run after installing requirements: python create_admin.py
"""
from getpass import getpass
import re

from werkzeug.security import generate_password_hash

import db
from app import create_app
from validators import EMAIL_RE, normalize_cnic, normalize_phone


def main():
    app = create_app()
    print("Create a DehadiQ administrator (do not share these credentials).")
    name = input("Full name: ").strip()
    email = input("Email: ").strip().lower()
    cnic = normalize_cnic(input("CNIC: ").strip())
    phone = normalize_phone(input("Pakistani mobile number: ").strip())
    area = input("City / area: ").strip()
    password = getpass("Password (minimum 8 characters): ")
    if not (2 <= len(name) <= 100 and EMAIL_RE.fullmatch(email or "") and cnic and phone
            and area and len(area) <= 150 and 8 <= len(password) <= 128):
        raise SystemExit("Invalid details. Check name, email, CNIC, phone, area and password.")
    with app.app_context():
        conn = db.get_db()
        try:
            conn.execute(
                "INSERT INTO users (name,email,password,role,cnic,phone,phone_verified,skill,"
                "experience_years,area,availability) VALUES (?,?,?,?,?,?,1,'N/A',0,?,'available')",
                (name, email, generate_password_hash(password), "admin", cnic, phone, area))
            conn.commit()
        except Exception:
            conn.rollback()
            raise SystemExit("Could not create admin. Email, CNIC or phone may already exist.")
    print("Administrator created. Sign in using the email/phone and password you entered.")


if __name__ == "__main__":
    main()

"""Set a new password for an existing account, from a trusted local terminal.
Use this for accounts whose old password accidentally contained leading/trailing
spaces. Run: python reset_password.py
"""
from getpass import getpass

from werkzeug.security import generate_password_hash

import db
from app import create_app, clean_identifier, find_user, password_has_edge_junk


def main():
    app = create_app()
    identifier = clean_identifier(input("Account email or phone: "))
    password = getpass("New password (min 8 characters): ")
    if not 8 <= len(password) <= 128 or password_has_edge_junk(password):
        raise SystemExit("Password must be 8-128 characters and not start/end with spaces.")
    with app.app_context():
        user = find_user(identifier)
        if user is None:
            raise SystemExit("No account found.")
        conn = db.get_db()
        conn.execute("UPDATE users SET password = ? WHERE id = ?",
                     (generate_password_hash(password), user["id"]))
        conn.commit()
    print("Password updated.")


if __name__ == "__main__":
    main()

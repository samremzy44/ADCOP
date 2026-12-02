"""Reset an existing administrator password from a local terminal."""
from pathlib import Path
from typing import Optional

from simulate import DB_PATH, db, hash_password, now

MIN_PASSWORD_LENGTH = 16


def update_admin_credentials(
    username: str,
    password: str,
    new_username: Optional[str] = None,
) -> str:
    username = username.strip().lower()
    new_username = (new_username or username).strip().lower()
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must contain at least {MIN_PASSWORD_LENGTH} characters.")

    with db() as connection:
        existing = connection.execute(
            "SELECT id, role FROM users WHERE username=?",
            (username,),
        ).fetchone()
        admins_exist = connection.execute(
            "SELECT EXISTS(SELECT 1 FROM users WHERE role='admin')"
        ).fetchone()[0]

        if existing and existing["role"] != "admin":
            raise ValueError("That username belongs to a non-administrator account.")
        if not existing and admins_exist:
            raise ValueError("Choose one of the existing administrator usernames.")
        if not (
            3 <= len(new_username) <= 40
            and new_username.isascii()
            and new_username.replace("_", "").isalnum()
        ) and not (existing and new_username == username):
            raise ValueError(
                "New username must be 3 to 40 ASCII letters, numbers or underscores."
            )

        username_owner = connection.execute(
            "SELECT id FROM users WHERE username=?",
            (new_username,),
        ).fetchone()
        if username_owner and (not existing or username_owner["id"] != existing["id"]):
            raise ValueError("That username is already in use.")

        if existing:
            admin_id = existing["id"]
            connection.execute(
                "UPDATE users SET username=?, password_hash=?, active=1 WHERE id=?",
                (new_username, hash_password(password), admin_id),
            )
            action = "administrator_password_reset"
        else:
            cursor = connection.execute(
                """
                INSERT INTO users(
                    username, display_name, password_hash, role, active, created_at
                ) VALUES (?, 'ADCOP Administrator', ?, 'admin', 1, ?)
                """,
                (new_username, hash_password(password), now()),
            )
            admin_id = cursor.lastrowid
            action = "administrator_account_created"

        connection.execute(
            "INSERT INTO audit(user_id, action, details, created_at) VALUES(?,?,?,?)",
            (admin_id, action, "local recovery utility", now()),
        )
    return new_username


def main() -> None:
    if not Path(DB_PATH).is_file():
        raise SystemExit(
            f"Database not found at {DB_PATH}. Start the application once, then retry."
        )
    print(f"Using database: {Path(DB_PATH).resolve()}")

    with db() as connection:
        admins = connection.execute(
            "SELECT username FROM users WHERE role='admin' ORDER BY username"
        ).fetchall()

    if admins:
        print("Administrator accounts:")
        for index, row in enumerate(admins, 1):
            print(f"{index}. {row['username']}")
        selection = input("Enter an account number or its username: ").strip()
        matched = next(
            (row for row in admins if row["username"].lower() == selection.lower()),
            None,
        )
        if matched:
            username = matched["username"]
        else:
            try:
                selection_number = int(selection)
                if not 1 <= selection_number <= len(admins):
                    raise ValueError
                username = admins[selection_number - 1]["username"]
            except (ValueError, IndexError):
                raise SystemExit(
                    "Choose a displayed number or an administrator username from the list."
                )
    else:
        username = input("New administrator username: ").strip()
        new_username = username

    if admins:
        new_username = input(f"New login username [{username}]: ").strip() or username

    print(
        "WARNING: password input will be visible in this terminal. "
        "Enter at least 16 characters, press Enter, then enter it again to confirm.",
        flush=True,
    )
    password = input("New password: ")
    print("First entry received. Enter the same password again.", flush=True)
    confirmation = input("Confirm new password: ")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    print("Confirmation received. Saving credentials...", flush=True)
    try:
        username = update_admin_credentials(username, password, new_username)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print(f"Administrator credentials updated for {username}. Restart the app to sign out existing sessions.")


if __name__ == "__main__":
    main()

"""Reset an existing administrator password from a local terminal."""
import getpass
import sys
from pathlib import Path
from typing import Optional

from simulate import DB_PATH, db, hash_password, now

MIN_PASSWORD_LENGTH = 16


def valid_username(name: str) -> bool:
    return 3 <= len(name) <= 40 and name.isascii() and name.replace("_", "").isalnum()


def update_admin_credentials(
    username: str,
    password: str,
    new_username: Optional[str] = None,
) -> str:
    username = username.strip()
    new_username = (new_username or username).strip()
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must contain at least {MIN_PASSWORD_LENGTH} characters.")

    with db() as connection:
        # Case-insensitive lookup: stored usernames may contain capitals
        # (e.g. "Admin"), which the old exact-match query never found.
        existing = connection.execute(
            "SELECT id, username, role FROM users WHERE lower(username)=lower(?)",
            (username,),
        ).fetchone()
        admins_exist = connection.execute(
            "SELECT EXISTS(SELECT 1 FROM users WHERE role='admin')"
        ).fetchone()[0]

        if existing and existing["role"] != "admin":
            raise ValueError("That username belongs to a non-administrator account.")
        if not existing and admins_exist:
            raise ValueError("Choose one of the existing administrator usernames.")

        renaming = bool(existing) and new_username.lower() != existing["username"].lower()
        if (not existing or renaming) and not valid_username(new_username):
            raise ValueError(
                "New username must be 3 to 40 ASCII letters, numbers or underscores."
            )

        username_owner = connection.execute(
            "SELECT id FROM users WHERE lower(username)=lower(?)",
            (new_username,),
        ).fetchone()
        if username_owner and (not existing or username_owner["id"] != existing["id"]):
            raise ValueError("That username is already in use.")

        # Keep the stored spelling if the username isn't actually changing.
        final_username = existing["username"] if existing and not renaming else new_username

        if existing:
            admin_id = existing["id"]
            connection.execute(
                "UPDATE users SET username=?, password_hash=?, active=1 WHERE id=?",
                (final_username, hash_password(password), admin_id),
            )
            action = "administrator_password_reset"
        else:
            cursor = connection.execute(
                """
                INSERT INTO users(
                    username, display_name, password_hash, role, active, created_at
                ) VALUES (?, 'ADCOP Administrator', ?, 'admin', 1, ?)
                """,
                (final_username, hash_password(password), now()),
            )
            admin_id = cursor.lastrowid
            action = "administrator_account_created"

        connection.execute(
            "INSERT INTO audit(user_id, action, details, created_at) VALUES(?,?,?,?)",
            (admin_id, action, "local recovery utility", now()),
        )
        connection.commit()  # make sure the change is persisted
    return final_username


def read_password(prompt: str) -> str:
    """Visible input by default (always works). Run with --hidden to hide typing."""
    if "--hidden" in sys.argv:
        return getpass.getpass(prompt)
    return input(prompt)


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
        elif selection.isdigit() and 1 <= int(selection) <= len(admins):
            username = admins[int(selection) - 1]["username"]
        else:
            raise SystemExit(
                "Choose a displayed number or an administrator username from the list."
            )
        new_username = input(f"New login username [{username}]: ").strip() or username
    else:
        username = input("New administrator username: ").strip()
        new_username = username

    print(
        f"Enter a password of at least {MIN_PASSWORD_LENGTH} characters. "
        "Your typing will be visible.",
        flush=True,
    )
    password = read_password("New password: ")
    confirmation = read_password("Confirm new password: ")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    try:
        username = update_admin_credentials(username, password, new_username)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print(
        f"Administrator credentials updated for {username}. "
        "Restart the app to sign out existing sessions."
    )


if __name__ == "__main__":
    main()
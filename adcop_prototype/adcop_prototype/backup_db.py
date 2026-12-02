"""Create a consistent, integrity-checked backup of the SQLite database."""
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from simulate import DB_PATH


def create_backup(source_path: str = DB_PATH) -> Path:
    source_file = Path(source_path)
    if not source_file.is_file():
        raise FileNotFoundError(f"Database not found: {source_file}")

    backup_dir = source_file.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_file = backup_dir / f"adcop-{stamp}.backup.sqlite3"
    temporary_file = backup_file.with_suffix(backup_file.suffix + ".tmp")

    try:
        source = sqlite3.connect(str(source_file), timeout=30)
        try:
            destination = sqlite3.connect(str(temporary_file), timeout=30)
            try:
                source.backup(destination)
                destination.commit()
                integrity = destination.execute("PRAGMA integrity_check").fetchone()[0]
                if integrity != "ok":
                    raise RuntimeError(f"Backup integrity check failed: {integrity}")
            finally:
                destination.close()
        finally:
            source.close()
        os.replace(temporary_file, backup_file)
    except Exception:
        if temporary_file.exists():
            temporary_file.unlink()
        raise
    return backup_file


if __name__ == "__main__":
    print(f"Verified backup created: {create_backup()}")

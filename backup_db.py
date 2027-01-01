"""Make an independent, consistent SQLite backup without copying secrets to Git."""

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from deployment import database_path


def backup(source, destination):
    source = Path(source).resolve()
    destination = Path(destination).resolve()
    if source == destination:
        raise ValueError("The backup must not overwrite the source database.")
    # Opening read-only avoids creating an accidental empty source database.
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
        destination.parent.mkdir(parents=True, exist_ok=True)
        # Never overwrite an existing backup.
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(destination)) as target:
                original.backup(target)
                if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise RuntimeError("Backup integrity check failed.")
        except Exception:
            destination.unlink(missing_ok=True)
            raise
    return destination


def main():
    source = database_path()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    destination = source.parent / "backups" / f"studytrack-{stamp}-{uuid4().hex[:8]}.db"
    saved = backup(source, destination)
    print(f"Backup saved: {saved}")


if __name__ == "__main__":
    main()

"""Single-host demo key store. Private files never enter the public API."""
import os
from pathlib import Path
from stat import S_ISREG

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def load_keys(db, database, agents):
    if database == ":memory:":
        return
    directory = Path(database + ".agentkeys")
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or directory.stat().st_mode & 0o077:
        raise PermissionError("Identity directory must be private")
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS identities(name TEXT PRIMARY KEY, public BLOB UNIQUE)")
        for name, agent in agents.items():
            path = directory / name
            pin = db.execute("SELECT public FROM identities WHERE name=?", (name,)).fetchone()
            if not pin and not path.exists():
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(fd, "wb") as file:
                    file.write(agent.key.private_bytes_raw())
            mode = path.lstat().st_mode
            if not S_ISREG(mode) or mode & 0o077:
                raise PermissionError(f"Unsafe identity file for {name}")
            key = Ed25519PrivateKey.from_private_bytes(path.read_bytes())
            public = key.public_key().public_bytes_raw()
            if pin and public != pin[0]:
                raise ValueError(f"Identity mismatch for {name}")
            if not pin:
                db.execute("INSERT INTO identities VALUES (?,?)", (name, public))
            agent.key = key

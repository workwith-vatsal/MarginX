"""Manual, offline PostgreSQL backup and non-destructive restore for MarginX."""
import argparse
import getpass
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

import sqlalchemy as sa


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(mode, path, connection):
    url = sa.engine.make_url(connection)
    if url.get_backend_name() != "postgresql" or not all((url.host, url.database, url.username)):
        raise ValueError("Use a dedicated PostgreSQL connection URL")
    ssl = url.query.get("sslmode", "prefer")
    if url.host not in ("127.0.0.1", "localhost", "::1") and ssl not in ("require", "verify-ca", "verify-full"):
        raise ValueError("TLS is required for remote databases")
    tool = "pg_dump" if mode == "backup" else "pg_restore"
    binary = shutil.which(tool, path=os.getenv("PG_BIN"))
    if not binary:
        raise RuntimeError(f"Set PG_BIN to the PostgreSQL bin directory containing {tool}")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG") and not k.endswith("DATABASE_URL")}
    env.update(PGHOST=url.host, PGPORT=str(url.port or 5432), PGDATABASE=url.database,
               PGUSER=url.username, PGPASSWORD=url.password or "", PGSSLMODE=ssl)
    if "channel_binding" in url.query:
        env["PGCHANNELBINDING"] = url.query["channel_binding"]
    command = [binary, "--no-password", "--no-owner", "--no-privileges"]
    manifest = path.with_suffix(path.suffix + ".sha256")
    if mode == "backup":
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if path.exists() or manifest.exists():
            raise FileExistsError("Choose a new backup filename")
        with open(path, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as target:
            subprocess.run(command + ["--format=custom"], env=env, stdout=target, check=True)
        with manifest.open("x", encoding="ascii") as target:
            target.write(checksum(path) + "\n")
        return
    if mode != "restore" or checksum(path) != manifest.read_text(encoding="ascii").strip():
        raise ValueError("Backup checksum mismatch")
    engine = sa.create_engine(url, hide_parameters=True)
    try:
        with engine.connect() as conn:
            if conn.scalar(sa.text("""
                SELECT EXISTS (SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname NOT LIKE 'pg_%' AND n.nspname <> 'information_schema'
                AND c.relkind IN ('r','p','m','v','f','S'))
            """)):
                raise ValueError("Restore requires a new empty database")
    finally:
        engine.dispose()
    subprocess.run(command + ["--exit-on-error", "--single-transaction", "--dbname", url.database,
                              str(path)], env=env, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["backup", "restore"])
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    label = "Source" if args.mode == "backup" else "New empty target"
    run(args.mode, args.archive, getpass.getpass(f"{label} PostgreSQL URL (hidden): "))
    print(args.mode, "complete")

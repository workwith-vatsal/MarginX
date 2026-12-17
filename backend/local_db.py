"""Initialize or start the project-only Windows PostgreSQL cluster."""
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
from sqlalchemy.engine import make_url

from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "postgres"
BIN = Path(os.getenv("PG_BIN", r"C:\Program Files\PostgreSQL\17\bin"))
ENV = ROOT / ".env"


def run(tool, *args, **kwargs):
    subprocess.run([BIN / (tool + ".exe"), *args], check=True, **kwargs)


def main():
    if sys.argv[1:] == ["stop"]:
        run("pg_ctl", "-D", DATA, "stop")
        return
    if not DATA.exists() and not ENV.exists():
        password = secrets.token_hex(32)
        base = f"postgresql+psycopg2://marginx:{password}@127.0.0.1:55432/"
        with ENV.open("x") as config:
            config.write(f"DATABASE_URL={base}marginx_dev\nTEST_DATABASE_URL={base}marginx_test\n")
    url = make_url(ENV.read_text().splitlines()[0].split("=", 1)[1])
    if (url.host, url.port, url.username, url.database) != ("127.0.0.1", 55432, "marginx", "marginx_dev"):
        raise ValueError("Expected project-local configuration")
    if not DATA.exists():
        with tempfile.TemporaryDirectory(dir=ROOT / "data") as folder:
            path = Path(folder) / "password"
            path.write_text(url.password)
            run("initdb", "-D", DATA, "-U", "marginx", "-A", "scram-sha-256",
                "--encoding=UTF8", "--locale=C", "--pwfile", path)
    # An interrupted Windows session can leave postmaster.pid behind.
    status = subprocess.run([BIN / "pg_ctl.exe", "-D", DATA, "status"], capture_output=True)
    if status.returncode == 3:
        run("pg_ctl", "-D", DATA, "-l", DATA.parent / "postgres.log",
            "-o", "-h 127.0.0.1 -p 55432", "-w", "start")
    else:
        status.check_returncode()
    engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        for name in ("marginx_dev", "marginx_test"):
            if not conn.exec_driver_sql("SELECT 1 FROM pg_database WHERE datname=%s", (name,)).scalar():
                conn.exec_driver_sql(f"CREATE DATABASE {name}")
            print(name, "ready")


if __name__ == "__main__":
    main()

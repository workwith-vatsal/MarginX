"""Decrypt one downloaded Actions artifact on a trusted offline machine."""
import argparse
from pathlib import Path

import pyrage
from maintenance import checksum


def decrypt(source, key, target):
    manifest = target.with_suffix(target.suffix + ".sha256")
    if target.exists() or manifest.exists():
        raise FileExistsError("Choose an unused destination")
    identity = pyrage.x25519.Identity.from_str(key.read_text(encoding="ascii").strip())
    data = pyrage.decrypt(source.read_bytes(), [identity])
    if not data.startswith(b"PGDMP"):
        raise ValueError("Expected a PostgreSQL custom archive")
    with target.open("xb") as output:
        output.write(data)
    with manifest.open("x", encoding="ascii") as output:
        output.write(checksum(target) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--key", type=Path, default=Path.home() / "MarginX-private/recovery/backup.key")
    args = parser.parse_args()
    decrypt(args.archive, args.key, args.destination)

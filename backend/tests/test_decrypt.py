import pytest
import pyrage

from decrypt_backup import decrypt
from maintenance import checksum


def test_decrypt(tmp_path):
    key = tmp_path / "test.key"
    identity = pyrage.x25519.Identity.generate()
    key.write_text(str(identity))
    archive = tmp_path / "test.age"
    data = b"PGDMP-test"
    encrypted = pyrage.encrypt(data, [identity.to_public()])
    archive.write_bytes(encrypted)
    target = tmp_path / "test.dump"
    decrypt(archive, key, target)
    assert target.read_bytes() == data
    assert (tmp_path / "test.dump.sha256").read_text().strip() == checksum(target)
    with pytest.raises(FileExistsError):
        decrypt(archive, key, target)
    archive.write_bytes(encrypted[:-1])
    with pytest.raises(pyrage.DecryptError):
        decrypt(archive, key, tmp_path / "corrupt.dump")
    assert not (tmp_path / "corrupt.dump").exists()

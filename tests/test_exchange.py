import zipfile
import pytest
from citelens.artifacts import unpack, ALLOWED, verify


def test_disallowed(tmp_path):
    path = tmp_path / "attack.zip"
    for name in ["../evil", "/etc/hosts", "file.py", "C:\\file"]:
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(name, "bad")
        with pytest.raises(ValueError):
            unpack(path, tmp_path)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for n in ALLOWED:
            z.writestr(n, b"0" * (13 * 1024**2) if n == "records.json" else b"")
    with pytest.raises(ValueError):
        unpack(path, tmp_path)


def test_bad_checksum(tmp_path):
    (tmp_path / "sha256.json").write_text("{}")
    with pytest.raises(ValueError):
        verify(tmp_path)

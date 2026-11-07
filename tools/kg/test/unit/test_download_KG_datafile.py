"""Unit tests for download_KG_datafile.py (run inside the kg image; see docs/developers.md).

The KG is replaced by fakes, so these tests need no network access or token."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

import download_KG_datafile as kg

DATASET_ID = "00000000-0000-0000-0000-000000000001"


class FakeFile:
    def __init__(self, iri, uuid):
        self.iri = iri
        self.uuid = uuid
        self.downloads = []

    def download(self, local_path, client, accept_terms_of_use=False):
        self.downloads.append((Path(local_path), accept_terms_of_use))


@pytest.fixture
def fake_kg(monkeypatch):
    """Patch the module's KG client and DatasetVersion; return the fake dataset's files."""
    files = [
        FakeFile("https://data-proxy.ebrains.eu/api/v1/buckets/d-1/recordings/session1.nix",
                 "00000000-0000-0000-0000-00000000000a"),
        FakeFile("https://data-proxy.ebrains.eu/api/v1/buckets/d-1/recordings/session2.nix",
                 "00000000-0000-0000-0000-00000000000b"),
    ]
    calls = {}

    def fake_client(token=None, host=None):
        calls["client"] = {"token": token, "host": host}
        return "client"

    def fake_from_id(uuid, client, **kwargs):
        calls["from_id"] = uuid
        return SimpleNamespace(repository=SimpleNamespace(files=files))

    monkeypatch.setattr(kg, "KGClient", fake_client)
    monkeypatch.setattr(kg.DatasetVersion, "from_id", staticmethod(fake_from_id))
    return files, calls


def test_downloads_only_the_requested_file(fake_kg, tmp_path):
    files, calls = fake_kg
    result = CliRunner().invoke(kg.main, [
        DATASET_ID, "recordings/session2.nix", "--token", "not-a-real-token",
        "--download-dir", str(tmp_path), "--id-file", str(tmp_path / "id.txt"),
    ])
    assert result.exit_code == 0, result.output
    assert calls["from_id"] == DATASET_ID
    assert calls["client"]["token"] == "not-a-real-token"
    assert files[0].downloads == []
    assert files[1].downloads == [(tmp_path / "recordings/session2.nix", True)]
    assert (tmp_path / "id.txt").read_text().strip() == files[1].uuid


def test_no_matching_file_downloads_nothing(fake_kg, tmp_path):
    files, _ = fake_kg
    result = CliRunner().invoke(kg.main, [
        DATASET_ID, "recordings/missing.nix", "--download-dir", str(tmp_path),
        "--id-file", str(tmp_path / "id.txt"),
    ])
    assert result.exit_code == 0, result.output
    assert all(f.downloads == [] for f in files)
    assert not (tmp_path / "id.txt").exists()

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
        Path(local_path).parent.mkdir(parents=True, exist_ok=True)
        Path(local_path).write_bytes(b"data")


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


def test_token_can_come_from_a_file(fake_kg, tmp_path):
    _, calls = fake_kg
    token_file = tmp_path / "ebrains_token"
    token_file.write_text("not-a-real-token\n")
    result = CliRunner().invoke(kg.main, [
        DATASET_ID, "recordings/session1.nix", "--token-file", str(token_file),
        "--download-dir", str(tmp_path), "--id-file", str(tmp_path / "id.txt"),
    ])
    assert result.exit_code == 0, result.output
    assert calls["client"]["token"] == "not-a-real-token"


def test_no_matching_file_is_an_error(fake_kg, tmp_path):
    files, _ = fake_kg
    result = CliRunner().invoke(kg.main, [
        DATASET_ID, "recordings/missing.nix", "--download-dir", str(tmp_path),
        "--id-file", str(tmp_path / "id.txt"),
    ])
    assert result.exit_code == 1
    assert "has no file whose path contains 'recordings/missing.nix'" in result.output
    assert all(f.downloads == [] for f in files)
    assert not (tmp_path / "id.txt").exists()


def test_unreachable_kg_is_reported_plainly(monkeypatch, tmp_path):
    def unreachable(*args, **kwargs):
        raise kg.requests.exceptions.ConnectTimeout("connection timed out")

    monkeypatch.setattr(kg, "KGClient", lambda token=None, host=None: "client")
    monkeypatch.setattr(kg.DatasetVersion, "from_id", staticmethod(unreachable))
    result = CliRunner().invoke(kg.main, [DATASET_ID, "recordings/session1.nix",
                                          "--download-dir", str(tmp_path)])
    assert result.exit_code == 1
    assert "Can't reach the EBRAINS Knowledge Graph at core.kg.ebrains.eu" in result.output
    assert "Traceback" not in result.output


def test_requests_without_a_timeout_get_the_default(monkeypatch):
    seen = {}

    def fake_request(*args, **kwargs):
        seen.update(kwargs)

    monkeypatch.setattr(kg.requests, "request", fake_request)
    monkeypatch.setattr(kg.socket, "setdefaulttimeout", lambda t: seen.update(socket_timeout=t))
    kg.set_default_timeouts()
    kg.requests.request("GET", "https://example.org")
    assert seen["timeout"] == kg.TIMEOUT
    assert seen["socket_timeout"] == kg.TIMEOUT[1]


def test_rejected_token_is_reported_plainly(monkeypatch, tmp_path):
    def reject(token=None, host=None):
        raise kg.AuthenticationError()

    monkeypatch.setattr(kg, "KGClient", reject)
    result = CliRunner().invoke(kg.main, [DATASET_ID, "recordings/session1.nix",
                                          "--download-dir", str(tmp_path)])
    assert result.exit_code == 1
    assert "refused the token: it is invalid or has expired" in result.output

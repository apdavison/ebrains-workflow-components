"""Unit tests for bucket_check_access.py (run inside the storage image; see docs/developers.md).

The Data Proxy is replaced by a fake requests.put, so these tests need no network access or token."""

import json

import pytest

import bucket_check_access as bca
import bucket_push_file as bpf


class FakeResponse:
    def __init__(self, status_code):
        self.status_code = status_code
        self.content = b"" if status_code == 200 else b"forbidden"

    def json(self):
        return {"url": "https://object-store.example/upload/abc"}


def test_access_writes_bucket_id(monkeypatch, tmp_path):
    monkeypatch.setattr(bpf.requests, "put", lambda *a, **k: FakeResponse(200))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("EBRAINS_TOKEN", "not-a-real-token")
    bca.main(["my-bucket", "outputs"])
    assert json.loads((tmp_path / "cwl.output.json").read_text()) == {"checked_bucket_id": "my-bucket"}


def test_no_access_exits_with_one_line(monkeypatch, tmp_path):
    monkeypatch.setattr(bpf.requests, "put", lambda *a, **k: FakeResponse(403))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("EBRAINS_TOKEN", "not-a-real-token")
    with pytest.raises(SystemExit) as exit_:
        bca.main(["my-bucket", "outputs"])
    assert "HTTP 403" in str(exit_.value.code)
    # still written, so that cwltool reports only the exit status
    assert json.loads((tmp_path / "cwl.output.json").read_text()) == {"checked_bucket_id": "my-bucket"}

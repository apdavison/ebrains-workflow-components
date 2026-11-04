"""Unit tests for bucket_push_file.py (run inside the storage image; see docs/developers.md).

The Data Proxy is replaced by a fake requests.put, so these tests need no network access or token."""

import hashlib
import json

import pytest

import bucket_push_file as bpf

ENDPOINT = "https://data-proxy.ebrains.eu/api/v1/buckets"


class FakeResponse:
    def __init__(self, status_code, json_data=None, content=b""):
        self.status_code = status_code
        self._json = json_data
        self.content = content

    def json(self):
        return self._json


class FakeDataProxy:
    """Stands in for requests.put: the first PUT to the bucket URL returns a temporary upload URL,
    the second PUT (to that URL) receives the file's data."""

    def __init__(self, url_status=200, upload_status=201):
        self.url_status = url_status
        self.upload_status = upload_status
        self.calls = []

    def put(self, url, headers=None, data=None):
        self.calls.append({"url": url, "headers": headers, "data": data})
        if url.startswith(ENDPOINT):
            if self.url_status != 200:
                return FakeResponse(self.url_status, content=b"forbidden")
            return FakeResponse(200, {"url": "https://object-store.example/upload/abc"})
        return FakeResponse(self.upload_status, content=b"" if self.upload_status < 300 else b"failed")


@pytest.fixture
def data_file(tmp_path):
    path = tmp_path / "results.json"
    path.write_text('{"answer": 42}')
    return path


def test_push_returns_remote_file_metadata(monkeypatch, data_file):
    proxy = FakeDataProxy()
    monkeypatch.setattr(bpf.requests, "put", proxy.put)
    remote = bpf.bucket_push_file("my-bucket", "/outputs/run1/", "not-a-real-token", str(data_file))

    assert remote == [{
        "location": f"{ENDPOINT}/my-bucket/outputs/run1/results.json",
        "basename": "results.json",
        "checksum": "sha1$" + hashlib.sha1(data_file.read_bytes()).hexdigest(),
        "size": data_file.stat().st_size,
        "format": "application/json",
    }]
    assert proxy.calls[0]["headers"] == {"Authorization": "Bearer not-a-real-token"}
    assert proxy.calls[1]["data"] == data_file.read_bytes()


def test_failed_upload_url_request_is_reported(monkeypatch, data_file):
    proxy = FakeDataProxy(url_status=403)
    monkeypatch.setattr(bpf.requests, "put", proxy.put)
    with pytest.raises(Exception, match="forbidden"):
        bpf.bucket_push_file("my-bucket", "outputs", "not-a-real-token", str(data_file))
    assert len(proxy.calls) == 1   # no upload attempted


def test_failed_upload_is_reported(monkeypatch, data_file):
    monkeypatch.setattr(bpf.requests, "put", FakeDataProxy(upload_status=500).put)
    with pytest.raises(Exception, match="failed"):
        bpf.bucket_push_file("my-bucket", "outputs", "not-a-real-token", str(data_file))


def test_main_writes_cwl_output(monkeypatch, data_file, tmp_path):
    monkeypatch.setattr(bpf.requests, "put", FakeDataProxy().put)
    monkeypatch.chdir(tmp_path)
    bpf.main(["my-bucket", "outputs", "not-a-real-token", str(data_file)])
    output = json.loads((tmp_path / "cwl.output.json").read_text())
    assert [f["basename"] for f in output["remote_files"]] == ["results.json"]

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

    def put(self, url, headers=None, data=None, timeout=None):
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
    assert proxy.calls[1]["headers"] == {"Content-Type": "application/json"}


def test_failed_upload_url_request_is_reported(monkeypatch, data_file):
    proxy = FakeDataProxy(url_status=500)
    monkeypatch.setattr(bpf.requests, "put", proxy.put)
    with pytest.raises(bpf.DataProxyError, match="HTTP 500.*forbidden"):
        bpf.bucket_push_file("my-bucket", "outputs", "not-a-real-token", str(data_file))
    assert len(proxy.calls) == 1   # no upload attempted


@pytest.mark.parametrize("status, explanation", [
    (401, "the token is invalid or has expired"),
    (403, "does not have write access to bucket 'my-bucket'"),
    (404, "there is no bucket 'my-bucket'"),
])
def test_access_errors_are_explained(monkeypatch, data_file, status, explanation):
    monkeypatch.setattr(bpf.requests, "put", FakeDataProxy(url_status=status).put)
    with pytest.raises(bpf.DataProxyError) as err:
        bpf.bucket_push_file("my-bucket", "outputs", "not-a-real-token", str(data_file))
    assert "Upload to 'outputs/results.json' in bucket 'my-bucket'" in str(err.value)
    assert explanation in str(err.value)


def test_failed_upload_is_reported(monkeypatch, data_file):
    monkeypatch.setattr(bpf.requests, "put", FakeDataProxy(upload_status=500).put)
    with pytest.raises(bpf.DataProxyError, match="HTTP 500.*failed"):
        bpf.bucket_push_file("my-bucket", "outputs", "not-a-real-token", str(data_file))


def test_files_uploaded_before_a_failure_are_kept(monkeypatch, tmp_path, data_file):
    proxy = FakeDataProxy()
    monkeypatch.setattr(bpf.requests, "put", proxy.put)
    second = tmp_path / "more.json"
    second.write_text("{}")

    def fail_second_url(url, headers=None, data=None, timeout=None):
        if url.endswith("more.json"):
            return FakeResponse(403, content=b"forbidden")
        return proxy.put(url, headers, data, timeout)

    monkeypatch.setattr(bpf.requests, "put", fail_second_url)
    with pytest.raises(bpf.DataProxyError) as err:
        bpf.bucket_push_file("my-bucket", "outputs", "not-a-real-token", str(data_file), str(second))
    assert [f["basename"] for f in err.value.uploaded] == ["results.json"]


def test_main_reads_the_token_file_and_writes_cwl_output(monkeypatch, data_file, tmp_path):
    proxy = FakeDataProxy()
    monkeypatch.setattr(bpf.requests, "put", proxy.put)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ebrains_token").write_text("not-a-real-token\n")
    bpf.main(["my-bucket", "outputs", str(data_file), "--token-file", "ebrains_token"])
    output = json.loads((tmp_path / "cwl.output.json").read_text())
    assert [f["basename"] for f in output["remote_files"]] == ["results.json"]
    assert proxy.calls[0]["headers"] == {"Authorization": "Bearer not-a-real-token"}


def test_main_token_from_environment(monkeypatch, data_file, tmp_path):
    proxy = FakeDataProxy()
    monkeypatch.setattr(bpf.requests, "put", proxy.put)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("EBRAINS_TOKEN", "not-a-real-token")
    bpf.main(["my-bucket", "outputs", str(data_file)])
    assert proxy.calls[0]["headers"] == {"Authorization": "Bearer not-a-real-token"}


def test_main_failure_exits_with_one_line_and_valid_output(monkeypatch, data_file, tmp_path, capsys):
    monkeypatch.setattr(bpf.requests, "put", FakeDataProxy(url_status=403).put)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("EBRAINS_TOKEN", "not-a-real-token")
    with pytest.raises(SystemExit) as exit_:
        bpf.main(["my-bucket", "outputs", str(data_file)])
    assert exit_.value.code != 0
    assert "HTTP 403" in str(exit_.value.code)
    assert json.loads((tmp_path / "cwl.output.json").read_text()) == {"remote_files": []}


def test_check_access_uploads_nothing(monkeypatch):
    proxy = FakeDataProxy()
    monkeypatch.setattr(bpf.requests, "put", proxy.put)
    bpf.check_access("my-bucket", "/outputs/run1/", "not-a-real-token")
    assert [c["url"] for c in proxy.calls] == [f"{ENDPOINT}/my-bucket/outputs/run1/.ewl-access-check"]


def test_check_access_failure_names_the_folder(monkeypatch):
    monkeypatch.setattr(bpf.requests, "put", FakeDataProxy(url_status=403).put)
    with pytest.raises(bpf.DataProxyError, match="to 'outputs/' in bucket 'my-bucket'"):
        bpf.check_access("my-bucket", "outputs", "not-a-real-token")

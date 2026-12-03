"""Unit tests for download_url.py (run inside the storage image; see docs/developers.md).

requests.get is replaced by a fake, so these tests need no network access."""

import pytest
import requests

import download_url as du


class FakeResponse:
    def __init__(self, url, status_code=200, content=b""):
        self.url = url
        self.status_code = status_code
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} for {self.url}")

    def iter_content(self, chunk_size):
        for start in range(0, len(self.content), chunk_size):
            yield self.content[start:start + chunk_size]


class FakeServer:
    def __init__(self, status_code=200, content=b"1 1 0 0 0 5 -1\n"):
        self.status_code = status_code
        self.content = content
        self.calls = []

    def get(self, url, stream=False, timeout=None):
        self.calls.append({"url": url, "stream": stream})
        return FakeResponse(url, self.status_code, self.content)


URL = "https://morphologies.example/files/CNG%20version/cell_001.CNG.swc?download=1"


@pytest.mark.parametrize("url, name", [
    (URL, "cell_001.CNG.swc"),
    ("https://example.org/a%20b.txt", "a b.txt"),
    ("http://example.org/dir/data.nix#fragment", "data.nix"),
])
def test_file_name_from_url(url, name):
    assert du.file_name_from_url(url) == name


def test_file_name_from_url_without_one():
    with pytest.raises(ValueError, match="give one"):
        du.file_name_from_url("https://example.org/")


def test_download_streams_to_named_file(monkeypatch, tmp_path):
    server = FakeServer(content=b"x" * (3 * 1024 * 1024 + 7))   # several chunks
    monkeypatch.setattr(du.requests, "get", server.get)
    monkeypatch.chdir(tmp_path)
    path = du.download_url(URL)
    assert path.name == "cell_001.CNG.swc"
    assert (tmp_path / path).read_bytes() == server.content
    assert server.calls == [{"url": URL, "stream": True}]


def test_download_with_given_file_name(monkeypatch, tmp_path):
    monkeypatch.setattr(du.requests, "get", FakeServer().get)
    monkeypatch.chdir(tmp_path)
    du.main([URL, "--file-name", "neuron.swc"])
    assert [p.name for p in tmp_path.iterdir()] == ["neuron.swc"]


def test_http_error_is_raised(monkeypatch, tmp_path):
    monkeypatch.setattr(du.requests, "get", FakeServer(status_code=404).get)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(requests.HTTPError, match="404"):
        du.download_url(URL)
    assert list(tmp_path.iterdir()) == []   # nothing left behind


@pytest.mark.parametrize("url", ["file:///etc/hosts", "ftp://example.org/a.txt"])
def test_only_http_urls(url):
    with pytest.raises(ValueError, match="http"):
        du.download_url(url)


def test_file_name_must_not_contain_a_directory():
    with pytest.raises(ValueError, match="directory"):
        du.download_url(URL, file_name="../outside.swc")

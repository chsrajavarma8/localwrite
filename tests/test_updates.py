from localwrite.core import ollama_updates as u


def test_version_compare():
    assert u.is_newer("0.40.17", "0.40.15")
    assert u.is_newer("v1.0", "0.99.9")
    assert not u.is_newer("0.40.15", "0.40.15")
    assert not u.is_newer("0.40", "0.40.0")
    assert not u.is_newer("garbage", "0.1")


def test_local_log_detection(tmp_path):
    (tmp_path / "app.log").write_text(
        'msg="New update available at https://github.com/ollama/ollama/releases/download/v0.40.17/OllamaSetup.exe"\n')
    (tmp_path / "app-1.log").write_text(
        'msg="New update available at https://github.com/ollama/ollama/releases/download/v0.40.10/OllamaSetup.exe"\n')
    assert u.latest_from_local_logs(tmp_path) == "0.40.17"
    info = u.check_for_update("0.40.15", online=False, log_dir=tmp_path)
    assert info == u.UpdateInfo("0.40.15", "0.40.17", "local")
    assert u.check_for_update("0.40.17", online=False, log_dir=tmp_path) is None


def test_online_check_is_opt_in(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(u, "latest_from_github", lambda timeout=5.0: calls.append(1) or "9.9.9")
    assert u.check_for_update("0.40.15", online=False, log_dir=tmp_path) is None
    assert calls == []  # no network access unless the user opted in
    info = u.check_for_update("0.40.15", online=True, log_dir=tmp_path)
    assert info.latest == "9.9.9" and info.source == "online"


def test_missing_ollama_folder_is_fine(tmp_path):
    assert u.latest_from_local_logs(tmp_path / "nope") is None


class FakeResponse:
    def __init__(self, status, payload):
        self.status_code = status
        self._payload = payload

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def fake_get(monkeypatch, response, seen=None):
    import requests

    def get(self, url, timeout=None, headers=None):
        if seen is not None:
            seen.append((url, headers))
        if isinstance(response, Exception):
            raise response
        return response
    monkeypatch.setattr(requests.Session, "get", get)


def test_github_release_lookup_sends_no_user_data(monkeypatch):
    seen = []
    fake_get(monkeypatch, FakeResponse(200, {"tag_name": "v1.2.3"}), seen)
    assert u.latest_github_release("https://api.github.com/repos/x/y/releases/latest") == "1.2.3"
    (url, headers), = seen
    assert url == "https://api.github.com/repos/x/y/releases/latest"
    assert headers["User-Agent"] == "LocalWrite-update-check"
    assert set(headers) == {"Accept", "User-Agent"}


def test_github_release_lookup_failures_are_ignored(monkeypatch):
    import requests

    api = "https://api.github.com/repos/x/y/releases/latest"
    for response in (FakeResponse(404, {}), FakeResponse(200, ValueError("bad json")), FakeResponse(200, []),
                     FakeResponse(200, {"tag_name": "nightly"}), FakeResponse(200, {"tag_name": "v2.0", "draft": True}),
                     FakeResponse(200, {"tag_name": "v2.0", "prerelease": True}),
                     requests.ConnectionError("offline")):
        fake_get(monkeypatch, response)
        assert u.latest_github_release(api) is None


def test_localwrite_update_check(monkeypatch):
    from localwrite import __repo__, __version__
    from localwrite.core import app_updates as a

    seen = []
    fake_get(monkeypatch, FakeResponse(200, {"tag_name": "v99.0.0"}), seen)
    info = a.check_app_update(__version__)
    assert info == a.AppUpdate(__version__, "99.0.0")
    assert info.url == f"https://github.com/{__repo__}/releases/latest"
    assert seen[0][0] == f"https://api.github.com/repos/{__repo__}/releases/latest"
    fake_get(monkeypatch, FakeResponse(200, {"tag_name": f"v{__version__}"}))
    assert a.check_app_update(__version__) is None

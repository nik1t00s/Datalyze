import io, zipfile
from pathlib import Path
import httpx, pytest
from backend import jobs


def test_kaggle_download_with_own_transport_and_no_user_credentials(
    tmp_path, monkeypatch
):
    for key in ("KAGGLE_API_TOKEN", "KAGGLE_USERNAME", "KAGGLE_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("one.csv", "x\n1\n")
        archive.writestr("two.csv", "x\n2\n")
    content = buffer.getvalue()
    calls = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def raise_for_status(self):
            pass

        def iter_bytes(self):
            yield content[:10]
            yield content[10:]

    class Client:
        def __init__(self, **kwargs):
            assert kwargs["trust_env"] is False

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def stream(self, method, url, **kwargs):
            calls.append((method, url, kwargs))
            return Response()

    monkeypatch.setattr(httpx, "Client", Client)
    result = jobs.kaggle(
        "https://www.kaggle.com/datasets/owner/dataset", lambda *_: None
    )
    assert (
        result["files"] == ["one.csv", "two.csv"]
        and calls[0][1]
        == "https://www.kaggle.com/api/v1/datasets/download/owner/dataset"
        and calls[0][2]["auth"] is None
    )


def test_external_url_is_rejected_before_accessing_credentials(monkeypatch):
    def forbidden():
        raise AssertionError("Credentials must not be inspected")

    monkeypatch.setattr(Path, "home", forbidden)
    with pytest.raises(ValueError):
        jobs.kaggle("https://evil.example/dataset", lambda *_: None)

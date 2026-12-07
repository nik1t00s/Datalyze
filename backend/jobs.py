"""Каждая тяжёлая операция выполняется в собственном завершаемом процессе."""

import io, json, os, re, stat, tempfile, zipfile
from pathlib import Path, PurePosixPath
from . import data, ml, charts


def archive_files(content):
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        entries = archive.infolist()
        if len(entries) > 1000 or sum(item.file_size for item in entries) > 300_000_000:
            raise ValueError("Архив превышает ограничения размера.")
        result = []
        for item in entries:
            path = PurePosixPath(item.filename)
            if (
                path.is_absolute()
                or ".." in path.parts
                or chr(92) in item.orig_filename
                or chr(0) in item.orig_filename
                or "\\" in item.filename
                or ":" in item.filename
                or stat.S_ISLNK(item.external_attr >> 16)
            ):
                raise ValueError("Небезопасный путь в архиве.")
            if not item.is_dir() and path.suffix.lower() in (".csv", ".xlsx"):
                if item.file_size > data.MAX_BYTES:
                    raise ValueError("Таблица в архиве превышает 100 МБ.")
                result.append(item.filename)
        if not result or len(result) > 100 or len(set(result)) != len(result):
            raise ValueError(
                "В архиве нет таблиц, слишком много файлов или повторяются имена."
            )
        return result


def kaggle(reference, progress):
    import httpx

    reference = (
        reference.strip().removeprefix("https://www.kaggle.com/datasets/").rstrip("/")
    )
    if not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+", reference):
        raise ValueError(
            "Укажите owner/dataset или ссылку kaggle.com/datasets/owner/dataset."
        )
    headers = {}
    auth = None
    token = os.environ.get("KAGGLE_API_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    else:
        username = os.environ.get("KAGGLE_USERNAME")
        key = os.environ.get("KAGGLE_KEY")
        config = Path.home() / ".kaggle/kaggle.json"
        if not username and config.is_file():
            settings = json.loads(config.read_text(encoding="utf-8"))
            username = settings.get("username")
            key = settings.get("key")
        if username and key:
            auth = httpx.BasicAuth(username, key)
    chunks = []
    size = 0
    with httpx.Client(timeout=20, follow_redirects=True, trust_env=False) as client:
        with client.stream(
            "GET",
            "https://www.kaggle.com/api/v1/datasets/download/" + reference,
            headers=headers,
            auth=auth,
        ) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                size += len(chunk)
                if size > 100_000_000:
                    raise ValueError("Архив Kaggle больше 100 МБ.")
                chunks.append(chunk)
                progress(0, f"Загружено {size//1024} КБ")
    content = b"".join(chunks)
    return dict(bytes=content, files=archive_files(content), reference=reference)


def run(kind, payload, connection):
    try:

        def progress(fraction, message):
            connection.send(dict(event="progress", fraction=fraction, message=message))

        if kind == "import":
            result = data.read(payload["path"], payload.get("options"))
        elif kind == "demo":
            result = (
                data.demo(),
                dict(
                    name="Синтетический пример",
                    format="demo",
                    sheet=None,
                    encoding=None,
                    delimiter=None,
                ),
            )
        elif kind == "train":
            result = ml.train(payload["frame"], payload["params"], progress)
        elif kind == "kaggle":
            result = kaggle(payload["reference"], progress)
        elif kind == "archive":
            names = archive_files(payload["content"])
            name = payload["name"]
            if name not in names:
                raise ValueError("Файл архива не найден.")
            with tempfile.TemporaryDirectory(prefix="datalyze-import-") as temp:
                path = Path(temp) / PurePosixPath(name).name
                with zipfile.ZipFile(io.BytesIO(payload["content"])) as archive:
                    path.write_bytes(archive.read(name))
                result = data.read(path, payload.get("options"))
        elif kind == "model":
            result = ml.read_model(payload["path"])
        elif kind == "legacy_model":
            result = ml.trusted_legacy(payload["path"])
        elif kind == "chart":
            result = charts.chart(payload["frame"], payload["params"])
        else:
            raise ValueError("Неизвестное задание.")
        connection.send(dict(result=result))
    except BaseException as error:
        try:
            connection.send(dict(error=str(error) or type(error).__name__))
        except (OSError, BrokenPipeError):
            pass
    finally:
        connection.close()

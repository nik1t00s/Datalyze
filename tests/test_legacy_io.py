import io, zipfile
from types import SimpleNamespace
import pandas as pd
from backend import jobs
from data_importer_exporter import DataImporterExporter


def test_legacy_export_keeps_unrelated_columns_and_never_replaces(
    tmp_path, monkeypatch
):
    frame = pd.DataFrame({"x": [1], "unrelated": ["kept"]})
    app = SimpleNamespace(df=frame)
    wrapper = DataImporterExporter(None, app)
    path = tmp_path / "own.csv"
    monkeypatch.setattr("builtins.input", lambda *_: str(path))
    success, result = wrapper._export_data()
    assert success and result.equals(frame)
    before = path.read_bytes()
    success, _ = wrapper._export_data()
    assert not success and path.read_bytes() == before


def test_legacy_kaggle_never_removes_existing_temp_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    old = tmp_path / "temp"
    old.mkdir()
    sentinel = old / "user-owned.txt"
    sentinel.write_text("keep")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("folder/own.csv", "x\n1\n")
    monkeypatch.setattr(
        jobs,
        "kaggle",
        lambda *_: dict(bytes=buffer.getvalue(), files=["folder/own.csv"]),
    )
    monkeypatch.setattr("builtins.input", lambda *_: "owner/dataset")
    wrapper = DataImporterExporter(None, SimpleNamespace(df=pd.DataFrame()))
    success, frame = wrapper._kaggle_import()
    assert success and frame.iloc[0, 0] == 1
    assert sentinel.read_text() == "keep"
